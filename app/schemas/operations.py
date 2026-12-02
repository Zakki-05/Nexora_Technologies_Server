from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


# ==================== PROJECT & TASK SCHEMAS ====================

class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    code: str = Field(..., min_length=2, max_length=40)
    description: Optional[str] = Field(default=None, max_length=1000)
    department_id: Optional[int] = None
    manager_employee_id: Optional[int] = None
    status: Literal["PLANNING", "ACTIVE", "ON_HOLD", "COMPLETED"] = "ACTIVE"
    priority: Literal["LOW", "MEDIUM", "HIGH"] = "MEDIUM"
    start_date: Optional[date] = None
    due_date: Optional[date] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=1000)
    status: Optional[Literal["PLANNING", "ACTIVE", "ON_HOLD", "COMPLETED"]] = None
    priority: Optional[Literal["LOW", "MEDIUM", "HIGH"]] = None
    due_date: Optional[date] = None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    description: Optional[str] = None
    department_id: Optional[int] = None
    manager_employee_id: Optional[int] = None
    status: str
    priority: str
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    task_count: int = 0
    completed_task_count: int = 0
    created_at: datetime


class ProjectTaskCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    assignee_employee_id: Optional[int] = None
    status: Literal["TODO", "IN_PROGRESS", "IN_REVIEW", "DONE"] = "TODO"
    priority: Literal["LOW", "MEDIUM", "HIGH"] = "MEDIUM"
    due_date: Optional[date] = None
    estimated_hours: Optional[Decimal] = Field(default=None, gt=0, le=1000)


class ProjectTaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    assignee_employee_id: Optional[int] = None
    status: Optional[Literal["TODO", "IN_PROGRESS", "IN_REVIEW", "DONE"]] = None
    priority: Optional[Literal["LOW", "MEDIUM", "HIGH"]] = None
    due_date: Optional[date] = None


class ProjectTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    project_name: Optional[str] = None
    assignee_employee_id: Optional[int] = None
    assignee_name: Optional[str] = None
    title: str
    description: Optional[str] = None
    status: str
    priority: str
    due_date: Optional[date] = None
    estimated_hours: Optional[Decimal] = None
    created_at: datetime


# ==================== ASSET SCHEMAS ====================

class AssetCreate(BaseModel):
    asset_tag: str = Field(..., min_length=2, max_length=60)
    name: str = Field(..., min_length=2, max_length=160)
    category: Literal["LAPTOP", "MONITOR", "MOBILE", "ACCESS_CARD", "OTHER"] = "LAPTOP"
    serial_number: Optional[str] = Field(default=None, max_length=100)
    assigned_to_employee_id: Optional[int] = None
    purchase_date: Optional[date] = None
    purchase_cost: Optional[Decimal] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=500)


class AssetAssignRequest(BaseModel):
    employee_id: Optional[int] = None
    status: Optional[Literal["AVAILABLE", "ASSIGNED", "MAINTENANCE", "RETIRED"]] = None
    notes: Optional[str] = Field(default=None, max_length=500)


class AssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_tag: str
    name: str
    category: str
    serial_number: Optional[str] = None
    status: str
    assigned_to_employee_id: Optional[int] = None
    assigned_employee_name: Optional[str] = None
    assigned_employee_code: Optional[str] = None
    assigned_date: Optional[date] = None
    purchase_date: Optional[date] = None
    purchase_cost: Optional[Decimal] = None
    notes: Optional[str] = None
    created_at: datetime


# ==================== ONBOARDING & OFFBOARDING SCHEMAS ====================

class LifecycleChecklistCreate(BaseModel):
    employee_id: int
    workflow_type: Literal["ONBOARDING", "OFFBOARDING"] = "ONBOARDING"
    task_title: str = Field(..., min_length=2, max_length=200)
    category: Literal["IT_SETUP", "HR_DOCS", "PAYROLL", "ASSET_RETURN", "EXIT_INTERVIEW"] = "HR_DOCS"
    due_date: Optional[date] = None
    assigned_owner: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=500)


class LifecycleTemplateRequest(BaseModel):
    employee_id: int
    workflow_type: Literal["ONBOARDING", "OFFBOARDING"]


class LifecycleChecklistUpdate(BaseModel):
    status: Literal["PENDING", "IN_PROGRESS", "COMPLETED"]
    notes: Optional[str] = Field(default=None, max_length=500)


class LifecycleChecklistResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    employee_name: Optional[str] = None
    employee_code: Optional[str] = None
    workflow_type: str
    task_title: str
    category: str
    status: str
    due_date: Optional[date] = None
    assigned_owner: Optional[str] = None
    notes: Optional[str] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


# ==================== TIMESHEET SCHEMAS ====================

class TimesheetCreate(BaseModel):
    project_id: Optional[int] = None
    work_date: date
    hours: Decimal = Field(..., gt=0, le=24)
    task_summary: str = Field(..., min_length=3, max_length=300)
    billable: bool = True
    submit_immediately: bool = True


class TimesheetReviewRequest(BaseModel):
    status: Literal["APPROVED", "REJECTED"]
    reviewer_remarks: Optional[str] = Field(default=None, max_length=500)


class TimesheetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    employee_name: Optional[str] = None
    employee_code: Optional[str] = None
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    work_date: date
    hours: Decimal
    task_summary: str
    billable: bool
    status: str
    reviewer_remarks: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime
