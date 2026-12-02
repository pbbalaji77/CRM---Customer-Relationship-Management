"""LIFO Stack for per-user undo of customer deletions and lead stage changes."""

from dataclasses import dataclass
from typing import Any


@dataclass
class UndoAction:
    """Represents a reversible user action."""

    action_type: str  # "customer_delete" or "lead_stage_change"
    entity_id: int
    previous_state: dict[str, Any]


class UndoStack:
    """Bounded LIFO stack supporting undo per user session.

    Space Complexity: O(D), where D is max_depth.
    """

    def __init__(self, max_depth: int = 20) -> None:
        self.max_depth = max_depth
        self._items: list[UndoAction] = []

    def push(self, action: UndoAction) -> None:
        """Push an undoable action onto the stack.

        Time Complexity: O(1) amortized (O(D) only when trimming oldest at capacity).
        """
        if len(self._items) >= self.max_depth:
            self._items.pop(0)
        self._items.append(action)

    def pop(self) -> UndoAction | None:
        """Pop and return the most recent undoable action, or None if empty.

        Time Complexity: O(1)
        """
        if not self._items:
            return None
        return self._items.pop()

    def peek(self) -> UndoAction | None:
        """Inspect the most recent undoable action without removing it.

        Time Complexity: O(1)
        """
        return self._items[-1] if self._items else None

    def clear(self) -> None:
        """Clear all stored undo actions.

        Time Complexity: O(1)
        """
        self._items.clear()

    def __len__(self) -> int:
        return len(self._items)
