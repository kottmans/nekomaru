"""The external PostgreSQL server fixture (T-012) cleans up after itself,
including when setting up its database fails part-way."""

from unittest.mock import MagicMock, patch

import pytest

from szurubooru.tests.conftest import _ExternalPostgresql


def _admin(fail_on=None):
    """An administrative engine whose statements are recorded; the one
    containing fail_on raises."""
    statements = []
    conn = MagicMock()

    def execute(statement):
        text = str(statement)
        statements.append(text)
        if fail_on and fail_on in text:
            raise RuntimeError("refused: " + fail_on)

    conn.execute.side_effect = execute
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value = conn
    return engine, statements


def _start(engine):
    with patch(
        "szurubooru.tests.conftest.sa.create_engine", lambda *_, **__: engine
    ):
        return _ExternalPostgresql("postgresql://user@db.invalid/postgres")


def test_a_database_made_before_setup_fails_is_dropped():
    engine, statements = _admin(fail_on="ALTER DATABASE")
    with pytest.raises(RuntimeError):
        _start(engine)
    assert statements[0].startswith("CREATE DATABASE")
    assert statements[-1].startswith("DROP DATABASE")
    name = statements[0].split('"')[1]
    assert name in statements[-1]
    engine.dispose.assert_called_once()


def test_nothing_is_dropped_when_the_database_was_not_made():
    engine, statements = _admin(fail_on="CREATE DATABASE")
    with pytest.raises(RuntimeError):
        _start(engine)
    assert not any(s.startswith("DROP DATABASE") for s in statements)
    engine.dispose.assert_called_once()


def test_stop_disposes_of_the_engine_even_if_dropping_fails():
    engine, statements = _admin(fail_on="DROP DATABASE")
    server = _start(engine)
    with pytest.raises(RuntimeError):
        server.stop()
    engine.dispose.assert_called_once()


def test_stop_drops_the_database_and_disposes_of_the_engine():
    engine, statements = _admin()
    server = _start(engine)
    assert server.url().endswith("/" + statements[0].split('"')[1])
    server.stop()
    assert statements[-1].startswith("DROP DATABASE")
    engine.dispose.assert_called_once()
