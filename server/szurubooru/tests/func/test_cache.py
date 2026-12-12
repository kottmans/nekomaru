"""The cache shared by the server's threads (T-039)."""

import sys
import threading

import pytest

from szurubooru.func import cache

LENGTH = cache._CACHE.length


def test_a_removed_key_put_again_survives_the_cache_filling_up():
    # The removal left the key's old entry behind, and evicting that entry
    # later took the new one's with it.
    cache.put("default", "old name")
    cache.remove("default")
    cache.put("default", "new name")
    keys = ["key %d" % number for number in range(3 * LENGTH)]
    for key in keys:
        cache.put(key, key)

    assert sum(cache.has(key) for key in keys + ["default"]) <= LENGTH
    assert cache.get(keys[-1]) == keys[-1]
    assert cache.get("default") is None


def test_putting_a_key_again_keeps_one_entry_for_it():
    for number in range(LENGTH):
        cache.put("key %d" % number, number)
    cache.put("key 0", "again")
    cache.put("one more", 1)

    assert cache.get("key 0") == "again"
    assert not cache.has("key 1")
    assert len(cache._CACHE.values()) == LENGTH


def test_a_missing_key_gives_none():
    assert cache.get("missing") is None


@pytest.fixture
def frequent_switches():
    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        yield
    finally:
        sys.setswitchinterval(interval)


def test_threads_using_the_cache_at_once_raise_nothing(frequent_switches):
    errors = []
    start = threading.Barrier(6)

    def work(number):
        try:
            start.wait(timeout=10)
            for step in range(2000):
                key = "key %d" % (step % (LENGTH + 20))
                cache.put(key, (number, step))
                cache.get(key)
                cache.has(key)
                if step % 7 == number:
                    cache.remove(key)
                if step % 500 == number:
                    cache.purge()
        except Exception as ex:
            errors.append(ex)

    threads = [threading.Thread(target=work, args=(n,)) for n in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert errors == []
    assert len(cache._CACHE.values()) <= LENGTH
