from datetime import date
from app.models.department import Department
from app.models.employee import Employee
from app.models.organization import Organization


def _seed_emp(db_session, employee_user):
    org = Organization(id=1, name="Nexora Technologies", slug="nexora", company_code="NEX-001")
    db_session.merge(org)
    dept = Department(organization_id=1, name="Engineering")
    db_session.add(dept)
    db_session.flush()
    emp = Employee(
        organization_id=1,
        employee_code="EMP-2001",
        full_name="Ops Test Employee",
        phone="9999988881",
        hire_date=date(2025, 2, 1),
        position="Engineer",
        salary=75000,
        department_id=dept.id,
        user_id=employee_user.id,
    )
    db_session.add(emp)
    db_session.commit()
    db_session.refresh(emp)
    return emp


def test_projects_and_tasks_lifecycle_and_rbac(
    client, db_session, employee_user, admin_headers, employee_headers
):
    emp = _seed_emp(db_session, employee_user)

    # Employee cannot create project
    denied = client.post(
        "/projects",
        json={"name": "Unauthorized", "code": "NOPE"},
        headers=employee_headers,
    )
    assert denied.status_code == 403

    # Admin creates project & task assigned to emp
    proj_res = client.post(
        "/projects",
        json={"name": "Nexora Platform", "code": "NEX-PLT", "priority": "HIGH"},
        headers=admin_headers,
    )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["data"]["id"]

    task_res = client.post(
        f"/projects/{proj_id}/tasks",
        json={"title": "Build Timesheet API", "assignee_employee_id": emp.id, "estimated_hours": 6},
        headers=admin_headers,
    )
    assert task_res.status_code == 201
    task_id = task_res.json()["data"]["id"]

    # Assigned employee sees task and updates status
    my_tasks = client.get("/projects/tasks/me", headers=employee_headers)
    assert my_tasks.status_code == 200
    assert len(my_tasks.json()["data"]) == 1

    upd = client.patch(
        f"/projects/tasks/{task_id}",
        json={"status": "DONE"},
        headers=employee_headers,
    )
    assert upd.status_code == 200
    assert upd.json()["data"]["status"] == "DONE"


def test_asset_management_lifecycle_and_rbac(
    client, db_session, employee_user, admin_headers, employee_headers
):
    emp = _seed_emp(db_session, employee_user)

    # Employee cannot register asset
    assert (
        client.post(
            "/assets",
            json={"asset_tag": "AST-01", "name": "MacBook", "category": "LAPTOP"},
            headers=employee_headers,
        ).status_code
        == 403
    )

    created = client.post(
        "/assets",
        json={"asset_tag": "AST-101", "name": "ThinkPad X1", "category": "LAPTOP", "purchase_cost": 120000},
        headers=admin_headers,
    )
    assert created.status_code == 201
    asset_id = created.json()["data"]["id"]
    assert created.json()["data"]["status"] == "AVAILABLE"

    # Admin assigns to employee
    assigned = client.patch(
        f"/assets/{asset_id}/assign",
        json={"employee_id": emp.id},
        headers=admin_headers,
    )
    assert assigned.status_code == 200
    assert assigned.json()["data"]["status"] == "ASSIGNED"

    # Employee sees their assigned asset
    mine = client.get("/assets/me", headers=employee_headers)
    assert mine.status_code == 200
    assert mine.json()["data"][0]["asset_tag"] == "AST-101"


def test_onboarding_offboarding_and_timesheets(
    client, db_session, employee_user, admin_headers, employee_headers
):
    emp = _seed_emp(db_session, employee_user)

    # Admin seeds standard onboarding checklist
    seeded = client.post(
        "/onboarding/seed-template",
        json={"employee_id": emp.id, "workflow_type": "ONBOARDING"},
        headers=admin_headers,
    )
    assert seeded.status_code == 201
    assert len(seeded.json()["data"]) == 3
    first_id = seeded.json()["data"][0]["id"]

    # Employee completes own checklist item
    done = client.patch(
        f"/onboarding/{first_id}",
        json={"status": "COMPLETED"},
        headers=employee_headers,
    )
    assert done.status_code == 200
    assert done.json()["data"]["status"] == "COMPLETED"

    # Employee logs timesheet and Admin approves
    ts = client.post(
        "/timesheets",
        json={
            "work_date": "2026-12-02",
            "hours": 8,
            "task_summary": "Implemented onboarding & timesheet endpoints",
            "billable": True,
        },
        headers=employee_headers,
    )
    assert ts.status_code == 201
    ts_id = ts.json()["data"]["id"]
    assert ts.json()["data"]["status"] == "SUBMITTED"

    # Employee cannot approve own timesheet
    assert (
        client.patch(
            f"/timesheets/{ts_id}/review",
            json={"status": "APPROVED"},
            headers=employee_headers,
        ).status_code
        == 403
    )

    reviewed = client.patch(
        f"/timesheets/{ts_id}/review",
        json={"status": "APPROVED", "reviewer_remarks": "Verified"},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["data"]["status"] == "APPROVED"


def test_operations_sample_seed_is_idempotent(db_session, employee_user):
    from app.services.operations_seed import seed_operations_sample_data

    _seed_emp(db_session, employee_user)
    first = seed_operations_sample_data(db_session, organization_id=1)
    assert first == {"projects": 4, "tasks": 8, "assets": 6, "timesheets": 8}

    second = seed_operations_sample_data(db_session, organization_id=1)
    assert second == {"projects": 0, "tasks": 0, "assets": 0, "timesheets": 0}
