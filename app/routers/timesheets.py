from datetime import datetime, timezone
from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.permissions import ADMIN_ROLES, require_admin
from app.models.operations import Project, TimesheetEntry
from app.models.user import User
from app.schemas.operations import TimesheetCreate, TimesheetResponse, TimesheetReviewRequest

router = APIRouter()


def _serialize_entry(entry: TimesheetEntry) -> TimesheetResponse:
    return TimesheetResponse(
        id=entry.id,
        employee_id=entry.employee_id,
        employee_name=entry.employee.full_name if entry.employee else None,
        employee_code=entry.employee.employee_code if entry.employee else None,
        project_id=entry.project_id,
        project_name=entry.project.name if entry.project else None,
        work_date=entry.work_date,
        hours=entry.hours,
        task_summary=entry.task_summary,
        billable=entry.billable,
        status=entry.status,
        reviewer_remarks=entry.reviewer_remarks,
        reviewed_at=entry.reviewed_at,
        created_at=entry.created_at,
    )


@router.get("", response_model=list[TimesheetResponse])
def list_timesheets(
    current_user: Annotated[User, Depends(require_admin)],
    db: Session = Depends(get_db),
    status_filter: Optional[str] = Query(default=None),
):
    query = (
        db.query(TimesheetEntry)
        .options(joinedload(TimesheetEntry.employee), joinedload(TimesheetEntry.project))
        .filter(TimesheetEntry.organization_id == current_user.organization_id)
    )
    if status_filter:
        query = query.filter(TimesheetEntry.status == status_filter.upper())
    rows = query.order_by(TimesheetEntry.work_date.desc(), TimesheetEntry.id.desc()).all()
    return [_serialize_entry(r) for r in rows]


@router.get("/me", response_model=list[TimesheetResponse])
def list_my_timesheets(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    if not current_user.employee:
        return []
    rows = (
        db.query(TimesheetEntry)
        .options(joinedload(TimesheetEntry.employee), joinedload(TimesheetEntry.project))
        .filter(
            TimesheetEntry.organization_id == current_user.organization_id,
            TimesheetEntry.employee_id == current_user.employee.id,
        )
        .order_by(TimesheetEntry.work_date.desc(), TimesheetEntry.id.desc())
        .all()
    )
    return [_serialize_entry(r) for r in rows]


@router.post("", response_model=TimesheetResponse, status_code=status.HTTP_201_CREATED)
def log_timesheet(
    payload: TimesheetCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    from app.services.employee_service import ensure_employee_profile

    emp = ensure_employee_profile(current_user, db)
    if payload.project_id is not None:
        proj = (
            db.query(Project)
            .filter(Project.id == payload.project_id, Project.organization_id == current_user.organization_id)
            .first()
        )
        if not proj:
            raise HTTPException(status_code=404, detail="Selected project not found.")

    entry = TimesheetEntry(
        organization_id=current_user.organization_id,
        employee_id=emp.id,
        project_id=payload.project_id,
        work_date=payload.work_date,
        hours=payload.hours,
        task_summary=payload.task_summary.strip(),
        billable=payload.billable,
        status="SUBMITTED" if payload.submit_immediately else "DRAFT",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _serialize_entry(entry)


@router.patch("/{entry_id}/review", response_model=TimesheetResponse)
def review_timesheet(
    entry_id: int,
    payload: TimesheetReviewRequest,
    current_user: Annotated[User, Depends(require_admin)],
    db: Session = Depends(get_db),
):
    entry = (
        db.query(TimesheetEntry)
        .options(joinedload(TimesheetEntry.employee), joinedload(TimesheetEntry.project))
        .filter(TimesheetEntry.id == entry_id, TimesheetEntry.organization_id == current_user.organization_id)
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Timesheet entry not found.")

    entry.status = payload.status
    entry.reviewer_remarks = payload.reviewer_remarks
    entry.reviewed_by = current_user.id
    entry.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(entry)
    return _serialize_entry(entry)


@router.delete("/{entry_id}")
def delete_timesheet(
    entry_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    entry = (
        db.query(TimesheetEntry)
        .filter(TimesheetEntry.id == entry_id, TimesheetEntry.organization_id == current_user.organization_id)
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Timesheet entry not found.")

    is_admin_user = current_user.role.strip().upper() in ADMIN_ROLES
    is_owner = bool(current_user.employee and entry.employee_id == current_user.employee.id)
    if not is_admin_user and not (is_owner and entry.status in {"DRAFT", "REJECTED", "SUBMITTED"}):
        raise HTTPException(status_code=403, detail="Not authorized to delete this timesheet entry.")

    db.delete(entry)
    db.commit()
    return {"deleted": True, "entry_id": entry_id}
