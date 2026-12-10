"""Importing tags with their types (REQ-030 to REQ-032, ARC-001).

Applies only to names a client sends in ``tags`` with an entry in
``tagTypes``. Names are brought to Danbooru's form and matched against every
name of the instance's tags, so aliases resolve differences between sites. A
type selects a category through ``url_import.type_categories`` or, without an
entry, the category of the same name. A new tag is created in the category its
type selects; an existing tag moves only from the default category, only for a
user with ``tags:edit:category``, and only if it is still in the default
category under a lock that also holds off a concurrent change of the default.
A tag in any other category is never changed.
"""

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm.attributes import set_committed_value

from szurubooru import config, db, model
from szurubooru.func import auth, snapshots, tag_categories, tags

_WHITESPACE = re.compile(r"\s+")


def settings() -> Dict[str, Any]:
    return (config.config or {}).get("url_import") or {}


def enabled() -> bool:
    """The one setting for tag transfer; on unless turned off (REQ-032)."""
    value = settings().get("tags", True)
    return value is not False and value is not None


def normalize(name: str) -> str:
    """Danbooru's form: lowercase, whitespace runs as single underscores."""
    name = _WHITESPACE.sub("_", name.strip().lower())
    return name.strip("_")


def _valid(name: str) -> bool:
    pattern = (config.config or {}).get("tag_name_regex") or r"^\S+$"
    return bool(name) and re.match(pattern, name) is not None


def category_for(tag_type: Optional[str]) -> Optional[str]:
    """The instance category a type selects, or None."""
    if not tag_type or not isinstance(tag_type, str):
        return None
    names = {
        name.lower(): name for name in tag_categories.get_all_category_names()
    }
    mapping = {
        str(key).lower(): str(value)
        for key, value in (settings().get("type_categories") or {}).items()
        if value
    }
    wanted = mapping.get(tag_type.lower(), tag_type)
    return names.get(wanted.lower())


@dataclass
class Plan:
    """Names to store, and the types of those that came with one."""

    names: List[str]
    typed: Dict[str, Optional[str]] = field(default_factory=dict)
    # Where the name that gave each known type was in the submitted list, so
    # that merging aliases can still pick the first known type (T-017).
    type_positions: Dict[str, int] = field(default_factory=dict)
    merged: List[str] = field(default_factory=list)
    rejected: List[Dict[str, str]] = field(default_factory=list)


def plan(tag_names: List[str], tag_types: Optional[Dict[str, Any]]) -> Plan:
    """Normalize the typed names; leave the others as they are."""
    if not enabled() or not isinstance(tag_types, dict):
        return Plan(names=list(tag_names))
    result = Plan(names=[])
    seen: Dict[str, str] = {}
    for position, name in enumerate(tag_names):
        if name not in tag_types:
            result.names.append(name)
            continue
        raw_type = tag_types[name]
        tag_type = raw_type if isinstance(raw_type, str) and raw_type else None
        normalized = normalize(name)
        if not _valid(normalized):
            result.rejected.append(
                {"name": name, "reason": "not a valid tag name here"}
            )
            continue
        key = normalized.lower()
        if key in seen:
            result.merged.append(name)
            if result.typed.get(seen[key]) is None and tag_type:
                result.typed[seen[key]] = tag_type
                result.type_positions[seen[key]] = position
            continue
        seen[key] = normalized
        result.names.append(normalized)
        result.typed[normalized] = tag_type
        if tag_type:
            result.type_positions[normalized] = position
    return result


def _locked_default_category() -> model.TagCategory:
    """The default category, read after locking every category row (T-020).

    Locking all rows first waits out a transaction that is changing the
    default and holds off a new one until this transaction ends; the default
    is then read in a new statement, which sees the committed change. The
    lock does not conflict with the foreign-key checks of tags this
    transaction or another has already added.
    """
    tag_categories.lock_all_categories()
    default = (
        db.session.query(model.TagCategory)
        .filter(model.TagCategory.default)
        .populate_existing()
        .first()
    )
    return default or tag_categories.get_default_category()


def _tag_with_name(
    post_tags: List[model.Tag], name: str
) -> Optional[model.Tag]:
    lowered = name.lower()
    for tag in post_tags:
        if any(tag_name.name.lower() == lowered for tag_name in tag.names):
            return tag
    return None


def apply(
    import_plan: Plan,
    post_tags: List[model.Tag],
    new_tags: List[model.Tag],
    user: Optional[model.User],
) -> Dict[str, Any]:
    """Give typed tags their categories; report what happened."""
    if not enabled():
        return {"enabled": False}
    report: Dict[str, Any] = {
        "enabled": True,
        "created": [],
        "categorized": [],
        "leftInDefault": [],
        "merged": list(import_plan.merged),
        "rejected": list(import_plan.rejected),
    }
    if not import_plan.typed:
        return report
    # Names that are aliases of one tag become one candidate, typed by the
    # known type that came first in the submitted list (T-017). Positions
    # come from the plan, as normalizing may already have merged spellings.
    candidates: List[Tuple[model.Tag, Optional[str], int]] = []
    slots: Dict[int, int] = {}
    # Past the end of the submitted list: no known type, or none recorded.
    unknown = (
        len(import_plan.names)
        + len(import_plan.merged)
        + len(import_plan.rejected)
    )
    for name, tag_type in import_plan.typed.items():
        tag = _tag_with_name(post_tags, name)
        if tag is None:
            continue
        position = (
            import_plan.type_positions.get(name, unknown)
            if tag_type
            else unknown
        )
        if id(tag) in slots:
            report["merged"].append(name)
            slot = slots[id(tag)]
            if tag_type and (
                candidates[slot][1] is None or position < candidates[slot][2]
            ):
                candidates[slot] = (tag, tag_type, position)
            continue
        slots[id(tag)] = len(candidates)
        candidates.append((tag, tag_type, position))
    default = _locked_default_category()
    may_move = auth.has_privilege(user, "tags:edit:category")
    for tag, tag_type, _position in candidates:
        target = category_for(tag_type)
        primary = tag.names[0].name
        if tag in new_tags:
            if target and target != default.name:
                tags.update_tag_category_name(tag, target)
            report["created"].append(primary)
            if tag.category.name == default.name:
                report["leftInDefault"].append(primary)
            continue
        # Lock the tag's row and read its category from it, so a concurrent
        # recategorization is seen; the default category is locked above.
        # FOR NO KEY UPDATE, like the category lock, leaves foreign-key checks
        # on the tag unblocked.
        locked = (
            db.session.query(model.Tag.category_id, model.Tag.version)
            .filter(model.Tag.tag_id == tag.tag_id)
            .with_for_update(key_share=True)
            .one_or_none()
        )
        in_default = (
            locked is not None
            and locked.category_id == default.tag_category_id
        )
        if in_default and target and target != default.name and may_move:
            # The version as locked, which the update checks, then one more,
            # as an ordinary tag edit bumps it: an edit based on the version
            # read before the import then fails instead of overwriting it.
            set_committed_value(tag, "version", locked.version)
            tags.update_tag_category_name(tag, target)
            tag.version = locked.version + 1
            snapshots.modify(tag, user)
            report["categorized"].append(primary)
        elif in_default:
            report["leftInDefault"].append(primary)
    return report


def preview(
    resolved_tags: List[Tuple[str, Optional[str]]],
    user: Optional[model.User],
) -> List[Dict[str, Any]]:
    """What importing these tags would do, without changing anything."""
    if not enabled() or not resolved_tags:
        return []
    may_view = auth.has_privilege(user, "tags:view")
    may_move = auth.has_privilege(user, "tags:edit:category")
    default_name = (
        tag_categories.get_default_category_name() if may_view else None
    )
    entries = []
    seen = set()
    for name, tag_type in resolved_tags:
        normalized = normalize(name)
        if not _valid(normalized) or normalized.lower() in seen:
            continue
        seen.add(normalized.lower())
        entry: Dict[str, Any] = {"name": normalized, "type": tag_type}
        if may_view:
            existing = tags.try_get_tag_by_name(normalized)
            target = category_for(tag_type)
            entry["exists"] = existing is not None
            entry["category"] = existing.category.name if existing else None
            if existing is None:
                entry["plannedCategory"] = target or default_name
            elif (
                existing.category.name == default_name and target and may_move
            ):
                entry["plannedCategory"] = target
            else:
                entry["plannedCategory"] = existing.category.name
        entries.append(entry)
    return entries
