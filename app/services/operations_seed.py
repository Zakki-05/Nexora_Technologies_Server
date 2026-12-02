from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import logging
from sqlalchemy.orm import Session

from app.models.department import Department
from app.models.employee import Employee
from app.models.operations import (
    CompanyAsset,
    Project,
    ProjectTask,
    TimesheetEntry,
)
from app.models.user import User

logger = logging.getLogger("ems.seed.operations")


def seed_operations_sample_data(db: Session, organization_id: int = 1) -> dict[str, int]:
    """
    Idempotently seed realistic sample data for Projects & Tasks, Assets,
    and Timesheets when those tables are empty for the target organization.
    """
    counts = {"projects": 0, "tasks": 0, "assets": 0, "timesheets": 0}

    employees = (
        db.query(Employee)
        .filter(Employee.organization_id == organization_id)
        .order_by(Employee.id.asc())
        .all()
    )
    departments = (
        db.query(Department)
        .filter(Department.organization_id == organization_id)
        .order_by(Department.id.asc())
        .all()
    )
    reviewer_user = (
        db.query(User)
        .filter(
            User.organization_id == organization_id,
            User.role.in_(["SUPER_ADMIN", "ADMIN"]),
        )
        .order_by(User.id.asc())
        .first()
    )

    def pick_employee(idx: int) -> int | None:
        if not employees:
            return None
        return employees[idx % len(employees)].id

    def pick_department(idx: int) -> int | None:
        if not departments:
            return None
        return departments[idx % len(departments)].id

    today = date.today()
    now_utc = datetime.now(timezone.utc)

    # 1. Projects & Tasks
    existing_projects = (
        db.query(Project)
        .filter(Project.organization_id == organization_id)
        .order_by(Project.id.asc())
        .all()
    )
    if not existing_projects:
        project_specs = [
            {
                "name": "Nexora Workforce 3.0 Platform",
                "code": "NEX-CORE-30",
                "description": "Core HRIS, multi-session attendance, Indian payroll engine, and enterprise AI assistant rollout.",
                "department_id": pick_department(0),
                "manager_employee_id": pick_employee(0),
                "status": "ACTIVE",
                "priority": "HIGH",
                "start_date": today - timedelta(days=45),
                "due_date": today + timedelta(days=30),
            },
            {
                "name": "Zero-Trust Identity & SSO Migration",
                "code": "NEX-SEC-26",
                "description": "Migrate internal services to OIDC/SAML2 SSO with hardware MFA enforcement and audit logging.",
                "department_id": pick_department(0),
                "manager_employee_id": pick_employee(1),
                "status": "ACTIVE",
                "priority": "CRITICAL",
                "start_date": today - timedelta(days=20),
                "due_date": today + timedelta(days=25),
            },
            {
                "name": "Multi-Region Cloud Cost Optimization",
                "code": "NEX-CLOUD-Q4",
                "description": "Rightsize Kubernetes clusters, PostgreSQL read replicas, and CDN edge caching policies.",
                "department_id": pick_department(4),
                "manager_employee_id": pick_employee(2),
                "status": "PLANNING",
                "priority": "MEDIUM",
                "start_date": today + timedelta(days=5),
                "due_date": today + timedelta(days=60),
            },
            {
                "name": "Employee Self-Service Mobile App v2",
                "code": "NEX-APP-V2",
                "description": "Offline-capable attendance punch-in, instant payslip downloads, and push notifications.",
                "department_id": pick_department(0),
                "manager_employee_id": pick_employee(0),
                "status": "COMPLETED",
                "priority": "LOW",
                "start_date": today - timedelta(days=90),
                "due_date": today - timedelta(days=10),
            },
        ]

        created_projects: list[Project] = []
        for spec in project_specs:
            proj = Project(organization_id=organization_id, **spec)
            db.add(proj)
            created_projects.append(proj)
        db.flush()
        counts["projects"] = len(created_projects)

        task_specs = [
            (0, 0, "Finalize multi-session attendance timeline API", "Add live status polling and break duration aggregation.", "DONE", "HIGH", -3, "12.00"),
            (0, 1, "Build Nexora 3.0 operations dashboard views", "Create Admin & Employee views for Projects, Assets, and Timesheets.", "IN_PROGRESS", "HIGH", 5, "16.00"),
            (0, 2, "Configure automated payroll PDF slip regression tests", "Verify PF/ESI/TDS breakdowns for edge-case salary bands.", "IN_REVIEW", "MEDIUM", 3, "8.00"),
            (1, 1, "Implement OIDC refresh token rotation & revocation", "Enforce strict rotation window and audit trail on token reuse.", "IN_PROGRESS", "CRITICAL", 7, "14.00"),
            (1, 0, "Provision hardware MFA keys for engineering team", "Distribute YubiKeys and enforce FIDO2 policy in staging.", "TODO", "HIGH", 12, "6.00"),
            (2, 2, "Benchmark PostgreSQL connection pool sizing on Render", "Compare QueuePool vs NullPool latency under concurrent load.", "TODO", "MEDIUM", 18, "10.00"),
            (2, 3, "Audit Vercel edge cache headers for static assets", "Set immutable cache-control on versioned Next.js chunks.", "TODO", "LOW", 24, "4.00"),
            (3, 0, "Publish v2.1 release notes and mobile store changelog", "Coordinate QA sign-off and internal launch announcement.", "DONE", "LOW", -12, "3.50"),
        ]

        for proj_idx, emp_idx, title, desc, status_val, prio, due_offset, est_hrs in task_specs:
            task = ProjectTask(
                organization_id=organization_id,
                project_id=created_projects[proj_idx].id,
                assignee_employee_id=pick_employee(emp_idx),
                title=title,
                description=desc,
                status=status_val,
                priority=prio,
                due_date=today + timedelta(days=due_offset),
                estimated_hours=Decimal(est_hrs),
            )
            db.add(task)
            counts["tasks"] += 1

        existing_projects = created_projects

    # 2. Company Assets
    existing_assets_count = (
        db.query(CompanyAsset)
        .filter(CompanyAsset.organization_id == organization_id)
        .count()
    )
    if existing_assets_count == 0:
        emp0 = pick_employee(0)
        emp1 = pick_employee(1)
        emp2 = pick_employee(2)
        asset_specs = [
            {
                "asset_tag": "NEX-AST-1001",
                "name": 'MacBook Pro 16" M3 Max (36GB / 1TB)',
                "category": "LAPTOP",
                "serial_number": "C02ZN8X9MD6R",
                "status": "ASSIGNED" if emp0 else "AVAILABLE",
                "assigned_to_employee_id": emp0,
                "assigned_date": today - timedelta(days=120) if emp0 else None,
                "purchase_date": today - timedelta(days=150),
                "purchase_cost": Decimal("289900.00"),
                "notes": "Primary engineering workstation with AppleCare+.",
            },
            {
                "asset_tag": "NEX-AST-1002",
                "name": 'Dell UltraSharp 27" 4K USB-C Hub Monitor',
                "category": "MONITOR",
                "serial_number": "CN-08Y92G-74261",
                "status": "ASSIGNED" if emp1 else "AVAILABLE",
                "assigned_to_employee_id": emp1,
                "assigned_date": today - timedelta(days=60) if emp1 else None,
                "purchase_date": today - timedelta(days=95),
                "purchase_cost": Decimal("54500.00"),
                "notes": "Includes 90W USB-C power delivery dock.",
            },
            {
                "asset_tag": "NEX-AST-1003",
                "name": "Lenovo ThinkPad X1 Carbon Gen 12",
                "category": "LAPTOP",
                "serial_number": "PF-4K92LM10",
                "status": "ASSIGNED" if emp2 else "AVAILABLE",
                "assigned_to_employee_id": emp2,
                "assigned_date": today - timedelta(days=30) if emp2 else None,
                "purchase_date": today - timedelta(days=45),
                "purchase_cost": Decimal("168000.00"),
                "notes": "Configured with Ubuntu 24.04 & BitLocker recovery escrowed.",
            },
            {
                "asset_tag": "NEX-AST-1004",
                "name": "iPhone 15 Pro (QA Mobile Test Unit)",
                "category": "MOBILE",
                "serial_number": "F2LX9912Q89P",
                "status": "AVAILABLE",
                "assigned_to_employee_id": None,
                "assigned_date": None,
                "purchase_date": today - timedelta(days=75),
                "purchase_cost": Decimal("134900.00"),
                "notes": "Stored in Bengaluru QA device locker.",
            },
            {
                "asset_tag": "NEX-AST-1005",
                "name": "YubiKey 5C NFC Hardware Security Key",
                "category": "ACCESSORY",
                "serial_number": "YK5C-28940112",
                "status": "AVAILABLE",
                "assigned_to_employee_id": None,
                "assigned_date": None,
                "purchase_date": today - timedelta(days=15),
                "purchase_cost": Decimal("5400.00"),
                "notes": "Spare FIDO2 token for Zero-Trust SSO rollout.",
            },
            {
                "asset_tag": "NEX-AST-1006",
                "name": "JetBrains All Products Pack (Annual Seat)",
                "category": "SOFTWARE_LICENSE",
                "serial_number": "JB-ENT-2026-084",
                "status": "MAINTENANCE",
                "assigned_to_employee_id": None,
                "assigned_date": None,
                "purchase_date": today - timedelta(days=350),
                "purchase_cost": Decimal("24900.00"),
                "notes": "License renewal pending procurement approval.",
            },
        ]
        for spec in asset_specs:
            db.add(CompanyAsset(organization_id=organization_id, **spec))
            counts["assets"] += 1

    # 3. Timesheet Entries
    existing_timesheets_count = (
        db.query(TimesheetEntry)
        .filter(TimesheetEntry.organization_id == organization_id)
        .count()
    )
    if existing_timesheets_count == 0 and employees:
        def pick_project(idx: int) -> int | None:
            if not existing_projects:
                return None
            return existing_projects[idx % len(existing_projects)].id

        reviewer_id = reviewer_user.id if reviewer_user else None
        timesheet_specs = [
            (0, 0, -5, "7.50", "Implemented multi-session attendance timeline & break tracking API", True, "APPROVED", "Verified against attendance unit tests."),
            (0, 1, -4, "6.00", "Configured OIDC token rotation and RBAC middleware tests", True, "APPROVED", "Approved for sprint 14 billing."),
            (1, 0, -3, "8.00", "Built Nexora 3.0 operations UI for Projects and Assets", True, "SUBMITTED", None),
            (1, 1, -2, "4.50", "Drafted Zero-Trust SSO architecture runbook and IAM matrix", False, "SUBMITTED", None),
            (2, 2, -2, "5.50", "Benchmarked PostgreSQL connection pool sizing for production", True, "APPROVED", "Great latency findings."),
            (2, 0, -1, "6.50", "Integrated Indian payroll TDS & PF validation edge cases", True, "SUBMITTED", None),
            (0, 3, -6, "3.00", "Sprint retrospective and mobile v2 release checklist", False, "REJECTED", "Please log internal meetings under non-billable Cloud/Ops code."),
            (1, 0, 0, "4.00", "End-to-end verification of timesheet approval workflow", True, "SUBMITTED", None),
        ]

        for emp_idx, proj_idx, day_offset, hrs, summary, billable, status_val, remarks in timesheet_specs:
            emp_id = pick_employee(emp_idx)
            if emp_id is None:
                continue
            entry = TimesheetEntry(
                organization_id=organization_id,
                employee_id=emp_id,
                project_id=pick_project(proj_idx),
                work_date=today + timedelta(days=day_offset),
                hours=Decimal(hrs),
                task_summary=summary,
                billable=billable,
                status=status_val,
                reviewer_remarks=remarks,
                reviewed_by=reviewer_id if status_val in {"APPROVED", "REJECTED"} else None,
                reviewed_at=now_utc if status_val in {"APPROVED", "REJECTED"} else None,
            )
            db.add(entry)
            counts["timesheets"] += 1

    db.commit()
    return counts
