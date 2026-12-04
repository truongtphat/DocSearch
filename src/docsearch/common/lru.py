"""A small least-recently-used cache, safe to share between threads (M5-T04).

Used for values that are costly to make and cheap to keep, such as the OCR word boxes of the
last few pages previewed. Holds at most ``capacity`` entries; the oldest unused one is dropped.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from collections.abc import Hashable

from docsearch.common.errors import DocSearchError


class LruCache[K: Hashable, V]:
    """Keys map to values; ``get`` and ``put`` both count as a use."""

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise DocSearchError("cache capacity must be at least 1")
        self._capacity = capacity
        self._items: OrderedDict[K, V] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: K) -> V | None:
        """The value stored under ``key``, or ``None``. Marks the key as recently used."""
        with self._lock:
            if key not in self._items:
                return None
            self._items.move_to_end(key)
            return self._items[key]

    def put(self, key: K, value: V) -> None:
        """Store ``value`` under ``key``, dropping the least recently used entry when full."""
        with self._lock:
            self._items[key] = value
            self._items.move_to_end(key)
            while len(self._items) > self._capacity:
                self._items.popitem(last=False)

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)
