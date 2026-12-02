"""Web and API routes for CSV & Excel reporting."""

from flask import Blueprint as FlaskBlueprint
from flask import Response, render_template, request
from flask_login import current_user, login_required
from flask_smorest import Blueprint

from app.services.exceptions import ServiceError
from app.services.report_service import generate_report
from app.utils.responses import api_error

reports_bp = FlaskBlueprint("reports", __name__, url_prefix="/reports")

api_reports_blp = Blueprint(
    "api_reports",
    __name__,
    url_prefix="/api/v1/reports",
    description="CSV and Excel report export endpoints",
)


@reports_bp.get("")
@login_required
def index():
    """Reports export hub page."""
    return render_template("reports/index.html")


@reports_bp.get("/export/<string:entity>/<string:fmt>")
@login_required
def export_report(entity: str, fmt: str):
    """Download CSV or Excel report for customers, deals, or activities."""
    try:
        content, mimetype, filename = generate_report(current_user, entity, fmt)
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)
    return Response(
        content,
        mimetype=mimetype,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@api_reports_blp.route("/<string:entity>", methods=["GET"])
@login_required
def api_export_report(entity: str):
    """API endpoint to export customers, deals, or activities as CSV or XLSX."""
    fmt = request.args.get("format", "csv")
    try:
        content, mimetype, filename = generate_report(current_user, entity, fmt)
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)
    return Response(
        content,
        mimetype=mimetype,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
