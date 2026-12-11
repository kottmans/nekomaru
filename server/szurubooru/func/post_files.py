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

Each deletion waits with the transaction that made the change. A released
savepoint hands its deletions to the transaction it was begun in. Any other
end of a savepoint, and the outermost transaction's end without a commit,
deletes the new files of its own changes and forgets the rest; the outermost
commit deletes the replaced and deleted files. A savepoint left without an
end of its own, because one around it closed, counts as not committed.

At worst, after a crash or a deletion that failed, a file no row names is
left behind. No file a committed row names is ever overwritten or removed
before the row stops naming it.
"""

import logging
import os
import shutil
from typing import Any, List, Tuple

import sqlalchemy as sa

from szurubooru import config
from szurubooru.func import files

logger = logging.getLogger(__name__)

# Deletions waiting with each transaction, in Session.info: ("commit", path)
# when the change commits, ("rollback", path) when it does not.
_CHANGES = "nekomaru_post_file_changes"
# Set by a commit, for the transaction that ends next: SessionTransaction's
# commit closes the transaction right after its after_commit event. The ending
# transaction is then known for certain, even when a listener begins another
# savepoint meanwhile, as the test suite's does.
_COMMITTED = "nekomaru_post_file_changes_committed"

Change = Tuple[str, str]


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


def delete_after_commit(session: Any, path: str) -> None:
    """Delete `path` when the current change commits."""
    _queue(session, ("commit", path))


def delete_unless_committed(session: Any, path: str) -> None:
    """Delete `path` when the current change does not commit."""
    _queue(session, ("rollback", path))


def _sync_directory(path: str) -> None:
    descriptor = os.open(os.path.dirname(path), os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_new(path: str, content: bytes) -> None:
    """Write a file that must not exist yet, synced to disk."""
    full = _full(path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "xb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    _sync_directory(full)


def carry(source: str, target: str) -> bool:
    """Give the file at `source` the new name `target` too, if it exists:
    a link where the file system allows one, or else a synced copy."""
    full_source, full_target = _full(source), _full(target)
    if not os.path.exists(full_source):
        return False
    os.makedirs(os.path.dirname(full_target), exist_ok=True)
    try:
        os.link(full_source, full_target)
    except OSError:
        with open(full_source, "rb") as reader, open(
            full_target, "xb"
        ) as writer:
            shutil.copyfileobj(reader, writer)
            writer.flush()
            os.fsync(writer.fileno())
    _sync_directory(full_target)
    return True


def _delete(changes: List[Change], when: str) -> None:
    for kind, path in changes:
        if kind != when:
            continue
        try:
            files.delete(path)
        except OSError as ex:
            # Nothing names the file any more; it only takes space.
            logger.warning("Could not delete %s: %s", path, ex)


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
    changes = waiting.pop(transaction, [])
    if transaction.nested:
        if not committed:
            _delete(changes, "rollback")
        elif changes:
            # Releasing a savepoint commits nothing yet.
            waiting.setdefault(_enclosing_boundary(transaction), []).extend(
                changes
            )
        return
    if transaction.parent is not None:
        return
    # The outermost transaction.
    _delete(changes, "commit" if committed else "rollback")
    # A savepoint closed while one begun inside it was active leaves that one
    # without an end of its own: its changes did not happen.
    for other in list(waiting):
        _delete(waiting.pop(other), "rollback")
