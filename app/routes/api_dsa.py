"""REST API endpoints powered by custom DSA structures."""

from flask import Blueprint as FlaskBlueprint
from flask import request
from flask_login import current_user, login_required
from flask_smorest import Blueprint

from app.services.dsa_service import (
    autocomplete_customers,
    get_recent_customers,
    get_sorted_and_filtered_deals,
    get_top_salespeople_by_revenue,
    lookup_deal_by_value,
    pop_and_undo,
)
from app.services.exceptions import ServiceError
from app.utils.responses import api_error, api_success

api_dsa_blp = Blueprint(
    "api_dsa",
    __name__,
    url_prefix="/api/v1",
    description="DSA-powered autocomplete, sorting, lookup, leaderboard, and undo endpoints",
)

# Exact path /api/customers/autocomplete requested in Section 3
autocomplete_alias_bp = FlaskBlueprint("autocomplete_alias", __name__)


@autocomplete_alias_bp.get("/api/customers/autocomplete")
@login_required
def customer_autocomplete_alias():
    """Autocomplete customer names using the in-memory CustomerTrie."""
    q = request.args.get("q", "").strip()
    limit = min(25, max(1, request.args.get("limit", 10, type=int)))
    suggestions = autocomplete_customers(current_user, q, limit=limit)
    return api_success(data={"suggestions": suggestions, "query": q})


@api_dsa_blp.route("/customers/autocomplete", methods=["GET"])
@login_required
def api_customer_autocomplete():
    """Autocomplete customer names via CustomerTrie."""
    q = request.args.get("q", "").strip()
    limit = min(25, max(1, request.args.get("limit", 10, type=int)))
    suggestions = autocomplete_customers(current_user, q, limit=limit)
    return api_success(data={"suggestions": suggestions, "query": q})


@api_dsa_blp.route("/customers/recent", methods=["GET"])
@login_required
def api_recent_customers():
    """Return recently viewed customers from the LRU cache."""
    limit = min(50, max(1, request.args.get("limit", 10, type=int)))
    recent = get_recent_customers(current_user, limit=limit)
    return api_success(data=recent)


@api_dsa_blp.route("/deals/sorted", methods=["GET"])
@login_required
def api_deals_sorted():
    """Return deals sorted via custom Merge Sort or Quick Sort and optional Binary Search range."""
    sort_by = request.args.get("sort_by", "value")
    algo = request.args.get("algo", "merge")
    sort_dir = request.args.get("sort_dir", "desc")
    min_value = request.args.get("min_value", type=float)
    max_value = request.args.get("max_value", type=float)

    deals = get_sorted_and_filtered_deals(
        current_user,
        sort_by=sort_by,
        algo=algo,
        sort_dir=sort_dir,
        min_value=min_value,
        max_value=max_value,
    )
    return api_success(data=deals, meta={"algorithm": algo, "sort_by": sort_by})


@api_dsa_blp.route("/deals/lookup", methods=["GET"])
@login_required
def api_deals_lookup():
    """Locate a deal by exact monetary value using Binary Search."""
    value = request.args.get("value", type=float)
    if value is None:
        return api_error("Query parameter 'value' is required.", status_code=400)
    match = lookup_deal_by_value(current_user, value)
    if match is None:
        return api_error(f"No deal found with value {value}.", status_code=404)
    return api_success(data=match)


@api_dsa_blp.route("/deals/leaderboard", methods=["GET"])
@login_required
def api_deals_leaderboard():
    """Return top-K salespeople ranked by won deal revenue using TopKHeap."""
    k = min(50, max(1, request.args.get("k", 5, type=int)))
    top = get_top_salespeople_by_revenue(current_user, k=k)
    return api_success(data=top, meta={"k": k})


@api_dsa_blp.route("/undo", methods=["POST"])
@login_required
def api_undo_last_action():
    """Undo the authenticated user's most recent customer delete or lead stage change."""
    try:
        result = pop_and_undo(current_user)
        return api_success(data=result)
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)
