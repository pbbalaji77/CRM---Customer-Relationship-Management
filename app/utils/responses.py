"""Consistent API response envelope and pagination helpers."""

from math import ceil
from typing import Any

from flask import jsonify


def pagination_meta(page: int, per_page: int, total: int) -> dict[str, int]:
    """Build standard pagination metadata dictionary."""
    pages = max(1, ceil(total / per_page)) if per_page > 0 else 1
    return {
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": pages,
    }


def api_success(
    data: Any = None,
    meta: dict[str, Any] | None = None,
    status_code: int = 200,
):
    """Return a standardized JSON success response."""
    return (
        jsonify(
            {
                "success": True,
                "data": data,
                "error": None,
                "meta": meta,
            }
        ),
        status_code,
    )


def api_error(
    message: str,
    status_code: int = 400,
    details: Any = None,
    code: str | None = None,
):
    """Return a standardized JSON error response."""
    error_payload: dict[str, Any] = {
        "message": message,
        "status": status_code,
    }
    if code:
        error_payload["code"] = code
    if details is not None:
        error_payload["details"] = details

    return (
        jsonify(
            {
                "success": False,
                "data": None,
                "error": error_payload,
                "meta": None,
            }
        ),
        status_code,
    )
