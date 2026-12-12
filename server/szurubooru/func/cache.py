"""A small cache shared by the server's threads (T-039).

It keeps one table, ordered by when each key was put, so a removal or an
eviction can never leave a key behind in a separate list. Every operation
holds the cache's lock, since every thread of the server uses it.
"""

import threading
from collections import OrderedDict
from typing import Any, List, Optional


class LruCache:
    def __init__(self, length: int) -> None:
        self.length = length
        # Least recently put first.
        self._items = OrderedDict()  # type: OrderedDict[object, Any]
        self._lock = threading.Lock()

    def put(self, key: object, value: Any) -> None:
        with self._lock:
            self._items.pop(key, None)
            self._items[key] = value
            while len(self._items) > self.length:
                self._items.popitem(last=False)

    def get(self, key: object) -> Optional[Any]:
        with self._lock:
            return self._items.get(key)

    def has(self, key: object) -> bool:
        with self._lock:
            return key in self._items

    def remove(self, key: object) -> None:
        with self._lock:
            self._items.pop(key, None)

    def purge(self) -> None:
        with self._lock:
            self._items.clear()

    def values(self) -> List[Any]:
        with self._lock:
            return list(self._items.values())


_CACHE = LruCache(length=100)


def purge() -> None:
    _CACHE.purge()


def has(key: object) -> bool:
    return _CACHE.has(key)


def get(key: object) -> Optional[Any]:
    """The value put under `key`, or None. Check the value, not has(): another
    thread can purge the cache between the two."""
    return _CACHE.get(key)


def remove(key: object) -> None:
    _CACHE.remove(key)


def put(key: object, value: Any) -> None:
    _CACHE.put(key, value)
