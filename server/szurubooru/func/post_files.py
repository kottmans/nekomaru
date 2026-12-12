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
post and the version it concerns. A savepoint's end counts only as the
database answered it:

- released, its deletions wait with the transaction it was begun in;
- rolled back to, the new files of its own changes go, and those of the
  savepoints begun inside it, which get no end of their own then (one still
  open when the outermost transaction ends gets none either: it waits with
  that transaction, as one with no answer);
- with no answer (a release or rollback that failed, or whose answer was
  lost, after which the session sends neither again) the database may have
  released it, rolled it back, or still hold it, to commit with its
  transaction. Its new files then wait with the transaction it was begun in,
  to go only if that does not commit; the files it replaced are kept.

Whatever the answer, a savepoint the session did not see released expires the
posts it changed, so that they are read again as the database has them, and a
change made in it and not flushed yet is forgotten, before anything can flush
it.

The outermost transaction decides the rest. Only a commit the database
answered is certain, and only a session bound to the engine commits its own
database transaction: then the replaced and deleted files go at once. In any
other end (a rollback, a commit whose answer was lost, or a session joined to
a transaction its caller owns, whose commit commits nothing yet) the database
says what became of the transaction, by the ID noted when the first change
was made: committed, the replaced and deleted files go; rolled back, the new
ones go; still in progress, or not known, both versions are kept. An end that
is not a commit also forgets the changes not flushed yet and expires the
posts: closing a transaction, unlike a rollback, leaves them as the session
had them.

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
# What the database answered when a savepoint ended, "released" or "rolled
# back", by the savepoint's name, in the info of the connection it was on;
# a savepoint begun again under the same name starts with no answer.
_ANSWERS = "nekomaru_savepoint_answers"
# The name of the savepoint the connection began last, in its info, until the
# session that began it names it.
_BEGUN = "nekomaru_savepoint_begun"
# Each savepoint of the session by its SessionTransaction, in Session.info:
# its connection's info and its name.
_SAVEPOINTS = "nekomaru_post_file_savepoints"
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


def _forget(
    session: Any, changes: List[Change], pending: List[Pending]
) -> None:
    """The changes not flushed yet are forgotten, and the posts changed are
    read again as the database has them (closing a transaction or savepoint
    does not)."""
    changed = [change[2] for change in changes]
    for post, forget in pending:
        forget()
        changed.append(post)
    for post in changed:
        if sa.inspect(post).persistent:
            session.expire(post)


def _hand_on(
    session: Any, savepoint: Any, key: str, entries: List[Any]
) -> None:
    """What waited with `savepoint` now waits with the savepoint or
    transaction it was begun in."""
    if entries:
        enclosing = _enclosing_boundary(savepoint)
        waiting = session.info.setdefault(key, {})
        waiting.setdefault(enclosing, []).extend(entries)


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


@sa.event.listens_for(sa.engine.Engine, "after_execute")
def _note_savepoint_answer(
    connection: Any,
    statement: Any,
    multiparams: Any,
    params: Any,
    execution_options: Any,
    result: Any,
) -> None:
    """Note the database's answer to a savepoint's statement. Only one it
    answered comes here: a statement that failed, or whose answer was lost,
    leaves none."""
    if isinstance(statement, sa.sql.expression.SavepointClause):
        connection.info.setdefault(_ANSWERS, {}).pop(statement.ident, None)
        connection.info[_BEGUN] = statement.ident
    elif isinstance(statement, sa.sql.expression.ReleaseSavepointClause):
        connection.info.setdefault(_ANSWERS, {})[statement.ident] = "released"
    elif isinstance(statement, sa.sql.expression.RollbackToSavepointClause):
        answers = connection.info.setdefault(_ANSWERS, {})
        answers[statement.ident] = "rolled back"


@sa.event.listens_for(sa.orm.Session, "after_begin")
def _name_savepoint(session: Any, transaction: Any, connection: Any) -> None:
    # Right after the savepoint's SAVEPOINT, on the connection it is on.
    begun = connection.info.pop(_BEGUN, None)
    if transaction.nested and begun is not None:
        savepoints = session.info.setdefault(_SAVEPOINTS, {})
        savepoints[transaction] = (connection.info, begun)


def _savepoint_answer(session: Any, savepoint: Any) -> Optional[str]:
    """What the database answered when the savepoint ended, if anything."""
    savepoints = session.info.get(_SAVEPOINTS, {})
    info, name = savepoints.pop(savepoint, (None, None))
    if info is None:
        return None
    return info.get(_ANSWERS, {}).pop(name, None)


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
    answer = _savepoint_answer(session, savepoint)
    if released:
        # Releasing a savepoint commits nothing yet: what waited with it
        # waits with the transaction it was begun in.
        for key in (_CHANGES, _PENDING):
            _hand_on(
                session, savepoint, key, _take(session, key, savepoint, False)
            )
        return
    changes = _take(session, _CHANGES, savepoint, True)
    _forget(session, changes, _take(session, _PENDING, savepoint, True))
    if answer == "rolled back":
        _delete(changes, "rollback")
    elif answer == "released":
        # The session took the savepoint for rolled back, but the database
        # had released it.
        _hand_on(session, savepoint, _CHANGES, changes)
    elif changes:
        # Its changes can still commit with the transaction it was begun in.
        _hand_on(
            session,
            savepoint,
            _CHANGES,
            [change for change in changes if change[0] == "rollback"],
        )
        logger.warning(
            "The database did not answer the end of a savepoint that changed "
            "posts' files; both versions are kept, the new one until its "
            "transaction is known not to commit"
        )


def _end_transaction(session: Any, root: Any, committed: bool) -> None:
    # The outermost transaction, and what savepoints left behind in it.
    transaction_id = session.info.get(_TRANSACTIONS, {}).pop(root, None)
    savepoints = session.info.get(_SAVEPOINTS, {})
    for left_behind in _descendants(savepoints, root):
        del savepoints[left_behind]
    pending = _take_all(session, _PENDING)
    changes = _take(session, _CHANGES, root, False)
    left = _take_all(session, _CHANGES)
    if committed:
        # The commit flushed every change: nothing is left to forget.
        for _post, forget in pending:
            forget()
    else:
        _forget(session, changes + left, pending)
    if left:
        # Savepoints that got no end of their own: closing a transaction
        # joined to its caller's sends the database nothing, and the caller
        # can still commit what they changed. As for a savepoint whose end
        # the database did not answer, their new files go only if the
        # transaction does not commit, and the files they replaced are kept.
        changes.extend(change for change in left if change[0] == "rollback")
        logger.warning(
            "Savepoints that changed posts' files ended with their "
            "transaction; the files they replaced are kept"
        )
    if not changes:
        return
    if committed and _owns_transaction(session):
        _delete(changes, "commit")
    else:
        _settle(session, transaction_id, changes)
