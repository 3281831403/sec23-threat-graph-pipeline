"""Bounded store for assembled result lists.

The store is keyed by an opaque key the caller builds.  When the store is full
the least recently used resident is dropped, so a burst of distinct conditions
cannot grow it without bound and eviction stays deterministic from run to run
(no random victim, no dependence on hash seed).  Capacity zero disables the
store entirely: every condition is then assembled fresh, which is also the
behaviour the capacity contract requires.

Values are held by reference internally; the query stage copies every list and
every hit dict before handing results to a caller, so mutating a returned
answer can never reach the cached value or a later answer.
"""

from __future__ import annotations

from collections import OrderedDict


class Cache:
    """A small key/value store with bounded resident count."""

    def __init__(self, capacity=8):
        self.capacity = int(capacity)
        self._data = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key):
        if key in self._data:
            self.hits += 1
            self._data.move_to_end(key)
            return self._data[key]
        self.misses += 1
        return None

    def put(self, key, value):
        if self.capacity <= 0:
            return
        if key in self._data:
            self._data[key] = value
            self._data.move_to_end(key)
            return
        while len(self._data) >= self.capacity:
            self._data.popitem(last=False)
        self._data[key] = value

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return sorted(self._data, key=repr)
