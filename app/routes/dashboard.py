"""Web and API routes for role-aware Dashboard."""

from flask import Blueprint as FlaskBlueprint
from flask import render_template
from flask_login import current_user, login_required
from flask_smorest import Blueprint

from app.services.dashboard_service import get_dashboard_metrics
from app.utils.responses import api_success

dashboard_bp = FlaskBlueprint("dashboard", __name__, url_prefix="/dashboard")

api_dashboard_blp = Blueprint(
    "api_dashboard",
    __name__,
    url_prefix="/api/v1/dashboard",
    description="Role-aware dashboard analytics endpoints",
)


@dashboard_bp.get("")
@login_required
def index():
    """Render analytics dashboard."""
    metrics = get_dashboard_metrics(current_user)
    return render_template("dashboard/index.html", metrics=metrics)


@api_dashboard_blp.route("", methods=["GET"])
@login_required
def api_dashboard():
    """Return role-scoped dashboard KPIs and chart series."""
    metrics = get_dashboard_metrics(current_user)
    return api_success(data=metrics)
