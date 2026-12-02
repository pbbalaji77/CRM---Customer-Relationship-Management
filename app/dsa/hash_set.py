"""Hash Set implemented from scratch with separate chaining and dynamic resizing."""

from typing import Iterable, Iterator, TypeVar

T = TypeVar("T")


class HashSet:
    """Dynamic hash set using separate chaining for O(1) duplicate detection.

    Space Complexity: O(N), where N is the number of unique keys stored.
    """

    def __init__(
        self, initial: Iterable[T] | None = None, initial_capacity: int = 16
    ) -> None:
        self._capacity = max(8, initial_capacity)
        self._buckets: list[list[T]] = [[] for _ in range(self._capacity)]
        self._size = 0
        if initial is not None:
            for item in initial:
                self.add(item)

    def _bucket_index(self, key: T) -> int:
        return hash(key) % self._capacity

    def _rehash(self, new_capacity: int) -> None:
        """Resize bucket array and re-insert elements when load factor exceeds 0.75.

        Time Complexity: O(N) amortized across insertions.
        """
        old_buckets = self._buckets
        self._capacity = new_capacity
        self._buckets = [[] for _ in range(self._capacity)]
        self._size = 0
        for bucket in old_buckets:
            for item in bucket:
                self.add(item)

    def add(self, key: T) -> bool:
        """Insert key if not present. Returns True if added, False if duplicate.

        Time Complexity: O(1) average, O(N) worst case.
        """
        if (self._size + 1) / self._capacity > 0.75:
            self._rehash(self._capacity * 2)

        idx = self._bucket_index(key)
        bucket = self._buckets[idx]
        for existing in bucket:
            if existing == key:
                return False
        bucket.append(key)
        self._size += 1
        return True

    def contains(self, key: T) -> bool:
        """Check membership in O(1) average time.

        Time Complexity: O(1) average.
        """
        idx = self._bucket_index(key)
        return any(existing == key for existing in self._buckets[idx])

    def remove(self, key: T) -> bool:
        """Remove key if present. Returns True if removed.

        Time Complexity: O(1) average.
        """
        idx = self._bucket_index(key)
        bucket = self._buckets[idx]
        for i, existing in enumerate(bucket):
            if existing == key:
                bucket.pop(i)
                self._size -= 1
                return True
        return False

    def __contains__(self, key: T) -> bool:
        return self.contains(key)

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[T]:
        for bucket in self._buckets:
            yield from bucket
