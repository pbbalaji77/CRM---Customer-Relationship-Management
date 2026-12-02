"""Custom Merge Sort and 3-way Quick Sort implementations."""

import random
from typing import Callable, TypeVar

T = TypeVar("T")


def merge_sort(
    items: list[T],
    key: Callable[[T], object] | None = None,
    reverse: bool = False,
) -> list[T]:
    """Sort items using stable top-down Merge Sort.

    Time Complexity: O(N log N) worst, average, and best case.
    Space Complexity: O(N) auxiliary list space.
    """
    n = len(items)
    if n <= 1:
        return list(items)

    key_fn = key or (lambda x: x)
    # Pair items with precomputed keys (decorate-sort-undecorate)
    decorated = [(key_fn(item), idx, item) for idx, item in enumerate(items)]

    def _merge(left: list, right: list) -> list:
        merged: list = []
        i = j = 0
        while i < len(left) and j < len(right):
            take_left = (
                left[i][0] >= right[j][0]
                if reverse
                else left[i][0] <= right[j][0]
            )
            if take_left:
                merged.append(left[i])
                i += 1
            else:
                merged.append(right[j])
                j += 1
        if i < len(left):
            merged.extend(left[i:])
        if j < len(right):
            merged.extend(right[j:])
        return merged

    def _sort(arr: list) -> list:
        if len(arr) <= 1:
            return arr
        mid = len(arr) // 2
        return _merge(_sort(arr[:mid]), _sort(arr[mid:]))

    return [entry[2] for entry in _sort(decorated)]


def quick_sort(
    items: list[T],
    key: Callable[[T], object] | None = None,
    reverse: bool = False,
) -> list[T]:
    """Sort items using randomized 3-way Quick Sort (Dutch National Flag partition).

    Time Complexity: O(N log N) expected (handles duplicate keys in O(N)); O(N^2) worst case.
    Space Complexity: O(N) for returned copy and O(log N) expected recursion stack.
    """
    if len(items) <= 1:
        return list(items)

    key_fn = key or (lambda x: x)
    arr = [(key_fn(item), item) for item in items]

    def _quicksort(lo: int, hi: int) -> None:
        if lo >= hi:
            return
        pivot_idx = random.randint(lo, hi)
        pivot = arr[pivot_idx][0]
        lt = lo
        gt = hi
        i = lo
        while i <= gt:
            val = arr[i][0]
            cmp_lt = val > pivot if reverse else val < pivot
            cmp_gt = val < pivot if reverse else val > pivot
            if cmp_lt:
                arr[lt], arr[i] = arr[i], arr[lt]
                lt += 1
                i += 1
            elif cmp_gt:
                arr[i], arr[gt] = arr[gt], arr[i]
                gt -= 1
            else:
                i += 1
        _quicksort(lo, lt - 1)
        _quicksort(gt + 1, hi)

    _quicksort(0, len(arr) - 1)
    return [entry[1] for entry in arr]
