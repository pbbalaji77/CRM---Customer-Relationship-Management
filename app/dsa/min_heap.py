"""Min-heap priority queue implemented from scratch for task reminder scheduling."""

from typing import Generic, TypeVar

T = TypeVar("T")


class MinHeapPriorityQueue(Generic[T]):
    """Binary min-heap priority queue ordered by comparable priority keys.

    Space Complexity: O(N), where N is the number of queued elements.
    """

    def __init__(self, items: list[tuple[tuple, T]] | None = None) -> None:
        self._heap: list[tuple[tuple, T]] = []
        if items:
            self._heap = list(items)
            self._heapify()

    def _heapify(self) -> None:
        """Build heap bottom-up in linear time.

        Time Complexity: O(N)
        """
        for idx in range((len(self._heap) // 2) - 1, -1, -1):
            self._sift_down(idx)

    def push(self, priority_key: tuple, item: T) -> None:
        """Insert an item with its priority key into the heap.

        Time Complexity: O(log N)
        Space Complexity: O(1) amortized
        """
        self._heap.append((priority_key, item))
        self._sift_up(len(self._heap) - 1)

    def pop(self) -> tuple[tuple, T]:
        """Remove and return the item with the smallest priority key.

        Time Complexity: O(log N)
        Space Complexity: O(1)
        """
        if not self._heap:
            raise IndexError("pop from empty MinHeapPriorityQueue")
        top = self._heap[0]
        last = self._heap.pop()
        if self._heap:
            self._heap[0] = last
            self._sift_down(0)
        return top

    def peek(self) -> tuple[tuple, T]:
        """Return the smallest element without removing it.

        Time Complexity: O(1)
        Space Complexity: O(1)
        """
        if not self._heap:
            raise IndexError("peek from empty MinHeapPriorityQueue")
        return self._heap[0]

    def _sift_up(self, idx: int) -> None:
        while idx > 0:
            parent = (idx - 1) // 2
            if self._heap[idx][0] < self._heap[parent][0]:
                self._heap[idx], self._heap[parent] = self._heap[parent], self._heap[idx]
                idx = parent
            else:
                break

    def _sift_down(self, idx: int) -> None:
        n = len(self._heap)
        while True:
            smallest = idx
            left = 2 * idx + 1
            right = 2 * idx + 2
            if left < n and self._heap[left][0] < self._heap[smallest][0]:
                smallest = left
            if right < n and self._heap[right][0] < self._heap[smallest][0]:
                smallest = right
            if smallest != idx:
                self._heap[idx], self._heap[smallest] = (
                    self._heap[smallest],
                    self._heap[idx],
                )
                idx = smallest
            else:
                break

    def __len__(self) -> int:
        return len(self._heap)

    def __bool__(self) -> bool:
        return bool(self._heap)
