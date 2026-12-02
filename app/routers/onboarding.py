from datetime import datetime, timezone
from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.permissions import HR_ROLES, require_hr
from app.models.employee import Employee
from app.models.operations import LifecycleChecklist
from app.models.user import User
from app.schemas.operations import (
    LifecycleChecklistCreate,
    LifecycleChecklistResponse,
    LifecycleChecklistUpdate,
    LifecycleTemplateRequest,
)

router = APIRouter()

STANDARD_TEMPLATES = {
    "ONBOARDING": [
        ("Collect signed offer letter & KYC documents", "HR_DOCS", "HR Team"),
        ("Provision corporate email & laptop workstation", "IT_SETUP", "IT Support"),
        ("Configure bank account, PAN & EPF payroll profile", "PAYROLL", "Finance"),
    ],
    "OFFBOARDING": [
        ("Conduct exit interview & knowledge handover", "EXIT_INTERVIEW", "HR Manager"),
        ("Collect company laptop, ID badge & access cards", "ASSET_RETURN", "IT Support"),
        ("Finalize Full & Final (FnF) payroll settlement", "PAYROLL", "Finance"),
    ],
}


def _serialize_item(item: LifecycleChecklist) -> LifecycleChecklistResponse:
    return LifecycleChecklistResponse(
        id=item.id,
        employee_id=item.employee_id,
        employee_name=item.employee.full_name if item.employee else None,
        employee_code=item.employee.employee_code if item.employee else None,
        workflow_type=item.workflow_type,
        task_title=item.task_title,
        category=item.category,
        status=item.status,
        due_date=item.due_date,
        assigned_owner=item.assigned_owner,
        notes=item.notes,
        completed_at=item.completed_at,
        created_at=item.created_at,
    )


@router.get("", response_model=list[LifecycleChecklistResponse])
def list_lifecycle_checklists(
    current_user: Annotated[User, Depends(require_hr)],
    db: Session = Depends(get_db),
    workflow_type: Optional[str] = Query(default=None),
    employee_id: Optional[int] = Query(default=None),
):
    query = (
        db.query(LifecycleChecklist)
        .options(joinedload(LifecycleChecklist.employee))
        .filter(LifecycleChecklist.organization_id == current_user.organization_id)
    )
    if workflow_type:
        query = query.filter(LifecycleChecklist.workflow_type == workflow_type.upper())
    if employee_id is not None:
        query = query.filter(LifecycleChecklist.employee_id == employee_id)
    rows = query.order_by(LifecycleChecklist.created_at.desc()).all()
    return [_serialize_item(r) for r in rows]


@router.get("/me", response_model=list[LifecycleChecklistResponse])
def list_my_lifecycle_checklists(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    if not current_user.employee:
        return []
    rows = (
        db.query(LifecycleChecklist)
        .options(joinedload(LifecycleChecklist.employee))
        .filter(
            LifecycleChecklist.organization_id == current_user.organization_id,
            LifecycleChecklist.employee_id == current_user.employee.id,
        )
        .order_by(LifecycleChecklist.created_at.desc())
        .all()
    )
    return [_serialize_item(r) for r in rows]


@router.post("", response_model=LifecycleChecklistResponse, status_code=status.HTTP_201_CREATED)
def create_checklist_item(
    payload: LifecycleChecklistCreate,
    current_user: Annotated[User, Depends(require_hr)],
    db: Session = Depends(get_db),
):
    emp = (
        db.query(Employee)
        .filter(Employee.id == payload.employee_id, Employee.organization_id == current_user.organization_id)
        .first()
    )
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")

    item = LifecycleChecklist(
        organization_id=current_user.organization_id,
        employee_id=emp.id,
        workflow_type=payload.workflow_type,
        task_title=payload.task_title.strip(),
        category=payload.category,
        due_date=payload.due_date,
        assigned_owner=payload.assigned_owner,
        notes=payload.notes,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _serialize_item(item)


@router.post("/seed-template", response_model=list[LifecycleChecklistResponse], status_code=status.HTTP_201_CREATED)
def seed_lifecycle_template(
    payload: LifecycleTemplateRequest,
    current_user: Annotated[User, Depends(require_hr)],
    db: Session = Depends(get_db),
):
    emp = (
        db.query(Employee)
        .filter(Employee.id == payload.employee_id, Employee.organization_id == current_user.organization_id)
        .first()
    )
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")

    created: list[LifecycleChecklist] = []
    for title, category, owner in STANDARD_TEMPLATES[payload.workflow_type]:
        item = LifecycleChecklist(
            organization_id=current_user.organization_id,
            employee_id=emp.id,
            workflow_type=payload.workflow_type,
            task_title=title,
            category=category,
            assigned_owner=owner,
        )
        db.add(item)
        created.append(item)
    db.commit()
    for item in created:
        db.refresh(item)
    return [_serialize_item(item) for item in created]


@router.patch("/{item_id}", response_model=LifecycleChecklistResponse)
def update_checklist_item(
    item_id: int,
    payload: LifecycleChecklistUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    item = (
        db.query(LifecycleChecklist)
        .options(joinedload(LifecycleChecklist.employee))
        .filter(LifecycleChecklist.id == item_id, LifecycleChecklist.organization_id == current_user.organization_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Checklist item not found.")

    is_hr_user = current_user.role.strip().upper() in HR_ROLES
    is_owner = bool(current_user.employee and item.employee_id == current_user.employee.id)
    if not is_hr_user and not is_owner:
        raise HTTPException(status_code=403, detail="Not authorized to update this checklist item.")

    item.status = payload.status
    if payload.notes is not None:
        item.notes = payload.notes
    item.completed_at = datetime.now(timezone.utc) if payload.status == "COMPLETED" else None
    db.commit()
    db.refresh(item)
    return _serialize_item(item)


@router.delete("/{item_id}")
def delete_checklist_item(
    item_id: int,
    current_user: Annotated[User, Depends(require_hr)],
    db: Session = Depends(get_db),
):
    item = (
        db.query(LifecycleChecklist)
        .filter(LifecycleChecklist.id == item_id, LifecycleChecklist.organization_id == current_user.organization_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Checklist item not found.")
    db.delete(item)
    db.commit()
    return {"deleted": True, "item_id": item_id}
