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
they changed, so that they are read again as the database has them. A change
made in it and not flushed yet is forgotten as well, before anything can
flush it.

The outermost transaction decides the rest. Only a commit the database
answered is certain, and only a session bound to the engine commits its own
database transaction: then the replaced and deleted files go at once. In any
other end (a rollback, a commit whose answer was lost, or a session joined to
a transaction its caller owns, whose commit commits nothing yet) the database
says what became of the transaction, by the ID noted when the first change
was made: committed, the replaced and deleted files go; rolled back, the new
ones go; still in progress, or not known, both versions are kept.

At worst, after a crash, a deletion that failed or an outcome that could not
be known, a file no row names is left behind. No file a committed row names
is ever overwritten or removed before the row stops naming it.
"""

import logging
import os
import shutil
from typing import Any, Callable, Dict, List, Optional, Tuple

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
# Posts with a change of their files that no flush has written yet, by the
# savepoint or transaction it was made in, in Session.info, each with what
# forgets the change.
_PENDING = "nekomaru_post_file_pending"
# The database transaction each outermost transaction's changes belong to, by
# its ID, in Session.info.
_TRANSACTIONS = "nekomaru_post_file_transactions"
# Set by a commit, for the transaction that ends next: SessionTransaction's
# commit closes the transaction right after its after_commit event. The ending
# transaction is then known for certain, even when a listener begins another
# savepoint meanwhile, as the test suite's does.
_COMMITTED = "nekomaru_post_file_changes_committed"

Change = Tuple[str, str, Any, int, Optional[str]]
Pending = Tuple[Any, Callable[[], None]]


def _full(path: str) -> str:
    return os.path.join(config.config["data_dir"], path)


def _current_boundary(session: Any) -> Any:
    """The savepoint, or else the root transaction, statements run in now.

    A savepoint counts only if it belongs to the current root transaction: one
    begun by a listener while its root was ending is left behind, still named
    as the session's savepoint.
    """
    root = session.get_transaction()
    if root is None:
        session.connection()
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


def begin_change(session: Any) -> None:
    """Note the database transaction a change of posts' files belongs to,
    before any of its files is written: the outcome of that transaction
    decides which files go, when the session cannot tell."""
    known = session.info.setdefault(_TRANSACTIONS, {})
    connection = session.connection()
    root = session.get_transaction()
    if root not in known:
        known[root] = connection.scalar(
            sa.text("SELECT pg_current_xact_id()::text")
        )


def change_pending(
    session: Any, post: Any, forget: Callable[[], None]
) -> None:
    """Note that `post` now has a change of its files the flush will write.
    Should the savepoint it is made in end without being released, or the
    transaction roll back, `forget` drops it and the post is read again."""
    waiting = session.info.setdefault(_PENDING, {})
    entries = waiting.setdefault(_current_boundary(session), [])
    if not any(noted is post for noted, _forget in entries):
        entries.append((post, forget))


def _queue(session: Any, change: Change) -> None:
    begin_change(session)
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


def _descendants(waiting: Dict[Any, List[Any]], ancestor: Any) -> List[Any]:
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


def _take(session: Any, key: str, boundary: Any, inner: bool) -> List[Any]:
    """Remove what waits with `boundary` under `key`, and with `inner`, what
    waits with the savepoints begun inside it."""
    waiting = session.info.get(key)
    if not waiting:
        return []
    taken = list(waiting.pop(boundary, []))
    if inner:
        for other in _descendants(waiting, boundary):
            taken.extend(waiting.pop(other))
    return taken


def _take_all(session: Any, key: str) -> List[Any]:
    waiting = session.info.get(key)
    if not waiting:
        return []
    return [entry for other in list(waiting) for entry in waiting.pop(other)]


def _undo(session: Any, changes: List[Change], pending: List[Pending]) -> None:
    """Changes that did not happen: their new files go, the changes not
    flushed yet are forgotten, and the posts are read again as the database
    has them (closing a savepoint does not)."""
    _delete(changes, "rollback")
    changed = [change[2] for change in changes]
    for post, forget in pending:
        forget()
        changed.append(post)
    for post in changed:
        if sa.inspect(post).persistent:
            session.expire(post)


def _owns_transaction(session: Any) -> bool:
    """Whether the session's commit is the database's. A session bound to
    the engine begins and commits a database transaction of its own; one
    bound to a connection can have joined its caller's, which then only the
    caller commits, and its commit releases a savepoint at most."""
    try:
        return isinstance(session.get_bind(), sa.engine.Engine)
    except Exception:
        return False


def _settle(
    session: Any, transaction_id: Optional[str], changes: List[Change]
) -> None:
    """Delete the files that the outcome of the database transaction, as
    the database has it, leaves unnamed; keep both versions while that
    outcome is not known."""
    status = None  # type: Optional[str]
    if transaction_id is not None:
        try:
            status = _transaction_status(session, transaction_id)
        except Exception as ex:
            status = "unreadable: %s" % ex
    if status == "committed":
        _delete(changes, "commit")
    elif status == "aborted":
        _delete(changes, "rollback")
    else:
        logger.warning(
            "The outcome of database transaction %s, which changed posts' "
            "files, is not known (%s); both versions are kept",
            transaction_id,
            status or "no status",
        )


def _transaction_status(session: Any, transaction_id: str) -> Optional[str]:
    """The database transaction's status as PostgreSQL has it: committed,
    aborted or in progress (None once too old to tell). Read on a
    connection of its own: a commit not answered yet shows as in progress,
    where a plain read would show the old rows."""
    with session.get_bind().engine.connect() as connection:
        return connection.scalar(
            sa.text("SELECT pg_xact_status(CAST(:id AS xid8))"),
            {"id": transaction_id},
        )


@sa.event.listens_for(sa.orm.Session, "after_commit")
def _note_commit(session: Any) -> None:
    # Also for a savepoint's release.
    session.info[_COMMITTED] = True


@sa.event.listens_for(sa.orm.Session, "after_transaction_end")
def _end_file_changes(session: Any, transaction: Any) -> None:
    committed = session.info.pop(_COMMITTED, False)
    if transaction.nested:
        _end_savepoint(session, transaction, committed)
    elif transaction.parent is None:
        _end_transaction(session, transaction, committed)


def _end_savepoint(session: Any, savepoint: Any, released: bool) -> None:
    if released:
        # Releasing a savepoint commits nothing yet: what waited with it
        # waits with the transaction it was begun in.
        enclosing = _enclosing_boundary(savepoint)
        for key in (_CHANGES, _PENDING):
            entries = _take(session, key, savepoint, False)
            if entries:
                session.info[key].setdefault(enclosing, []).extend(entries)
        return
    _undo(
        session,
        _take(session, _CHANGES, savepoint, True),
        _take(session, _PENDING, savepoint, True),
    )


def _end_transaction(session: Any, root: Any, committed: bool) -> None:
    # The outermost transaction, and what savepoints left behind in it.
    transaction_id = session.info.get(_TRANSACTIONS, {}).pop(root, None)
    for _post, forget in _take_all(session, _PENDING):
        # A commit flushed every change; a rollback forgets those left.
        forget()
    changes = _take(session, _CHANGES, root, False)
    left = _take_all(session, _CHANGES)
    if left:
        _undo(session, left, [])
    if not changes:
        return
    if committed and _owns_transaction(session):
        _delete(changes, "commit")
    else:
        _settle(session, transaction_id, changes)
