from fastapi.testclient import TestClient


def test_health_and_seeded_organization_lists(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "database": "connected"}

    pods = client.get("/api/pods").json()
    employees = client.get("/api/employees").json()
    brands = client.get("/api/brands").json()
    processes = client.get("/api/processes").json()
    rules = client.get("/api/rules").json()
    assignments = client.get("/api/assignments").json()

    assert len(pods) == 4
    assert len(employees) >= 34
    assert len(brands) == 18
    assert len(processes) == 5
    assert len(rules) >= 40
    assert len(assignments) >= 40


def test_organization_and_leave_crud_and_errors(client: TestClient) -> None:
    # Create, update, and delete a Pod.
    create_pod = client.post(
        "/api/pods",
        json={"name": "Echo", "description": "Weekend overflow pod"},
    )
    assert create_pod.status_code == 201
    pod_id = create_pod.json()["id"]

    dup_pod = client.post("/api/pods", json={"name": "Echo"})
    assert dup_pod.status_code == 409

    patch_pod = client.patch(f"/api/pods/{pod_id}", json={"description": "Updated pod"})
    assert patch_pod.status_code == 200
    assert patch_pod.json()["description"] == "Updated pod"

    # Create employee inside Echo pod, then delete employee before pod.
    create_emp = client.post(
        "/api/employees",
        json={
            "name": "Test Floater",
            "email": "test.floater@opsroster.io",
            "role": "Cross-Trained Floater",
            "pod_id": pod_id,
            "weekly_off_days": [6],
            "preferred_off_days": [],
            "max_working_days_per_week": 6,
            "shift_type": "DAY",
        },
    )
    assert create_emp.status_code == 201
    emp_id = create_emp.json()["id"]

    # Deleting pod with active employee must fail with 422.
    blocked_del = client.delete(f"/api/pods/{pod_id}")
    assert blocked_del.status_code == 422

    # Leave CRUD.
    create_leave = client.post(
        "/api/leaves",
        json={
            "employee_id": emp_id,
            "start_date": "2026-12-23",
            "end_date": "2026-12-23",
            "leave_type": "PLANNED_LEAVE",
            "status": "APPROVED",
            "reason": "API test leave",
        },
    )
    assert create_leave.status_code == 201
    leave_id = create_leave.json()["id"]
    assert client.delete(f"/api/leaves/{leave_id}").status_code == 204

    assert client.delete(f"/api/employees/{emp_id}").status_code == 204
    assert client.delete(f"/api/pods/{pod_id}").status_code == 204
    assert client.get("/api/pods") and client.patch("/api/pods/99999", json={"name": "X"}).status_code == 404


def test_roster_endpoints_views_simulation_and_export(client: TestClient) -> None:
    gen = client.post("/api/roster/generate", json={"month": "2026-12", "force_regenerate": True})
    assert gen.status_code == 200
    gen_data = gen.json()
    assert gen_data["summary"]["month"] == "2026-12"
    assert len(gen_data["conflicts"]) > 0

    roster = client.get("/api/roster?month=2026-12")
    assert roster.status_code == 200
    roster_data = roster.json()
    assert len(roster_data["entries"]) > 0
    assert len(roster_data["coverage"]) > 0

    for view_type in ("company", "pod", "brand", "process", "employee"):
        resp = client.get(f"/api/roster/views/{view_type}?month=2026-12")
        assert resp.status_code == 200
        assert resp.json()["view_type"] == view_type

    invalid_view = client.get("/api/roster/views/unknown?month=2026-12")
    assert invalid_view.status_code == 422

    # Backup lookup and simulation endpoint.
    brands = client.get("/api/brands").json()
    velo = next(b for b in brands if b["code"] == "VELO")
    procs = client.get("/api/processes").json()
    cs = next(p for p in procs if p["code"] == "CS")
    backups = client.get(
        f"/api/roster/backups?work_date=2026-12-14&brand_id={velo['id']}&process_id={cs['id']}"
    )
    assert backups.status_code == 200
    assert len(backups.json()) > 0

    employees = client.get("/api/employees").json()
    sneha = next(e for e in employees if e["email"] == "sneha.iyer@opsroster.io")
    sim = client.post(
        "/api/roster/simulate-change",
        json={
            "month": "2026-12",
            "employee_id": sneha["id"],
            "start_date": "2026-12-08",
            "end_date": "2026-12-08",
            "leave_type": "UNAVAILABLE",
        },
    )
    assert sim.status_code == 200
    assert sim.json()["new_gap_count"] >= 1

    # CSV export.
    csv_resp = client.get("/api/roster/export?month=2026-12")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    lines = csv_resp.text.strip().splitlines()
    assert lines[0].startswith("work_date,pod_name,employee_id")
    assert len(lines) > 100


def test_leave_approval_reconciles_roster_and_entry_delete_endpoint(client: TestClient) -> None:
    client.post("/api/roster/generate", json={"month": "2026-12", "force_regenerate": True})
    leaves = client.get("/api/leaves?status=PENDING").json()
    assert len(leaves) == 1
    varun_leave = leaves[0]

    # Approving Varun's Dec 28-29 pending leave must immediately flag CRES gaps without wiping Dec.
    approve = client.patch(f"/api/leaves/{varun_leave['id']}", json={"status": "APPROVED"})
    assert approve.status_code == 200

    roster_after = client.get("/api/roster?month=2026-12").json()
    dec28_conflicts = [
        c for c in roster_after["conflicts"]
        if c["work_date"] == "2026-12-28" and not c["is_resolved"]
    ]
    assert len(dec28_conflicts) >= 2

    # Add a manual backup entry via POST and remove it via DELETE.
    brands = client.get("/api/brands").json()
    cres = next(b for b in brands if b["code"] == "CRES")
    procs = client.get("/api/processes").json()
    cs = next(p for p in procs if p["code"] == "CS")
    emps = client.get("/api/employees").json()
    simran = next(e for e in emps if e["email"] == "simran.kaur@opsroster.io")

    created = client.post(
        "/api/roster/entries",
        json={
            "roster_month": "2026-12",
            "work_date": "2026-12-28",
            "employee_id": simran["id"],
            "brand_id": cres["id"],
            "process_id": cs["id"],
            "status": "WORKING",
            "is_manual_override": True,
        },
    )
    assert created.status_code == 201
    assert created.json()["resolved_conflicts"] >= 1
    entry_id = created.json()["entry"]["id"]

    deleted = client.delete(f"/api/roster/entries/{entry_id}")
    assert deleted.status_code == 200
    assert len(deleted.json()["newly_introduced_conflicts"]) >= 1
