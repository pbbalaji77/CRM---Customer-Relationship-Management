"""Trie (prefix tree) for fast customer-name autocomplete."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class _TrieNode:
    children: dict[str, "_TrieNode"] = field(default_factory=dict)
    records: dict[int, dict[str, Any]] = field(default_factory=dict)


class CustomerTrie:
    """Case-insensitive prefix tree indexing customer names for autocomplete.

    Space Complexity: O(N * L), where N is number of customers and L is average name length.
    """

    def __init__(self) -> None:
        self._root = _TrieNode()
        self._by_id: dict[int, str] = {}

    def insert(self, customer_id: int, name: str, payload: dict[str, Any]) -> None:
        """Insert or update a customer entry in the trie.

        Time Complexity: O(L), where L is len(name).
        Space Complexity: O(L) for newly allocated nodes.
        """
        if customer_id in self._by_id:
            self.remove(customer_id)

        normalized = (name or "").strip().lower()
        if not normalized:
            return

        node = self._root
        for ch in normalized:
            if ch not in node.children:
                node.children[ch] = _TrieNode()
            node = node.children[ch]
        node.records[customer_id] = payload
        self._by_id[customer_id] = normalized

    def remove(self, customer_id: int) -> bool:
        """Remove a customer entry from the trie and prune unused nodes.

        Time Complexity: O(L), where L is the stored name length.
        Space Complexity: O(L) recursion/path stack.
        """
        key = self._by_id.pop(customer_id, None)
        if key is None:
            return False

        path: list[tuple[_TrieNode, str]] = []
        node = self._root
        for ch in key:
            child = node.children.get(ch)
            if child is None:
                return False
            path.append((node, ch))
            node = child

        node.records.pop(customer_id, None)

        for parent, ch in reversed(path):
            child = parent.children[ch]
            if not child.records and not child.children:
                del parent.children[ch]
            else:
                break
        return True

    def search_prefix(
        self,
        prefix: str,
        limit: int = 10,
        allowed_owner_ids: set[int] | None = None,
    ) -> list[dict[str, Any]]:
        """Return up to `limit` customer payloads matching the given prefix.

        Time Complexity: O(P + M), where P is len(prefix) and M is nodes visited in subtree.
        Space Complexity: O(M) for DFS traversal stack and result collection.
        """
        normalized = (prefix or "").strip().lower()
        if not normalized:
            return []

        node = self._root
        for ch in normalized:
            node = node.children.get(ch)
            if node is None:
                return []

        results: list[dict[str, Any]] = []
        stack: list[_TrieNode] = [node]
        while stack and len(results) < limit:
            curr = stack.pop()
            for record in curr.records.values():
                if (
                    allowed_owner_ids is None
                    or record.get("owner_id") in allowed_owner_ids
                ):
                    results.append(record)
                    if len(results) >= limit:
                        break
            for ch in sorted(curr.children.keys(), reverse=True):
                stack.append(curr.children[ch])
        return results

    def rebuild(self, records: list[dict[str, Any]]) -> None:
        """Rebuild the entire trie from an iterable of customer dictionaries.

        Time Complexity: O(N * L)
        Space Complexity: O(N * L)
        """
        self._root = _TrieNode()
        self._by_id.clear()
        for rec in records:
            self.insert(rec["id"], rec["name"], rec)

    def __len__(self) -> int:
        return len(self._by_id)
