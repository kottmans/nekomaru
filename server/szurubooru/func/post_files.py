"""Changes to posts' files that follow their transaction (T-010, T-034).

A post's files are named after the post, its secret-derived hash and, once
they have been changed, a random version token kept in its row
(posts.get_post_content_path). No file is ever replaced in place:

- an edit writes the new version's files under a new token while it flushes.
  No committed row names them, and the token cannot be guessed, so nothing
  serves them before the row naming them commits. Each is synced to disk
  first, so a committed row never names a file the disk may not hold;
- the replaced version's files are deleted when the change commits, and a
  deleted post's files when the deletion commits;
- when the change does not commit, its new files are deleted and the old
  ones stay.

Each deletion waits with the transaction that made the change, with the
post and the version it concerns. A released savepoint hands its deletions to
the transaction it was begun in. A savepoint that ends otherwise, closed or
rolled back, deletes the new files of its own changes and of the savepoints
begun inside it, which get no end of their own then, and expires the posts
they changed, so that they are read again as the database has them. The
outermost commit deletes the replaced and deleted files. When the outermost
transaction ends without a commit the session saw, the database may still
have committed (its answer lost): each post's row is read again, and the
files its version no longer names are deleted. If the row cannot be read,
nothing is deleted.

At worst, after a crash, a deletion that failed or an outcome that could not
be read, a file no row names is left behind. No file a committed row names is
ever overwritten or removed before the row stops naming it.
"""

import logging
import os
import shutil
from typing import Any, Dict, List, Optional, Tuple

import sqlalchemy as sa

from szurubooru import config
from szurubooru.func import files

logger = logging.getLogger(__name__)

# Deletions waiting with each transaction, in Session.info: (when, path,
# post, post ID, version), when being "commit" (if the change commits) or
# "rollback" (if it does not), and version the post's new file token, or None
# for the post's deletion. The ID is taken at once: at the end, the post can
# be expired.
_CHANGES = "nekomaru_post_file_changes"
# Set by a commit, for the transaction that ends next: SessionTransaction's
# commit closes the transaction right after its after_commit event. The ending
# transaction is then known for certain, even when a listener begins another
# savepoint meanwhile, as the test suite's does.
_COMMITTED = "nekomaru_post_file_changes_committed"

Change = Tuple[str, str, Any, int, Optional[str]]


def _full(path: str) -> str:
    return os.path.join(config.config["data_dir"], path)


def _current_boundary(session: Any) -> Any:
    """The savepoint, or else the root transaction, statements run in now.

    A savepoint counts only if it belongs to the current root transaction: one
    begun by a listener while its root was ending is left behind, still named
    as the session's savepoint.
    """
    root = session.get_transaction()
    savepoint = session.get_nested_transaction()
    if savepoint is not None:
        transaction = savepoint
        while transaction.parent is not None:
            transaction = transaction.parent
        if transaction is root:
            return savepoint
    return root


def _enclosing_boundary(savepoint: Any) -> Any:
    """The savepoint or root transaction a savepoint was begun in."""
    transaction = savepoint.parent
    while transaction.parent is not None and not transaction.nested:
        transaction = transaction.parent
    return transaction


def _queue(session: Any, change: Change) -> None:
    waiting = session.info.setdefault(_CHANGES, {})
    waiting.setdefault(_current_boundary(session), []).append(change)


def delete_after_commit(
    session: Any, path: str, post: Any, version: Optional[str]
) -> None:
    """Delete `path` when the change of `post` to file token `version`
    (None: the post's deletion) commits."""
    _queue(session, ("commit", path, post, post.post_id, version))


def delete_unless_committed(
    session: Any, path: str, post: Any, version: Optional[str]
) -> None:
    """Delete `path` when the change of `post` to `version` does not."""
    _queue(session, ("rollback", path, post, post.post_id, version))


def _sync_directory(directory: str) -> None:
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _make_directories(directory: str) -> None:
    """Create `directory` and its missing parents, each entry synced in its
    parent, so that a synced file in it survives a power loss."""
    missing = []
    while not os.path.isdir(directory):
        missing.append(directory)
        directory = os.path.dirname(directory)
    for created in reversed(missing):
        try:
            os.mkdir(created)
        except FileExistsError:
            pass
        _sync_directory(os.path.dirname(created))


def _created(full: str, make: Any) -> None:
    """Create the file at `full` with `make`, then sync it in its directory;
    a failure after it was created removes it again."""
    _make_directories(os.path.dirname(full))
    make()
    try:
        _sync_directory(os.path.dirname(full))
    except BaseException:
        os.unlink(full)
        raise


def write_new(path: str, content: bytes) -> None:
    """Write a file that must not exist yet, synced to disk."""
    full = _full(path)

    def make() -> None:
        with open(full, "xb") as handle:
            try:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            except BaseException:
                os.unlink(full)
                raise

    _created(full, make)


def carry(source: str, target: str) -> bool:
    """Give the file at `source` the new name `target` too, if it exists:
    a link where the file system allows one, or else a synced copy."""
    full_source, full_target = _full(source), _full(target)
    if not os.path.exists(full_source):
        return False

    def make() -> None:
        try:
            os.link(full_source, full_target)
            return
        except FileExistsError:
            raise
        except OSError:
            pass
        with open(full_source, "rb") as reader, open(
            full_target, "xb"
        ) as writer:
            try:
                shutil.copyfileobj(reader, writer)
                writer.flush()
                os.fsync(writer.fileno())
            except BaseException:
                os.unlink(full_target)
                raise

    _created(full_target, make)
    return True


def _delete(changes: List[Change], when: str) -> None:
    for kind, path, _post, _post_id, _version in changes:
        if kind != when:
            continue
        try:
            files.delete(path)
        except OSError as ex:
            # Nothing names the file any more; it only takes space.
            logger.warning("Could not delete %s: %s", path, ex)


def _descendants(waiting: Dict[Any, List[Change]], ancestor: Any) -> List[Any]:
    """The savepoints in `waiting` begun inside `ancestor`."""
    found = []
    for boundary in waiting:
        transaction = boundary.parent
        while transaction is not None:
            if transaction is ancestor:
                found.append(boundary)
                break
            transaction = transaction.parent
    return found


def _undo(session: Any, changes: List[Change]) -> None:
    """Changes that did not happen: their new files go, and the posts are
    read again as the database has them (closing a savepoint does not)."""
    _delete(changes, "rollback")
    for _kind, _path, post, _post_id, _version in changes:
        if post in session:
            session.expire(post)


def _settle(session: Any, changes: List[Change]) -> None:
    """Delete, for each post, the files its row no longer names: read again,
    since the database may have committed without the session hearing so."""
    groups = {}  # type: Dict[Tuple[int, Optional[str]], List[Change]]
    for change in changes:
        groups.setdefault((change[3], change[4]), []).append(change)
    try:
        tokens = _row_tokens(session, {post_id for post_id, _ in groups})
    except Exception as ex:
        logger.warning(
            "Could not tell whether a change of posts' files committed; "
            "both versions are kept: %s",
            ex,
        )
        return
    for (post_id, version), group in groups.items():
        if version is None:
            committed = post_id not in tokens
        else:
            committed = tokens.get(post_id, "") == version
        _delete(group, "commit" if committed else "rollback")


def _row_tokens(session: Any, post_ids: Any) -> Dict[int, Optional[str]]:
    """The file token of each of these posts' rows, as committed (or, for a
    session joined to its caller's transaction, as that transaction has
    them)."""
    query = sa.text(
        "SELECT id, file_token FROM post WHERE id IN :ids"
    ).bindparams(sa.bindparam("ids", expanding=True))
    bind = session.get_bind()
    if isinstance(bind, sa.engine.Connection):
        rows = bind.execute(query, {"ids": list(post_ids)}).all()
    else:
        with bind.connect() as connection:
            rows = connection.execute(query, {"ids": list(post_ids)}).all()
    return {row[0]: row[1] for row in rows}


@sa.event.listens_for(sa.orm.Session, "after_commit")
def _note_commit(session: Any) -> None:
    # Also for a savepoint's release.
    session.info[_COMMITTED] = True


@sa.event.listens_for(sa.orm.Session, "after_transaction_end")
def _end_file_changes(session: Any, transaction: Any) -> None:
    committed = session.info.pop(_COMMITTED, False)
    waiting = session.info.get(_CHANGES)
    if not waiting:
        return
    if transaction.nested:
        changes = waiting.pop(transaction, [])
        if committed:
            # Releasing a savepoint commits nothing yet.
            if changes:
                waiting.setdefault(
                    _enclosing_boundary(transaction), []
                ).extend(changes)
            return
        for inner in _descendants(waiting, transaction):
            changes.extend(waiting.pop(inner))
        _undo(session, changes)
        return
    if transaction.parent is not None:
        return
    # The outermost transaction, and what savepoints left behind in it.
    changes = waiting.pop(transaction, [])
    left = [change for other in list(waiting) for change in waiting.pop(other)]
    if left:
        _undo(session, left)
    if committed:
        _delete(changes, "commit")
    elif changes:
        _settle(session, changes)
