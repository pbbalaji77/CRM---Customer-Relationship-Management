"""Custom data structures and algorithms implemented from scratch for CRM Pro."""

from app.dsa.binary_search import binary_search, lower_bound, range_search
from app.dsa.hash_set import HashSet
from app.dsa.lru_cache import LRUCache
from app.dsa.min_heap import MinHeapPriorityQueue
from app.dsa.sorting import merge_sort, quick_sort
from app.dsa.top_k_heap import TopKHeap
from app.dsa.trie import CustomerTrie
from app.dsa.undo_stack import UndoStack

__all__ = [
    "CustomerTrie",
    "MinHeapPriorityQueue",
    "LRUCache",
    "merge_sort",
    "quick_sort",
    "binary_search",
    "lower_bound",
    "range_search",
    "TopKHeap",
    "UndoStack",
    "HashSet",
]
