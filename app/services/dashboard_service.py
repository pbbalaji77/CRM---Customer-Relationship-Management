"""Role-aware dashboard aggregation service."""

from collections import defaultdict
from datetime import datetime, time, timedelta, timezone

from app.models.base import ensure_utc
from app.models.customer import Customer
from app.models.deal import Deal
from app.models.lead import LEAD_STAGES, Lead
from app.models.task import Task
from app.models.user import User
from app.services.dsa_service import get_top_salespeople_by_revenue
from app.utils.decorators import accessible_owner_ids


def get_dashboard_metrics(user: User) -> dict:
    """Compute role-scoped KPIs, funnel counts, monthly revenue, and top performers."""
    visible = accessible_owner_ids(user)

    # 1. Total active customers
    cust_q = Customer.query.filter_by(is_deleted=False)
    if visible is not None:
        cust_q = cust_q.filter(Customer.owner_id.in_(visible))
    total_customers = cust_q.count()

    # 2. Leads by stage (funnel)
    lead_q = Lead.query.join(Customer).filter(Customer.is_deleted.is_(False))
    if visible is not None:
        lead_q = lead_q.filter(Lead.assigned_to.in_(visible))
    stage_counts = {stage: 0 for stage in LEAD_STAGES}
    for lead in lead_q.all():
        stage_counts[lead.stage] = stage_counts.get(lead.stage, 0) + 1

    # 3. Revenue won per month (last 6 months)
    now = datetime.now(timezone.utc)
    month_keys: list[str] = []
    for offset in range(5, -1, -1):
        # Compute year/month cleanly going backward
        total_months = now.year * 12 + (now.month - 1) - offset
        y, m = divmod(total_months, 12)
        month_keys.append(f"{y:04d}-{m + 1:02d}")

    monthly_revenue: dict[str, float] = defaultdict(float)
    deal_q = Deal.query.join(Customer).filter(
        Customer.is_deleted.is_(False), Deal.status == "Won"
    )
    if visible is not None:
        deal_q = deal_q.filter(Deal.owner_id.in_(visible))

    total_won_revenue = 0.0
    for deal in deal_q.all():
        val = float(deal.value or 0)
        total_won_revenue += val
        ref_dt = ensure_utc(deal.closed_at or deal.updated_at or deal.created_at)
        if ref_dt:
            key = ref_dt.strftime("%Y-%m")
            monthly_revenue[key] += val

    revenue_series = [
        {"month": k, "revenue": round(monthly_revenue.get(k, 0.0), 2)}
        for k in month_keys
    ]

    # 4. Top performers using TopKHeap
    top_performers = get_top_salespeople_by_revenue(user, k=5)

    # 5. Tasks due today
    today_start = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
    today_end = today_start + timedelta(days=1)
    task_q = Task.query.filter(
        Task.status.in_(["pending", "in_progress"]),
        Task.due_date >= today_start,
        Task.due_date < today_end,
    )
    if visible is not None:
        task_q = task_q.filter(Task.assigned_to.in_(visible))
    tasks_due_today = [t.to_dict() for t in task_q.order_by(Task.due_date.asc()).all()]

    return {
        "total_customers": total_customers,
        "total_leads": sum(stage_counts.values()),
        "total_won_revenue": round(total_won_revenue, 2),
        "leads_by_stage": stage_counts,
        "monthly_revenue": revenue_series,
        "top_performers": top_performers,
        "tasks_due_today_count": len(tasks_due_today),
        "tasks_due_today": tasks_due_today,
    }
