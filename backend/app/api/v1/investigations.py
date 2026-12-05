from typing import List, Optional
from datetime import datetime, timezone
import random
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.investigation import Investigation, InvestigationNote
from app.models.alert import AnomalyAlert
from app.models.transaction import Transaction
from app.models.user import User
from app.models.audit_log import AuditLog
from app.schemas.investigation import (
    InvestigationOut, InvestigationCreate, InvestigationUpdate,
    InvestigationNoteCreate, InvestigationNoteOut
)
from app.api.deps import get_current_user, require_write_access

router = APIRouter(prefix="/investigations", tags=["Investigations"])

VALID_STATUSES = {"New", "Under Review", "Escalated", "Resolved", "Dismissed"}

def format_investigation_out(inv: Investigation) -> InvestigationOut:
    alert = inv.alert
    tx = alert.transaction if alert else None
    biz = tx.business if tx else None

    notes_out = [
        InvestigationNoteOut(
            id=n.id,
            investigation_id=n.investigation_id,
            author_id=n.author_id,
            author_name=n.author.full_name if n.author else "System",
            note=n.note,
            created_at=n.created_at
        )
        for n in inv.notes
    ]

    return InvestigationOut(
        id=inv.id,
        alert_id=inv.alert_id,
        case_reference=inv.case_reference,
        assigned_to=inv.assigned_to,
        assignee_name=inv.assignee.full_name if inv.assignee else None,
        status=inv.status,
        priority=inv.priority,
        findings=inv.findings,
        resolution=inv.resolution,
        created_by=inv.created_by,
        creator_name=inv.creator.full_name if inv.creator else None,
        created_at=inv.created_at,
        updated_at=inv.updated_at,
        closed_at=inv.closed_at,
        anomaly_type=alert.anomaly_type if alert else None,
        risk_level=alert.risk_level if alert else None,
        risk_score=alert.risk_score if alert else None,
        invoice_number=tx.invoice_number if tx else None,
        business_name=biz.display_name if biz else None,
        business_reference=biz.business_reference if biz else None,
        total_amount=float(tx.total_amount) if tx else None,
        notes=notes_out
    )

@router.get("", response_model=List[InvestigationOut])
def get_investigations(
    response: Response,
    scope: Optional[str] = Query(None, description="'personal' or 'all'"),
    case_status: Optional[str] = Query(None, alias="status"),
    priority: Optional[str] = Query(None),
    assigned_to: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Retrieve case files with filtering and pagination for the signed-in user's dedicated account."""
    from sqlalchemy import or_
    query = db.query(Investigation).outerjoin(AnomalyAlert, AnomalyAlert.id == Investigation.alert_id).outerjoin(
        Transaction, Transaction.id == AnomalyAlert.transaction_id
    )

    is_personal = (scope != "all") or (current_user.role not in ("Administrator", "Auditor"))
    if is_personal:
        query = query.filter(
            or_(
                Investigation.created_by == current_user.id,
                Investigation.assigned_to == current_user.id,
                Transaction.user_id == current_user.id,
                Transaction.user_id.is_(None),
            )
        )

    if case_status:
        query = query.filter(Investigation.status == case_status)
    if priority:
        query = query.filter(Investigation.priority == priority)
    if assigned_to:
        query = query.filter(Investigation.assigned_to == assigned_to)

    response.headers["X-Total-Count"] = str(query.count())
    offset = (page - 1) * page_size
    cases = query.order_by(Investigation.updated_at.desc()).offset(offset).limit(page_size).all()
    return [format_investigation_out(c) for c in cases]

@router.post("", response_model=InvestigationOut)
def create_investigation(
    case_data: InvestigationCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_write_access)
):
    """Open a new investigation case linked to an anomaly alert."""
    alert = db.query(AnomalyAlert).filter(AnomalyAlert.id == case_data.alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Referenced alert does not exist.")

    # Check if a case already exists for this alert
    existing_case = db.query(Investigation).filter(Investigation.alert_id == case_data.alert_id).first()
    if existing_case:
        return format_investigation_out(existing_case)

    # Generate sequential case reference
    year = datetime.now(timezone.utc).year
    rand_seq = random.randint(1000, 9999)
    case_ref = f"INV-{year}-{rand_seq}"

    case = Investigation(
        alert_id=alert.id,
        case_reference=case_ref,
        assigned_to=case_data.assigned_to or current_user.id,
        status="New",
        priority=case_data.priority,
        findings=case_data.findings,
        resolution=case_data.resolution,
        created_by=current_user.id
    )
    db.add(case)
    db.flush()

    # Add initial note if provided
    if case_data.initial_note:
        note = InvestigationNote(
            investigation_id=case.id,
            author_id=current_user.id,
            note=case_data.initial_note
        )
        db.add(note)

    # Update alert status to Investigating
    alert.alert_status = "Investigating"
    alert.reviewed_at = datetime.now(timezone.utc)

    # Audit log
    audit = AuditLog(
        actor_id=current_user.id,
        action="INVESTIGATION_OPEN",
        entity_type="Investigation",
        entity_id=case.id,
        metadata_json=f'{{"case_reference": "{case_ref}", "alert_id": "{alert.id}"}}'
    )
    db.add(audit)
    db.commit()

    return format_investigation_out(case)

@router.get("/{investigation_id}", response_model=InvestigationOut)
def get_investigation(investigation_id: str, db: Session = Depends(get_db), _user = Depends(get_current_user)):
    """Retrieve full case dossier by ID."""
    case = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Investigation case not found")
    return format_investigation_out(case)

@router.patch("/{investigation_id}", response_model=InvestigationOut)
def update_investigation(
    investigation_id: str,
    update_data: InvestigationUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_write_access)
):
    """Update case status, priority, reviewer assignment, findings, or resolution."""
    case = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Investigation case not found")

    changes = {}

    if update_data.status and update_data.status != case.status:
        if update_data.status not in VALID_STATUSES:
            raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of {VALID_STATUSES}")
        changes["old_status"] = case.status
        changes["new_status"] = update_data.status
        case.status = update_data.status

        # If resolved or dismissed, mark closed_at and alert status
        if case.status in ["Resolved", "Dismissed"]:
            case.closed_at = datetime.now(timezone.utc)
            if case.alert:
                case.alert.alert_status = case.status
        elif case.closed_at is not None:
            case.closed_at = None

    if update_data.priority and update_data.priority != case.priority:
        changes["priority"] = update_data.priority
        case.priority = update_data.priority

    if update_data.assigned_to and update_data.assigned_to != case.assigned_to:
        changes["assigned_to"] = update_data.assigned_to
        case.assigned_to = update_data.assigned_to

    if update_data.findings is not None:
        case.findings = update_data.findings
        changes["findings_updated"] = True

    if update_data.resolution is not None:
        case.resolution = update_data.resolution
        changes["resolution_updated"] = True

    case.updated_at = datetime.now(timezone.utc)

    # Record audit log
    if changes:
        import json
        audit = AuditLog(
            actor_id=current_user.id,
            action="INVESTIGATION_UPDATE",
            entity_type="Investigation",
            entity_id=case.id,
            metadata_json=json.dumps(changes)
        )
        db.add(audit)

    db.commit()
    return format_investigation_out(case)

@router.post("/{investigation_id}/notes", response_model=InvestigationNoteOut)
def add_investigation_note(
    investigation_id: str,
    note_data: InvestigationNoteCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_write_access)
):
    """Add a documented finding or progress note to the investigation case."""
    case = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Investigation case not found")

    if not note_data.note.strip():
        raise HTTPException(status_code=400, detail="Note text cannot be empty.")

    note = InvestigationNote(
        investigation_id=case.id,
        author_id=current_user.id,
        note=note_data.note.strip()
    )
    db.add(note)
    case.updated_at = datetime.now(timezone.utc)

    # Audit log
    audit = AuditLog(
        actor_id=current_user.id,
        action="INVESTIGATION_NOTE_ADD",
        entity_type="Investigation",
        entity_id=case.id,
        metadata_json=f'{{"note_length": {len(note.note)}}}'
    )
    db.add(audit)
    db.commit()

    return InvestigationNoteOut(
        id=note.id,
        investigation_id=note.investigation_id,
        author_id=note.author_id,
        author_name=current_user.full_name,
        note=note.note,
        created_at=note.created_at
    )
