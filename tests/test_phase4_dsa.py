"""Phase 4 tests: unit tests, sorting benchmarks, and feature integration for all DSA modules."""

import random
import time
from datetime import datetime, timedelta, timezone

from app.dsa import (
    CustomerTrie,
    HashSet,
    LRUCache,
    MinHeapPriorityQueue,
    TopKHeap,
    UndoStack,
    binary_search,
    lower_bound,
    merge_sort,
    quick_sort,
    range_search,
)
from app.dsa.undo_stack import UndoAction
from app.models import Task
from app.services.reminder_service import pop_due_tasks


def test_trie_insert_search_update_remove():
    """Unit test CustomerTrie prefix search, updates, and pruning."""
    trie = CustomerTrie()
    trie.insert(1, "Alice Johnson", {"id": 1, "name": "Alice Johnson", "owner_id": 1})
    trie.insert(2, "Alicia Keys", {"id": 2, "name": "Alicia Keys", "owner_id": 2})
    trie.insert(3, "Bob Marley", {"id": 3, "name": "Bob Marley", "owner_id": 1})

    res = trie.search_prefix("ali")
    assert {r["id"] for r in res} == {1, 2}

    # Owner scoping
    scoped = trie.search_prefix("ali", allowed_owner_ids={1})
    assert [r["id"] for r in scoped] == [1]

    # Update name
    trie.insert(1, "Zara Johnson", {"id": 1, "name": "Zara Johnson", "owner_id": 1})
    assert {r["id"] for r in trie.search_prefix("ali")} == {2}
    assert {r["id"] for r in trie.search_prefix("zar")} == {1}

    # Remove
    assert trie.remove(2) is True
    assert trie.search_prefix("ali") == []


def test_min_heap_priority_queue():
    """Unit test MinHeapPriorityQueue ordering and heapify."""
    pq: MinHeapPriorityQueue[str] = MinHeapPriorityQueue()
    pq.push((30, 1), "later-high")
    pq.push((10, 2), "soon-medium")
    pq.push((10, 0), "soon-urgent")
    pq.push((20, 3), "mid-low")

    order = [pq.pop()[1] for _ in range(len(pq))]
    assert order == ["soon-urgent", "soon-medium", "mid-low", "later-high"]


def test_lru_cache_eviction_and_promotion():
    """Unit test LRUCache O(1) get/put/evict/invalidate behavior."""
    cache: LRUCache[int, str] = LRUCache(capacity=2)
    cache.put(1, "one")
    cache.put(2, "two")
    assert cache.get(1) == "one"  # Promotes 1; 2 is now LRU
    cache.put(3, "three")  # Evicts 2
    assert cache.get(2) is None
    assert cache.get(1) == "one"
    assert cache.get(3) == "three"
    assert cache.invalidate(1) is True
    assert cache.get(1) is None


def test_merge_sort_quick_sort_and_benchmark():
    """Unit test Merge Sort & Quick Sort correctness and benchmark against sorted()."""
    rng = random.Random(42)
    data = [{"id": i, "val": rng.randint(1, 5000)} for i in range(2500)]

    t0 = time.perf_counter()
    builtin_sorted = sorted(data, key=lambda x: x["val"])
    t_builtin = time.perf_counter() - t0

    t1 = time.perf_counter()
    merged = merge_sort(data, key=lambda x: x["val"])
    t_merge = time.perf_counter() - t1

    t2 = time.perf_counter()
    quicked = quick_sort(data, key=lambda x: x["val"])
    t_quick = time.perf_counter() - t2

    assert [x["val"] for x in merged] == [x["val"] for x in builtin_sorted]
    assert [x["val"] for x in quicked] == [x["val"] for x in builtin_sorted]

    # Verify reverse sorting as well
    rev_merged = merge_sort(data[:50], key=lambda x: x["val"], reverse=True)
    rev_quick = quick_sort(data[:50], key=lambda x: x["val"], reverse=True)
    expected_rev = [x["val"] for x in sorted(data[:50], key=lambda x: x["val"], reverse=True)]
    assert [x["val"] for x in rev_merged] == expected_rev
    assert [x["val"] for x in rev_quick] == expected_rev

    # Sanity bound on benchmark timings
    assert t_merge < 2.0 and t_quick < 2.0 and t_builtin < 1.0


def test_binary_search_and_range_search():
    """Unit test binary_search, lower_bound, and range_search."""
    arr = [{"val": v} for v in [10, 20, 20, 35, 50, 80]]
    idx = binary_search(arr, 35, key=lambda x: x["val"])
    assert idx == 3
    assert binary_search(arr, 99, key=lambda x: x["val"]) == -1
    assert lower_bound(arr, 20, key=lambda x: x["val"]) == 1
    ranged = range_search(arr, 20, 50, key=lambda x: x["val"])
    assert [x["val"] for x in ranged] == [20, 20, 35, 50]


def test_top_k_heap():
    """Unit test TopKHeap retention and descending output."""
    heap: TopKHeap[str] = TopKHeap(k=3)
    for uid, (name, rev) in enumerate(
        [("A", 100), ("B", 500), ("C", 250), ("D", 900), ("E", 400)], start=1
    ):
        heap.push(rev, uid, f"{name}:{rev}")
    assert heap.top_k() == ["D:900", "B:500", "E:400"]


def test_undo_stack_and_hash_set():
    """Unit test UndoStack LIFO behavior and HashSet separate chaining/rehashing."""
    stack = UndoStack(max_depth=3)
    stack.push(UndoAction("customer_delete", 1, {}))
    stack.push(UndoAction("lead_stage_change", 2, {"stage": "New"}))
    assert stack.pop().entity_id == 2
    assert stack.pop().entity_id == 1
    assert stack.pop() is None

    h = HashSet(initial_capacity=8)
    for i in range(50):
        assert h.add(f"key_{i}@test.com") is True
    assert h.add("key_5@test.com") is False
    assert "key_49@test.com" in h
    assert h.remove("key_5@test.com") is True
    assert "key_5@test.com" not in h


def test_dsa_wired_into_crm_endpoints(
    client, admin_user, executive_user, manager_user, login_as
):
    """Verify Trie autocomplete, LRU cache, Deal sort/search/leaderboard, and Undo endpoints."""
    login_as(admin_user.email, "AdminPass@123!")

    # Create customers -> updates Trie
    c1 = client.post(
        "/api/v1/customers",
        json={"name": "Acme Alpha", "email": "alpha@acme.test", "owner_id": executive_user.id},
    ).get_json()["data"]
    c2 = client.post(
        "/api/v1/customers",
        json={"name": "Acme Beta", "email": "beta@acme.test", "owner_id": manager_user.id},
    ).get_json()["data"]

    # Trie autocomplete endpoint (/api/customers/autocomplete)
    auto = client.get("/api/customers/autocomplete?q=acm")
    assert auto.status_code == 200
    names = {item["name"] for item in auto.get_json()["data"]["suggestions"]}
    assert names == {"Acme Alpha", "Acme Beta"}

    # LRU Cache hit + /recent
    first_get = client.get(f"/api/v1/customers/{c1['id']}")
    assert first_get.get_json()["meta"]["cache_hit"] is False
    second_get = client.get(f"/api/v1/customers/{c1['id']}")
    assert second_get.get_json()["meta"]["cache_hit"] is True

    recent = client.get("/api/v1/customers/recent").get_json()["data"]
    assert recent[0]["id"] == c1["id"]

    # Soft delete customer -> removed from Trie, then Undo via Stack restores it!
    client.delete(f"/api/v1/customers/{c1['id']}")
    after_del = client.get("/api/customers/autocomplete?q=acme+alpha").get_json()[
        "data"
    ]["suggestions"]
    assert after_del == []

    undo_del = client.post("/api/v1/undo")
    assert undo_del.status_code == 200
    assert undo_del.get_json()["data"]["undone"] == "customer_delete"
    after_undo = client.get("/api/customers/autocomplete?q=acme+alpha").get_json()[
        "data"
    ]["suggestions"]
    assert len(after_undo) == 1

    # Lead stage change + Undo via Stack
    lead = client.post(
        "/api/v1/leads",
        json={"title": "Undo Lead", "customer_id": c1["id"], "assigned_to": executive_user.id},
    ).get_json()["data"]
    client.patch(f"/api/v1/leads/{lead['id']}/stage", json={"stage": "Contacted"})
    undo_stage = client.post("/api/v1/undo")
    assert undo_stage.status_code == 200
    assert undo_stage.get_json()["data"]["stage"] == "New"

    # Deals -> Merge/Quick sort, Binary Search lookup, Top-K leaderboard
    client.post(
        "/api/v1/deals",
        json={
            "title": "D1",
            "customer_id": c1["id"],
            "owner_id": executive_user.id,
            "value": 10000,
            "status": "Won",
        },
    )
    client.post(
        "/api/v1/deals",
        json={
            "title": "D2",
            "customer_id": c2["id"],
            "owner_id": manager_user.id,
            "value": 35000,
            "status": "Won",
        },
    )
    sorted_deals = client.get("/api/v1/deals/sorted?algo=quick&sort_dir=asc").get_json()["data"]
    assert [d["value"] for d in sorted_deals] == [10000.0, 35000.0]

    lookup = client.get("/api/v1/deals/lookup?value=35000")
    assert lookup.status_code == 200
    assert lookup.get_json()["data"]["title"] == "D2"

    board = client.get("/api/v1/deals/leaderboard?k=1").get_json()["data"]
    assert len(board) == 1
    assert board[0]["user_id"] == manager_user.id


def test_reminder_service_min_heap(app, db, executive_user):
    """Verify reminder_service pops only due tasks ordered by due_date and priority."""
    now = datetime.now(timezone.utc)
    t_future = Task(
        title="Next week",
        assigned_to=executive_user.id,
        due_date=now + timedelta(days=7),
        priority="urgent",
        status="pending",
    )
    t_due_low = Task(
        title="Due low",
        assigned_to=executive_user.id,
        due_date=now + timedelta(minutes=15),
        priority="low",
        status="pending",
    )
    t_due_urgent = Task(
        title="Due urgent",
        assigned_to=executive_user.id,
        due_date=now + timedelta(minutes=15),
        priority="urgent",
        status="pending",
    )
    db.session.add_all([t_future, t_due_low, t_due_urgent])
    db.session.commit()

    due = pop_due_tasks(horizon_minutes=30, now=now)
    assert [t.title for t in due] == ["Due urgent", "Due low"]
