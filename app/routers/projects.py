from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.permissions import ADMIN_ROLES, require_admin
from app.models.operations import Project, ProjectTask
from app.models.user import User
from app.schemas.operations import (
    ProjectCreate,
    ProjectResponse,
    ProjectTaskCreate,
    ProjectTaskResponse,
    ProjectTaskUpdate,
    ProjectUpdate,
)

router = APIRouter()


def _serialize_project(p: Project) -> ProjectResponse:
    tasks = p.tasks or []
    return ProjectResponse(
        id=p.id,
        name=p.name,
        code=p.code,
        description=p.description,
        department_id=p.department_id,
        manager_employee_id=p.manager_employee_id,
        status=p.status,
        priority=p.priority,
        start_date=p.start_date,
        due_date=p.due_date,
        task_count=len(tasks),
        completed_task_count=sum(1 for t in tasks if t.status == "DONE"),
        created_at=p.created_at,
    )


def _serialize_task(t: ProjectTask) -> ProjectTaskResponse:
    return ProjectTaskResponse(
        id=t.id,
        project_id=t.project_id,
        project_name=t.project.name if t.project else None,
        assignee_employee_id=t.assignee_employee_id,
        assignee_name=t.assignee.full_name if t.assignee else None,
        title=t.title,
        description=t.description,
        status=t.status,
        priority=t.priority,
        due_date=t.due_date,
        estimated_hours=t.estimated_hours,
        created_at=t.created_at,
    )


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
    status_filter: Optional[str] = Query(default=None),
):
    query = (
        db.query(Project)
        .options(joinedload(Project.tasks))
        .filter(Project.organization_id == current_user.organization_id)
    )
    if status_filter:
        query = query.filter(Project.status == status_filter.upper())
    rows = query.order_by(Project.created_at.desc()).all()
    return [_serialize_project(p) for p in rows]


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    current_user: Annotated[User, Depends(require_admin)],
    db: Session = Depends(get_db),
):
    proj = Project(
        organization_id=current_user.organization_id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        description=payload.description,
        department_id=payload.department_id,
        manager_employee_id=payload.manager_employee_id,
        status=payload.status,
        priority=payload.priority,
        start_date=payload.start_date,
        due_date=payload.due_date,
    )
    db.add(proj)
    db.commit()
    db.refresh(proj)
    return _serialize_project(proj)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    current_user: Annotated[User, Depends(require_admin)],
    db: Session = Depends(get_db),
):
    proj = (
        db.query(Project)
        .filter(Project.id == project_id, Project.organization_id == current_user.organization_id)
        .first()
    )
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(proj, field, val)
    db.commit()
    db.refresh(proj)
    return _serialize_project(proj)


@router.delete("/{project_id}")
def delete_project(
    project_id: int,
    current_user: Annotated[User, Depends(require_admin)],
    db: Session = Depends(get_db),
):
    proj = (
        db.query(Project)
        .filter(Project.id == project_id, Project.organization_id == current_user.organization_id)
        .first()
    )
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    db.delete(proj)
    db.commit()
    return {"deleted": True, "project_id": project_id}


@router.get("/tasks/me", response_model=list[ProjectTaskResponse])
def list_my_tasks(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    if not current_user.employee:
        return []
    rows = (
        db.query(ProjectTask)
        .options(joinedload(ProjectTask.project), joinedload(ProjectTask.assignee))
        .filter(
            ProjectTask.organization_id == current_user.organization_id,
            ProjectTask.assignee_employee_id == current_user.employee.id,
        )
        .order_by(ProjectTask.created_at.desc())
        .all()
    )
    return [_serialize_task(t) for t in rows]


@router.get("/{project_id}/tasks", response_model=list[ProjectTaskResponse])
def list_project_tasks(
    project_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    proj = (
        db.query(Project)
        .filter(Project.id == project_id, Project.organization_id == current_user.organization_id)
        .first()
    )
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    rows = (
        db.query(ProjectTask)
        .options(joinedload(ProjectTask.project), joinedload(ProjectTask.assignee))
        .filter(ProjectTask.project_id == project_id)
        .order_by(ProjectTask.created_at.desc())
        .all()
    )
    return [_serialize_task(t) for t in rows]


@router.post("/{project_id}/tasks", response_model=ProjectTaskResponse, status_code=status.HTTP_201_CREATED)
def create_project_task(
    project_id: int,
    payload: ProjectTaskCreate,
    current_user: Annotated[User, Depends(require_admin)],
    db: Session = Depends(get_db),
):
    proj = (
        db.query(Project)
        .filter(Project.id == project_id, Project.organization_id == current_user.organization_id)
        .first()
    )
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    task = ProjectTask(
        organization_id=current_user.organization_id,
        project_id=project_id,
        assignee_employee_id=payload.assignee_employee_id,
        title=payload.title.strip(),
        description=payload.description,
        status=payload.status,
        priority=payload.priority,
        due_date=payload.due_date,
        estimated_hours=payload.estimated_hours,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return _serialize_task(task)


@router.patch("/tasks/{task_id}", response_model=ProjectTaskResponse)
def update_project_task(
    task_id: int,
    payload: ProjectTaskUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    task = (
        db.query(ProjectTask)
        .options(joinedload(ProjectTask.project), joinedload(ProjectTask.assignee))
        .filter(ProjectTask.id == task_id, ProjectTask.organization_id == current_user.organization_id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")

    is_admin_user = current_user.role.strip().upper() in ADMIN_ROLES
    is_assignee = bool(current_user.employee and task.assignee_employee_id == current_user.employee.id)
    if not is_admin_user and not is_assignee:
        raise HTTPException(status_code=403, detail="Not authorized to update this task.")

    updates = payload.model_dump(exclude_unset=True)
    if not is_admin_user:
        # Assigned employees can update status only
        updates = {k: v for k, v in updates.items() if k == "status"}

    for field, val in updates.items():
        setattr(task, field, val)
    db.commit()
    db.refresh(task)
    return _serialize_task(task)
