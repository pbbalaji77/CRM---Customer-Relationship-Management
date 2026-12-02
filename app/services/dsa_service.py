"""Integration layer wiring custom DSA structures into CRM features."""

from flask import current_app

from app.dsa import (
    CustomerTrie,
    LRUCache,
    TopKHeap,
    UndoStack,
    binary_search,
    merge_sort,
    quick_sort,
    range_search,
)
from app.dsa.undo_stack import UndoAction
from app.models.customer import Customer
from app.models.deal import Deal
from app.models.user import User
from app.services.exceptions import ServiceError
from app.utils.decorators import accessible_owner_ids, can_access_owner_id


class DSAContainer:
    """Holds per-app DSA instances for autocomplete, LRU caching, and undo stacks."""

    def __init__(self, cache_capacity: int = 128) -> None:
        self.customer_trie = CustomerTrie()
        self.trie_loaded = False
        self.customer_cache: LRUCache[int, dict] = LRUCache(capacity=cache_capacity)
        self.undo_stacks: dict[int, UndoStack] = {}

    def get_undo_stack(self, user_id: int) -> UndoStack:
        if user_id not in self.undo_stacks:
            self.undo_stacks[user_id] = UndoStack(max_depth=25)
        return self.undo_stacks[user_id]


def get_dsa() -> DSAContainer:
    """Return the DSAContainer attached to the current Flask app."""
    container = current_app.extensions.get("dsa")
    if container is None:
        container = DSAContainer()
        current_app.extensions["dsa"] = container
    return container


def ensure_trie_loaded() -> CustomerTrie:
    """Populate the CustomerTrie from active DB records on first use."""
    dsa = get_dsa()
    if not dsa.trie_loaded:
        active = Customer.query.filter_by(is_deleted=False).all()
        records = [
            {
                "id": c.id,
                "name": c.name,
                "email": c.email,
                "company": c.company,
                "owner_id": c.owner_id,
            }
            for c in active
        ]
        dsa.customer_trie.rebuild(records)
        dsa.trie_loaded = True
    return dsa.customer_trie


def sync_trie_upsert(customer: Customer) -> None:
    """Insert or update a customer in the autocomplete Trie."""
    trie = ensure_trie_loaded()
    if customer.is_deleted:
        trie.remove(customer.id)
    else:
        trie.insert(
            customer.id,
            customer.name,
            {
                "id": customer.id,
                "name": customer.name,
                "email": customer.email,
                "company": customer.company,
                "owner_id": customer.owner_id,
            },
        )


def sync_trie_remove(customer_id: int) -> None:
    """Remove a customer from the autocomplete Trie."""
    trie = ensure_trie_loaded()
    trie.remove(customer_id)


def autocomplete_customers(
    user: User, prefix: str, limit: int = 10
) -> list[dict]:
    """Return customer autocomplete matches from Trie respecting RBAC."""
    trie = ensure_trie_loaded()
    visible = accessible_owner_ids(user)
    allowed = set(visible) if visible is not None else None
    return trie.search_prefix(prefix, limit=limit, allowed_owner_ids=allowed)


def cache_customer_dict(customer_dict: dict) -> None:
    """Store customer snapshot in the LRU cache."""
    get_dsa().customer_cache.put(customer_dict["id"], customer_dict)


def get_cached_customer_dict(user: User, customer_id: int) -> dict | None:
    """Fetch customer from LRU cache if present and authorized."""
    cached = get_dsa().customer_cache.get(customer_id)
    if cached is None:
        return None
    if not can_access_owner_id(user, cached.get("owner_id")):
        raise ServiceError("You do not have access to this customer.", status_code=403)
    return cached


def invalidate_customer_cache(customer_id: int) -> None:
    """Invalidate a customer entry from the LRU cache."""
    get_dsa().customer_cache.invalidate(customer_id)


def get_recent_customers(user: User, limit: int = 10) -> list[dict]:
    """Return recently viewed customers from LRU cache visible to user."""
    all_recent = get_dsa().customer_cache.values_mru()
    out: list[dict] = []
    for item in all_recent:
        if can_access_owner_id(user, item.get("owner_id")):
            out.append(item)
            if len(out) >= limit:
                break
    return out


def push_undo(user_id: int, action_type: str, entity_id: int, previous_state: dict) -> None:
    """Push a reversible action onto the user's session UndoStack."""
    stack = get_dsa().get_undo_stack(user_id)
    stack.push(
        UndoAction(
            action_type=action_type,
            entity_id=entity_id,
            previous_state=previous_state,
        )
    )


def pop_and_undo(user: User) -> dict:
    """Pop the latest UndoAction for user and restore its previous state."""
    stack = get_dsa().get_undo_stack(user.id)
    action = stack.pop()
    if action is None:
        raise ServiceError("Nothing to undo.", status_code=404)

    if action.action_type == "customer_delete":
        from app.services.customer_service import restore_customer

        restored = restore_customer(user, action.entity_id)
        return {
            "undone": "customer_delete",
            "entity_id": restored.id,
            "message": f"Restored customer '{restored.name}'.",
        }

    if action.action_type == "lead_stage_change":
        from app.services.lead_service import transition_lead_stage

        prev_stage = action.previous_state["stage"]
        lead, _ = transition_lead_stage(
            user, action.entity_id, prev_stage, bypass_state_machine=True, record_undo=False
        )
        return {
            "undone": "lead_stage_change",
            "entity_id": lead.id,
            "stage": lead.stage,
            "message": f"Reverted lead '{lead.title}' back to '{lead.stage}'.",
        }

    raise ServiceError("Unsupported undo action.", status_code=400)


def get_sorted_and_filtered_deals(
    user: User,
    sort_by: str = "value",
    algo: str = "merge",
    sort_dir: str = "desc",
    min_value: float | None = None,
    max_value: float | None = None,
) -> list[dict]:
    """Fetch accessible deals and sort/filter in memory using custom DSA algorithms."""
    query = Deal.query.join(Customer).filter(Customer.is_deleted.is_(False))
    visible = accessible_owner_ids(user)
    if visible is not None:
        query = query.filter(Deal.owner_id.in_(visible))

    deals = [d.to_dict() for d in query.all()]
    if not deals:
        return []

    if min_value is not None or max_value is not None:
        sorted_asc = merge_sort(deals, key=lambda d: d["value"], reverse=False)
        lo = min_value if min_value is not None else float("-inf")
        hi = max_value if max_value is not None else float("inf")
        deals = range_search(sorted_asc, lo, hi, key=lambda d: d["value"])

    key_map = {
        "value": lambda d: d["value"],
        "probability": lambda d: d["probability"],
        "title": lambda d: (d["title"] or "").lower(),
    }
    key_fn = key_map.get(sort_by, key_map["value"])
    reverse = sort_dir == "desc"

    if algo == "quick":
        return quick_sort(deals, key=key_fn, reverse=reverse)
    return merge_sort(deals, key=key_fn, reverse=reverse)


def lookup_deal_by_value(user: User, target_value: float) -> dict | None:
    """Sort accessible deals by value and locate an exact match using binary search."""
    query = Deal.query.join(Customer).filter(Customer.is_deleted.is_(False))
    visible = accessible_owner_ids(user)
    if visible is not None:
        query = query.filter(Deal.owner_id.in_(visible))
    deals = merge_sort(
        [d.to_dict() for d in query.all()], key=lambda d: d["value"], reverse=False
    )
    idx = binary_search(deals, target_value, key=lambda d: d["value"])
    return deals[idx] if idx != -1 else None


def get_top_salespeople_by_revenue(user: User, k: int = 5) -> list[dict]:
    """Compute Top-K revenue leaderboard using custom TopKHeap."""
    query = Deal.query.join(Customer).filter(
        Customer.is_deleted.is_(False), Deal.status == "Won"
    )
    visible = accessible_owner_ids(user)
    if visible is not None:
        query = query.filter(Deal.owner_id.in_(visible))

    totals: dict[int, dict] = {}
    for deal in query.all():
        if deal.owner_id is None:
            continue
        entry = totals.setdefault(
            deal.owner_id,
            {
                "user_id": deal.owner_id,
                "name": deal.owner.name if deal.owner else f"User {deal.owner_id}",
                "total_revenue": 0.0,
                "deals_won": 0,
            },
        )
        entry["total_revenue"] += float(deal.value or 0)
        entry["deals_won"] += 1

    heap: TopKHeap[dict] = TopKHeap(k=k)
    for uid, summary in totals.items():
        summary["total_revenue"] = round(summary["total_revenue"], 2)
        heap.push(summary["total_revenue"], uid, summary)
    return heap.top_k()
