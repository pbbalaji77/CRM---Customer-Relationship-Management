"""Lead pipeline service with explicit stage transition state machine."""

from app.extensions import db
from app.models.customer import Customer
from app.models.lead import LEAD_STAGES, Lead
from app.models.user import User
from app.services.audit_service import record_audit
from app.services.dsa_service import push_undo
from app.services.exceptions import ServiceError
from app.services.notification_service import notify_user
from app.utils.decorators import accessible_owner_ids, can_access_owner_id
from app.utils.security import sanitize_text

# Validated pipeline state machine transitions
ALLOWED_STAGE_TRANSITIONS: dict[str, set[str]] = {
    "New": {"Contacted", "Qualified", "Lost"},
    "Contacted": {"New", "Qualified", "Proposal", "Lost"},
    "Qualified": {"Contacted", "Proposal", "Won", "Lost"},
    "Proposal": {"Qualified", "Won", "Lost"},
    "Won": {"Proposal"},
    "Lost": {"New", "Contacted", "Qualified"},
}


def validate_stage_transition(current_stage: str, target_stage: str) -> None:
    """Validate lead stage transition against the pipeline state machine."""
    if target_stage not in LEAD_STAGES:
        raise ServiceError(f"Invalid lead stage '{target_stage}'.", status_code=422)
    if current_stage == target_stage:
        return
    allowed = ALLOWED_STAGE_TRANSITIONS.get(current_stage, set())
    if target_stage not in allowed:
        raise ServiceError(
            f"Invalid stage transition from '{current_stage}' to '{target_stage}'. "
            f"Allowed targets: {', '.join(sorted(allowed)) or 'None'}.",
            status_code=422,
        )


def list_leads(
    user: User,
    page: int = 1,
    per_page: int = 50,
    stage: str | None = None,
    assigned_to: int | None = None,
):
    """Return paginated leads visible to the user."""
    query = Lead.query.join(Customer).filter(Customer.is_deleted.is_(False))
    visible = accessible_owner_ids(user)
    if visible is not None:
        query = query.filter(Lead.assigned_to.in_(visible))
    if stage:
        query = query.filter(Lead.stage == stage)
    if assigned_to is not None:
        if visible is not None and assigned_to not in visible:
            raise ServiceError("Forbidden assignee filter.", status_code=403)
        query = query.filter(Lead.assigned_to == assigned_to)
    return query.order_by(Lead.updated_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )


def get_lead_for_user(user: User, lead_id: int) -> Lead:
    """Retrieve a lead and enforce RBAC ownership."""
    lead = db.session.get(Lead, lead_id)
    if not lead or (lead.customer and lead.customer.is_deleted):
        raise ServiceError("Lead not found.", status_code=404)
    if not can_access_owner_id(user, lead.assigned_to):
        raise ServiceError("You do not have access to this lead.", status_code=403)
    return lead


def create_lead(user: User, data: dict) -> Lead:
    """Create a new lead linked to an active customer."""
    customer = Customer.query.filter_by(
        id=data["customer_id"], is_deleted=False
    ).first()
    if not customer:
        raise ServiceError("Customer not found.", status_code=404)
    if not can_access_owner_id(user, customer.owner_id):
        raise ServiceError("Forbidden customer reference.", status_code=403)

    assigned_to = data.get("assigned_to") or user.id
    if user.is_executive and assigned_to != user.id:
        raise ServiceError("Executives can only assign leads to themselves.", status_code=403)
    if user.is_manager and assigned_to not in set(user.get_team_user_ids()):
        raise ServiceError("Managers cannot assign outside their team.", status_code=403)

    lead = Lead(
        title=sanitize_text(data["title"]),
        customer_id=customer.id,
        assigned_to=assigned_to,
        stage=data.get("stage", "New"),
        source=sanitize_text(data.get("source")),
        estimated_value=data.get("estimated_value", 0.0),
        notes=sanitize_text(data.get("notes")),
    )
    db.session.add(lead)
    db.session.flush()
    record_audit(
        action="CREATE",
        entity_type="Lead",
        entity_id=lead.id,
        after_data=lead.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    if lead.assigned_to:
        notify_user(
            user_id=lead.assigned_to,
            title="Lead Assigned",
            message=f"Lead '{lead.title}' was assigned to you.",
            category="lead_assigned",
            link="/leads",
        )
    return lead


def update_lead(user: User, lead_id: int, data: dict) -> Lead:
    """Update non-stage lead attributes."""
    lead = get_lead_for_user(user, lead_id)
    before = lead.to_dict()

    if "title" in data:
        lead.title = sanitize_text(data["title"])
    if "source" in data:
        lead.source = sanitize_text(data["source"])
    if "estimated_value" in data:
        lead.estimated_value = data["estimated_value"]
    if "notes" in data:
        lead.notes = sanitize_text(data["notes"])
    reassigned = False
    if "assigned_to" in data and data["assigned_to"] is not None:
        if user.is_executive and data["assigned_to"] != user.id:
            raise ServiceError("Executives cannot reassign leads.", status_code=403)
        if user.is_manager and data["assigned_to"] not in set(user.get_team_user_ids()):
            raise ServiceError("Managers cannot assign outside their team.", status_code=403)
        if lead.assigned_to != data["assigned_to"]:
            reassigned = True
        lead.assigned_to = data["assigned_to"]

    record_audit(
        action="UPDATE",
        entity_type="Lead",
        entity_id=lead.id,
        before_data=before,
        after_data=lead.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    if reassigned and lead.assigned_to:
        notify_user(
            user_id=lead.assigned_to,
            title="Lead Assigned",
            message=f"Lead '{lead.title}' was assigned to you.",
            category="lead_assigned",
            link="/leads",
        )
    return lead


def transition_lead_stage(
    user: User,
    lead_id: int,
    target_stage: str,
    bypass_state_machine: bool = False,
    record_undo: bool = True,
) -> tuple[Lead, str]:
    """Transition a lead's pipeline stage with state-machine validation and undo tracking."""
    lead = get_lead_for_user(user, lead_id)
    previous_stage = lead.stage
    if not bypass_state_machine:
        validate_stage_transition(previous_stage, target_stage)

    if previous_stage != target_stage:
        before = lead.to_dict()
        lead.stage = target_stage
        record_audit(
            action="STAGE_CHANGE",
            entity_type="Lead",
            entity_id=lead.id,
            before_data=before,
            after_data=lead.to_dict(),
            user_id=user.id,
        )
        db.session.commit()
        if record_undo:
            push_undo(
                user.id,
                action_type="lead_stage_change",
                entity_id=lead.id,
                previous_state={"stage": previous_stage},
            )
    return lead, previous_stage


def delete_lead(user: User, lead_id: int) -> None:
    """Delete a lead record."""
    lead = get_lead_for_user(user, lead_id)
    before = lead.to_dict()
    record_audit(
        action="DELETE",
        entity_type="Lead",
        entity_id=lead.id,
        before_data=before,
        user_id=user.id,
    )
    db.session.delete(lead)
    db.session.commit()
