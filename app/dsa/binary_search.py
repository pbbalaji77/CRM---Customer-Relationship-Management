"""Binary search algorithms for sorted in-memory CRM lists."""

from typing import Callable, TypeVar

T = TypeVar("T")
K = TypeVar("K")


def binary_search(
    sorted_items: list[T],
    target: K,
    key: Callable[[T], K] | None = None,
) -> int:
    """Locate an exact match for `target` in an ascending-sorted list.

    Returns the index of a matching element, or -1 if not found.
    Time Complexity: O(log N)
    Space Complexity: O(1)
    """
    key_fn = key or (lambda x: x)  # type: ignore[assignment]
    lo, hi = 0, len(sorted_items) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        mid_val = key_fn(sorted_items[mid])
        if mid_val == target:
            return mid
        if mid_val < target:  # type: ignore[operator]
            lo = mid + 1
        else:
            hi = mid - 1
    return -1


def lower_bound(
    sorted_items: list[T],
    target: K,
    key: Callable[[T], K] | None = None,
) -> int:
    """Find the first index where key(item) >= target.

    Time Complexity: O(log N)
    Space Complexity: O(1)
    """
    key_fn = key or (lambda x: x)  # type: ignore[assignment]
    lo, hi = 0, len(sorted_items)
    while lo < hi:
        mid = (lo + hi) // 2
        if key_fn(sorted_items[mid]) < target:  # type: ignore[operator]
            lo = mid + 1
        else:
            hi = mid
    return lo


def range_search(
    sorted_items: list[T],
    min_val: K,
    max_val: K,
    key: Callable[[T], K] | None = None,
) -> list[T]:
    """Return all items with min_val <= key(item) <= max_val from a sorted list.

    Time Complexity: O(log N + M), where M is number of items in range.
    Space Complexity: O(M) for the returned slice.
    """
    if min_val > max_val:  # type: ignore[operator]
        return []
    key_fn = key or (lambda x: x)  # type: ignore[assignment]
    start = lower_bound(sorted_items, min_val, key=key_fn)
    out: list[T] = []
    idx = start
    while idx < len(sorted_items) and (
        key_fn(sorted_items[idx]) <= max_val  # type: ignore[operator]
    ):
        out.append(sorted_items[idx])
        idx += 1
    return out
