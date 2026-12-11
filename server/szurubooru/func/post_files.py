"""Changes to posts' files that follow their transaction (T-010, T-034).

A post's files change with its rows: a deleted post's files are deleted, an
edited post's content and thumbnails replaced. The database can still refuse
or roll back those rows, and a file change cannot follow a rollback by itself.
So each change waits with the transaction that made it:

- a replacement is first written to a staged file in post-changes/, which is
  not served and not purged with old uploads;
- a released savepoint hands its changes to the transaction it was begun in;
  any other end of a savepoint, or of the outermost transaction without a
  commit, drops its own changes and removes their staged files;
- the outermost transaction publishes its changes in the database's commit
  event, just before COMMIT, while its row locks still hold back any other
  change to the same posts: a journal naming every step is written and
  synced, each file replaced or deleted is kept as a backup, and the staged
  files are moved into place. A failure stops the commit and restores them;
- after the commit the backups and the journal are removed; after a rollback
  the backups are moved back;
- a journal an interrupted server left is settled at the next start from the
  transaction's status in PostgreSQL (`recover`).

A session joined to a transaction its caller owns, as in the test suite, has
no commit of its own in the database: its changes are published when the
session commits.
"""

import json
import logging
import os
import secrets
import shutil
import threading
import weakref
from typing import Any, Dict, List, Optional, Tuple

import sqlalchemy as sa

from szurubooru import config, db
from szurubooru.func import files

logger = logging.getLogger(__name__)

DIRECTORY = "post-changes"

# Changes waiting with each transaction, in Session.info: ("delete", path), or
# ("replace", staged, path) for a file written in DIRECTORY first.
_CHANGES = "nekomaru_post_file_changes"
# The database's ID of each outermost transaction that has changes.
_TXIDS = "nekomaru_post_file_changes_txids"
# What each outermost transaction published before its commit.
_PUBLISHED = "nekomaru_post_file_changes_published"
# Set by a commit, for the transaction that ends next: SessionTransaction's
# commit closes the transaction right after its after_commit event. The ending
# transaction is then known for certain, even when a listener begins another
# savepoint meanwhile, as the test suite's does.
_COMMITTED = "nekomaru_post_file_changes_committed"

Change = Tuple[str, ...]
Step = Dict[str, Any]

# The session using each connection, for the database's commit event.
_sessions = weakref.WeakKeyDictionary()  # type: Any
_sessions_lock = threading.Lock()


def _full(path: str) -> str:
    return os.path.join(config.config["data_dir"], path)


def _new_path(kind: str) -> str:
    return "%s/%s-%s" % (DIRECTORY, kind, secrets.token_urlsafe(32))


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


def _active_boundaries(session: Any) -> List[Any]:
    """The current savepoint, the savepoints around it and the root, from the
    root inwards: the transactions whose changes are still to commit."""
    chain = []
    transaction = _current_boundary(session)
    while transaction is not None:
        if transaction.parent is None or transaction.nested:
            chain.append(transaction)
        transaction = transaction.parent
    return list(reversed(chain))


def _queue(session: Any, connection: Any, change: Change) -> None:
    root = session.get_transaction()
    txids = session.info.setdefault(_TXIDS, {})
    if root not in txids:
        txids[root] = connection.exec_driver_sql(
            "SELECT txid_current()"
        ).scalar()
    waiting = session.info.setdefault(_CHANGES, {})
    waiting.setdefault(_current_boundary(session), []).append(change)


def replace_later(
    session: Any, connection: Any, path: str, content: bytes
) -> None:
    """Replace `path` with `content` when the outermost transaction commits.
    `connection` is the transaction's own, as mapper events receive it."""
    staged = _new_path("staged")
    files.save(staged, content)
    _queue(session, connection, ("replace", staged, path))


def delete_later(session: Any, connection: Any, path: str) -> None:
    """Delete `path` when the outermost transaction commits."""
    _queue(session, connection, ("delete", path))


def pending_content(session: Any, path: str) -> Optional[bytes]:
    """What `path` will hold once the current transaction commits: changes of
    a savepoint that ended without being released count for nothing."""
    waiting = session.info.get(_CHANGES, {})
    last = None
    for boundary in _active_boundaries(session):
        for change in waiting.get(boundary, []):
            if change[-1] == path:
                last = change
    if last is None:
        return files.get(path)
    return files.get(last[1]) if last[0] == "replace" else None


# --- Publication ------------------------------------------------------------


def _write_synced(path: str, content: bytes) -> None:
    full = _full(path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    _sync_directory(os.path.dirname(full))


def _sync_directory(directory: str) -> None:
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _keep(target: str, backup: str) -> None:
    """Keep the file at `target` as `backup`, leaving it in place."""
    try:
        os.link(target, backup)
    except OSError:
        shutil.copyfile(target, backup)


def _publish_step(step: Step) -> None:
    target = _full(step["target"])
    backup = _full(step["backup"])
    if step["op"] == "replace":
        if os.path.exists(target):
            # Linked, not moved: the file is served until replaced.
            _keep(target, backup)
        files.replace(step["staged"], step["target"])
    elif os.path.exists(target):
        os.replace(target, backup)


def _publish(changes: List[Change], txid: Optional[int]) -> Dict[str, Any]:
    plan = []  # type: List[Step]
    for change in changes:
        step = {"op": change[0], "target": change[-1]}
        step["backup"] = _new_path("backup")
        if change[0] == "replace":
            step["staged"] = change[1]
        plan.append(step)
    journal = _new_path("journal") + ".json"
    _write_synced(
        journal, json.dumps({"txid": txid, "steps": plan}).encode("utf-8")
    )
    try:
        for step in plan:
            _publish_step(step)
        for directory in {os.path.dirname(_full(s["target"])) for s in plan}:
            if os.path.isdir(directory):
                _sync_directory(directory)
    except BaseException:
        _restore(plan)
        _remove(journal)
        raise
    return {"journal": journal, "steps": plan}


def _restore(plan: List[Step]) -> None:
    """Undo the steps of a publication that did not commit, as far as each
    went, latest first."""
    for step in reversed(plan):
        target = _full(step["target"])
        backup = _full(step["backup"])
        staged = _full(step["staged"]) if step["op"] == "replace" else None
        try:
            if os.path.exists(backup):
                if os.path.exists(target) and os.path.samefile(backup, target):
                    # Still the same file (a link): renaming one link over
                    # another does nothing, so the backup is only removed.
                    os.unlink(backup)
                else:
                    os.replace(backup, target)
            elif staged is not None and not os.path.exists(staged):
                # Moved into place where there was no file before.
                if os.path.exists(target):
                    os.unlink(target)
            if staged is not None and os.path.exists(staged):
                os.unlink(staged)
        except OSError as ex:
            logger.error("Could not restore %s: %s", step["target"], ex)


def _complete(plan: List[Step]) -> None:
    """Finish the steps of a publication that committed: those a crash left
    undone are done now, in order."""
    for step in plan:
        target = _full(step["target"])
        try:
            if step["op"] == "replace":
                staged = _full(step["staged"])
                if os.path.exists(staged):
                    files.replace(step["staged"], step["target"])
            elif os.path.exists(target) and not os.path.exists(
                _full(step["backup"])
            ):
                os.unlink(target)
        except OSError as ex:
            logger.error("Could not complete %s: %s", step["target"], ex)


def _finalize(published: Dict[str, Any]) -> None:
    for step in published["steps"]:
        _remove(step["backup"])
    _remove(published["journal"])


def _remove(path: str) -> None:
    try:
        files.delete(path)
    except OSError as ex:
        logger.warning("Could not remove %s: %s", path, ex)


def _discard(changes: List[Change]) -> None:
    for change in changes:
        if change[0] == "replace":
            _remove(change[1])


@sa.event.listens_for(sa.orm.Session, "after_begin")
def _note_connection(session: Any, _transaction: Any, connection: Any) -> None:
    with _sessions_lock:
        _sessions[connection] = session


@sa.event.listens_for(sa.engine.Engine, "commit")
def _publish_before_commit(connection: Any) -> None:
    # Just before the database commits the outermost transaction, which still
    # holds its row locks: a change to the same posts by another transaction
    # waits until these files are in place, and publishes after them.
    with _sessions_lock:
        session = _sessions.get(connection)
    if session is None:
        return
    root = session.get_transaction()
    changes = session.info.get(_CHANGES, {}).get(root)
    if root is None or not changes:
        return
    txid = session.info.get(_TXIDS, {}).get(root)
    published = _publish(changes, txid)
    session.info.setdefault(_PUBLISHED, {})[root] = published


@sa.event.listens_for(sa.orm.Session, "after_commit")
def _note_commit(session: Any) -> None:
    # Also for a savepoint's release.
    session.info[_COMMITTED] = True


@sa.event.listens_for(sa.orm.Session, "after_transaction_end")
def _end_file_changes(session: Any, transaction: Any) -> None:
    committed = session.info.pop(_COMMITTED, False)
    waiting = session.info.get(_CHANGES) or {}
    changes = waiting.pop(transaction, [])
    if transaction.nested:
        if not committed:
            # Rolled back or closed: its changes did not happen.
            _discard(changes)
        elif changes:
            # Releasing a savepoint commits nothing yet.
            waiting.setdefault(_enclosing_boundary(transaction), []).extend(
                changes
            )
        return
    if transaction.parent is not None:
        return
    # The outermost transaction.
    published = (session.info.get(_PUBLISHED) or {}).pop(transaction, None)
    if committed:
        if published is None and changes:
            # A session joined to its caller's transaction: no commit of its
            # own reached the database, so the changes are published now.
            published = _publish(changes, None)
        if published is not None:
            _finalize(published)
    elif published is not None:
        _restore(published["steps"])
        _remove(published["journal"])
    else:
        _discard(changes)
    # A savepoint closed while one begun inside it was active leaves that one
    # without an end of its own: its changes did not happen either.
    for other in list(waiting):
        _discard(waiting.pop(other))
    (session.info.get(_TXIDS) or {}).pop(transaction, None)


# --- Recovery ---------------------------------------------------------------


def recover() -> None:
    """Settle what an interrupted server left in DIRECTORY (T-034): each
    journal by its transaction's status, then every file no journal kept."""
    directory = _full(DIRECTORY)
    if not os.path.isdir(directory):
        return
    names = sorted(os.listdir(directory))
    kept = set()
    for name in names:
        if not (name.startswith("journal-") and name.endswith(".json")):
            continue
        path = "%s/%s" % (DIRECTORY, name)
        try:
            data = json.loads((files.get(path) or b"").decode("utf-8"))
            txid, plan = data["txid"], data["steps"]
            status = (
                db.session.execute(
                    sa.text("SELECT txid_status(:txid)"), {"txid": txid}
                ).scalar()
                if isinstance(txid, int)
                else None
            )
        except Exception as ex:
            logger.error("Could not read %s, left as it is: %s", name, ex)
            return
        finally:
            db.session.rollback()
        if status == "committed":
            _complete(plan)
            _finalize({"journal": path, "steps": plan})
        elif status == "aborted":
            _restore(plan)
            _remove(path)
        else:
            logger.error(
                "Transaction %s of %s is %s; its files are left as they are.",
                txid,
                name,
                status,
            )
            kept.add(name)
            for step in plan:
                for key in ("staged", "backup"):
                    if key in step:
                        kept.add(os.path.basename(step[key]))
    for name in os.listdir(directory):
        if name not in kept:
            # Staged by a transaction that ended before publishing.
            _remove("%s/%s" % (DIRECTORY, name))
