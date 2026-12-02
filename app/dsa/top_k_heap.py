"""Top-K Heap for ranking top salespeople by won revenue."""

from typing import Generic, TypeVar

from app.dsa.min_heap import MinHeapPriorityQueue

T = TypeVar("T")


class TopKHeap(Generic[T]):
    """Fixed-capacity min-heap retaining the top K items with largest scores.

    Time Complexity: O(N log K) for N insertions.
    Space Complexity: O(K)
    """

    def __init__(self, k: int = 5) -> None:
        if k <= 0:
            raise ValueError("k must be positive.")
        self.k = k
        self._heap: MinHeapPriorityQueue[T] = MinHeapPriorityQueue()

    def push(self, score: float, item_id: int, payload: T) -> None:
        """Offer an item to the Top-K tracker.

        Time Complexity: O(log K)
        Space Complexity: O(1)
        """
        key = (score, item_id)
        if len(self._heap) < self.k:
            self._heap.push(key, payload)
        else:
            smallest_key, _ = self._heap.peek()
            if key > smallest_key:
                self._heap.pop()
                self._heap.push(key, payload)

    def top_k(self) -> list[T]:
        """Return items ordered from highest score to lowest.

        Time Complexity: O(K log K)
        Space Complexity: O(K)
        """
        items: list[tuple[tuple, T]] = []
        temp = MinHeapPriorityQueue(list(self._heap._heap))
        while temp:
            items.append(temp.pop())
        items.reverse()
        return [payload for _, payload in items]
