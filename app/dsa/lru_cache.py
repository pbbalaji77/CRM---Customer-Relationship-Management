"""LRU Cache implemented from scratch using a hash map and doubly linked list."""

from typing import Generic, Optional, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class _DLLNode(Generic[K, V]):
    """Doubly linked list node storing key and cached value."""

    __slots__ = ("key", "value", "prev", "next")

    def __init__(self, key: K, value: V) -> None:
        self.key: K = key
        self.value: V = value
        self.prev: Optional[_DLLNode[K, V]] = None
        self.next: Optional[_DLLNode[K, V]] = None


class LRUCache(Generic[K, V]):
    """Least-Recently-Used cache backed by dict + doubly linked list.

    Space Complexity: O(C), where C is max capacity.
    """

    def __init__(self, capacity: int = 128) -> None:
        if capacity <= 0:
            raise ValueError("LRUCache capacity must be positive.")
        self.capacity = capacity
        self._map: dict[K, _DLLNode[K, V]] = {}
        # Sentinel head (most recently used side) and tail (least recently used side)
        self._head: _DLLNode[K, V] = _DLLNode(None, None)  # type: ignore[arg-type]
        self._tail: _DLLNode[K, V] = _DLLNode(None, None)  # type: ignore[arg-type]
        self._head.next = self._tail
        self._tail.prev = self._head

    def _remove_node(self, node: _DLLNode[K, V]) -> None:
        prev_node = node.prev
        next_node = node.next
        if prev_node:
            prev_node.next = next_node
        if next_node:
            next_node.prev = prev_node

    def _insert_front(self, node: _DLLNode[K, V]) -> None:
        first = self._head.next
        node.prev = self._head
        node.next = first
        self._head.next = node
        if first:
            first.prev = node

    def get(self, key: K) -> V | None:
        """Retrieve cached item and promote to most-recently-used.

        Time Complexity: O(1)
        Space Complexity: O(1)
        """
        node = self._map.get(key)
        if node is None:
            return None
        self._remove_node(node)
        self._insert_front(node)
        return node.value

    def put(self, key: K, value: V) -> None:
        """Insert or update cached item, evicting LRU item if over capacity.

        Time Complexity: O(1)
        Space Complexity: O(1) per operation (bounded by O(C))
        """
        if key in self._map:
            node = self._map[key]
            node.value = value
            self._remove_node(node)
            self._insert_front(node)
            return

        if len(self._map) >= self.capacity:
            lru = self._tail.prev
            if lru is not None and lru is not self._head:
                self._remove_node(lru)
                self._map.pop(lru.key, None)

        new_node = _DLLNode(key, value)
        self._map[key] = new_node
        self._insert_front(new_node)

    def invalidate(self, key: K) -> bool:
        """Remove a key from the cache if present.

        Time Complexity: O(1)
        Space Complexity: O(1)
        """
        node = self._map.pop(key, None)
        if node is None:
            return False
        self._remove_node(node)
        return True

    def clear(self) -> None:
        """Evict all cached entries.

        Time Complexity: O(1)
        """
        self._map.clear()
        self._head.next = self._tail
        self._tail.prev = self._head

    def values_mru(self) -> list[V]:
        """Return cached values ordered from most-recently-used to least-recently-used.

        Time Complexity: O(C)
        """
        out: list[V] = []
        curr = self._head.next
        while curr is not None and curr is not self._tail:
            out.append(curr.value)
            curr = curr.next
        return out

    def __len__(self) -> int:
        return len(self._map)
