"""CSV and Excel (openpyxl) export service for customers, deals, and activities."""

import csv
import io

from openpyxl import Workbook
from openpyxl.styles import Font

from app.models.activity import Activity
from app.models.customer import Customer
from app.models.deal import Deal
from app.models.user import User
from app.services.exceptions import ServiceError
from app.utils.decorators import accessible_owner_ids


def _fetch_report_rows(user: User, entity: str) -> tuple[list[str], list[list]]:
    """Query role-scoped rows and headers for the requested report entity."""
    visible = accessible_owner_ids(user)

    if entity == "customers":
        q = Customer.query.filter_by(is_deleted=False)
        if visible is not None:
            q = q.filter(Customer.owner_id.in_(visible))
        items = q.order_by(Customer.created_at.desc()).all()
        headers = ["ID", "Name", "Email", "Phone", "Company", "City", "Owner", "Created At"]
        rows = [
            [
                c.id,
                c.name,
                c.email,
                c.phone or "",
                c.company or "",
                c.city or "",
                c.owner.name if c.owner else "",
                c.created_at.isoformat() if c.created_at else "",
            ]
            for c in items
        ]
        return headers, rows

    if entity == "deals":
        q = Deal.query.join(Customer).filter(Customer.is_deleted.is_(False))
        if visible is not None:
            q = q.filter(Deal.owner_id.in_(visible))
        items = q.order_by(Deal.created_at.desc()).all()
        headers = [
            "ID",
            "Title",
            "Customer",
            "Value",
            "Currency",
            "Probability",
            "Status",
            "Expected Close",
            "Owner",
        ]
        rows = [
            [
                d.id,
                d.title,
                d.customer.name if d.customer else "",
                float(d.value or 0),
                d.currency,
                d.probability,
                d.status,
                d.expected_close_date.isoformat() if d.expected_close_date else "",
                d.owner.name if d.owner else "",
            ]
            for d in items
        ]
        return headers, rows

    if entity == "activities":
        q = Activity.query.join(Customer).filter(Customer.is_deleted.is_(False))
        if visible is not None:
            q = q.filter(Customer.owner_id.in_(visible))
        items = q.order_by(Activity.occurred_at.desc()).all()
        headers = ["ID", "Customer", "Type", "Subject", "Description", "User", "Occurred At"]
        rows = [
            [
                a.id,
                a.customer.name if a.customer else "",
                a.activity_type,
                a.subject,
                a.description or "",
                a.user.name if a.user else "",
                a.occurred_at.isoformat() if a.occurred_at else "",
            ]
            for a in items
        ]
        return headers, rows

    raise ServiceError(f"Unsupported report entity '{entity}'.", status_code=400)


def generate_report(user: User, entity: str, fmt: str = "csv") -> tuple[bytes, str, str]:
    """Generate CSV or XLSX report bytes along with mimetype and filename."""
    headers, rows = _fetch_report_rows(user, entity)
    fmt_clean = (fmt or "csv").strip().lower()

    if fmt_clean == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        writer.writerows(rows)
        return buf.getvalue().encode("utf-8"), "text/csv", f"{entity}_report.csv"

    if fmt_clean in ("xlsx", "excel"):
        wb = Workbook()
        ws = wb.active
        ws.title = entity.capitalize()
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for row in rows:
            ws.append(row)
        out = io.BytesIO()
        wb.save(out)
        return (
            out.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"{entity}_report.xlsx",
        )

    raise ServiceError(f"Unsupported export format '{fmt}'. Use csv or xlsx.", status_code=400)
