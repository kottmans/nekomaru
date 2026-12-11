"""Each test starts with an empty result cache (T-036).

The two tests run in this order: the first leaves an entry in the cache, and
the second checks that it is gone, as the conftest fixture ensures.
"""

from szurubooru.func import cache

KEY = ("T-036", "left by an earlier test")


def test_an_entry_left_in_the_cache():
    cache.put(KEY, "stale results")
    assert cache.has(KEY)


def test_the_next_test_starts_with_an_empty_cache():
    assert not cache.has(KEY)
