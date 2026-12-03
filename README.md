# RosterOps Command — Multi-Pod Workforce Roster & Conflict Engine

A deterministic workforce scheduling, conflict detection, and operational roster management platform built for multi-pod e-commerce operations. It models pods, employees, client brands, service processes, operating calendars, leaves, and public holidays in SQLite/SQLAlchemy, and exposes a React + TypeScript operational command UI with five stakeholder views, manual override impact checks, and a non-destructive What-If change simulator.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│ Frontend: React 19 + TypeScript + Vite (frontend/src/)                  │
│  • 5 Views: Company Matrix | Pod-Wise | Brand-Wise | Process | Employee │
│  • Conflict & Validation Drawer (MANDATORY blockers vs PREFERENCE)      │
│  • EntryEditModal (manual cell edits + backup lookup + impact preview)  │
│  • ChangeSimulator (non-destructive leave/rule what-if + apply flow)    │
│  • AdminWorkspace (live CRUD for pods, staff, brands, rules, leaves)    │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ REST JSON + CSV (/api/*)
┌───────────────────────────────▼─────────────────────────────────────────┐
│ Backend: FastAPI + Pydantic v2 + SQLAlchemy 2.0 (backend/app/)          │
│  • Routes (routes/): organization, org_pods, org_rules, leaves,         │
│                      roster, roster_views, roster_view_details, export  │
│  • Deterministic Engine (engine/):                                      │
│      calendar_rules.py ─► scheduler.py ─► assigner.py ─► backup.py      │
│      validator.py / date_validator.py ─► reconcile.py ─► impact.py      │
│      simulator.py (in-memory what-if reusing run_schedule_in_memory)    │
│  • Persistence: SQLite (roster.db, PRAGMA foreign_keys=ON)              │
└─────────────────────────────────────────────────────────────────────────┘
```

### Study Vault & Additional Documentation
- [Approach Note](docs/APPROACH_NOTE.md) — Concise 1-page architecture and design summary.
- [01 — Data Model](docs/study_guide/01_DATA_MODEL.md) — Plain-English entity and relationship walkthrough.
- [02 — Scheduling Engine](docs/study_guide/02_SCHEDULING_ENGINE.md) — Step-by-step walkthrough of the deterministic greedy loop.
- [03 — Edge Cases](docs/study_guide/03_EDGE_CASES.md) — Five real conflicts triggered by the seed dataset and tests.
- [04 — Interview Defense](docs/study_guide/04_INTERVIEW_DEFENSE.md) — Core architectural rationale.

---

## Setup Instructions

### Prerequisites
- Python 3.11+
- Node.js 20+ and `npm`

### 1. Environment Configuration
Copy `.env.example` inside `backend/` if customizing backend environment variables (and `frontend/.env` only when deploying frontend on a separate origin):
```bash
cp .env.example backend/.env
```
Variables:
- `APP_NAME`: FastAPI application title (default `"Workforce Roster & Conflict Engine"`).
- `DATABASE_URL`: SQLAlchemy database URL (default `sqlite:///./roster.db`, resolved relative to `backend/` when omitted).
- `CORS_ORIGINS`: JSON array of allowed browser origins (defaults to localhost/127.0.0.1 ports `5173` and `3000`).
- `VITE_API_URL`: Optional API base URL for separate-origin builds; leave unset/empty for local development (`/api` proxy) or same-origin Docker/Render deployment.

### 2. Backend Setup (FastAPI + SQLite)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Start the API server (automatically initializes SQLite tables and runs idempotent `seed_database()` on startup):
```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Run the backend test suite:
```bash
cd backend
.venv/bin/pytest
```

### 3. Frontend Setup (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies all `/api/*` requests to `http://127.0.0.1:8000` (configured in `frontend/vite.config.ts`).

To build the production bundle:
```bash
cd frontend
npm run build
```

---

## Seeded Dataset Summary (`backend/app/seed_data.py`)
On first boot, `seed_database()` populates:
- **4 Operational Pods** (`Alpha`, `Bravo`, `Charlie`, `Delta`), each with a designated Pod Lead (`is_pod_lead=True`).
- **36 Active Employees** across the 4 pods with varied `weekly_off_days` (Sunday `[6]`, plus staggered Mon/Tue/Wed/Thu/Fri offs for 365-day coverage) and `preferred_off_days`.
- **5 Processes**: `CS` (Customer Support), `ACC` (Abandoned Cart Conversions), `RET` (Retention), `NDR` (Non-Delivery Report), `OV` (Order Verification).
- **18 Brands**:
  - **14 Single-Resource Brands (~78%)** where 1 dedicated specialist covers all processes (including 365-day accounts `LUMA` and `ORBI`, and multi-brand single owner `emp_11` Arjun Kapoor across `NAVA` + `PURA`).
  - **4 Multi-Employee Brands (~22%)**: `APEX`, `NORD`, `PULS` (split processes + cross-trained `CS` floater backups) and `URBN` (`CS` shared `min_staff=2` with 2 primary specialists + 1 floater, plus `NDR`/`RET`).
- **3 Public Holidays** (`2026-12-25` Christmas Day, `2027-01-01` New Year's Day, `2027-01-26` Republic Day).
- **6 Leave Requests** (`emp_02` VeloWear planned leave, `emp_11` multi-brand cascade leave, `emp_32` UrbanCart CS comp-off, `emp_24` sick leave, `emp_14` Jan 2027 leave, and `emp_29` `PENDING` leave).

---

## API Overview

| Method & Path | Description |
| :--- | :--- |
| `GET /api/health` | Health check and SQLite connectivity verification (`SELECT 1`). |
| `GET/POST/PATCH/DELETE /api/pods` | Manage operational pods and pod leads. |
| `GET/POST/PATCH/DELETE /api/employees` | Manage staff profiles, `weekly_off_days`, `preferred_off_days`, weekly caps, shifts, and active status. |
| `GET/POST/PATCH/DELETE /api/brands` | Manage client brands, pod mapping, and tiers. |
| `GET/POST/PATCH/DELETE /api/processes` | Manage operational service processes. |
| `GET/POST/PATCH/DELETE /api/rules` | Manage `BrandProcessRule` operating calendars (`365_DAYS`, `EXCEPT_PUBLIC_HOLIDAYS`, `NO_SUNDAYS_OR_HOLIDAYS`, `CUSTOM_DAYS`) and `min_staff`. |
| `GET/POST/PATCH/DELETE /api/assignments` | Manage employee-brand-process ownership and primary/secondary flags. |
| `GET/POST/PATCH/DELETE /api/leaves` | Manage `PLANNED_LEAVE`, `COMP_OFF`, `SICK_LEAVE`, `UNAVAILABLE` requests (`APPROVED` / `PENDING` / `REJECTED`). |
| `GET/POST/PATCH/DELETE /api/holidays` | Manage public holiday dates (`?month=YYYY-MM` optional filter). |
| `POST /api/roster/generate` | Deterministically generate `RosterEntry` and `RosterConflict` records for `month` (`YYYY-MM`), with optional `preserve_manual_overrides`. |
| `GET /api/roster` | Fetch entries, conflicts, daily `CoverageCell` matrix, and summary KPIs (filterable by `pod_id`, `brand_id`, `process_id`, `employee_id`). |
| `GET /api/roster/views/{view_type}` | Stakeholder-tailored payloads for `company`, `pod`, `brand`, `process`, or `employee`. |
| `PATCH /api/roster/entries/{entry_id}` | Edit an existing schedule cell (keeping multi-process day states consistent) and immediately reconcile conflicts for that date. |
| `POST /api/roster/entries` | Add a manual/backup roster entry and immediately reconcile conflicts for that date. |
| `DELETE /api/roster/entries/{entry_id}` | Remove a roster entry, restore an idle/off entry if needed, and immediately reconcile conflicts for that date. |
| `POST /api/roster/simulate-change` | Non-destructive What-If simulation for an unavailability window or `BrandProcessRule` change (including `CUSTOM_DAYS`). |
| `GET /api/roster/backups` | Ranked backup employee recommendations for `(work_date, brand_id, process_id)`. |
| `GET /api/roster/export` | Download the monthly roster as CSV (`roster_YYYY-MM.csv`). |

Custom exceptions in `backend/app/exceptions.py` return structured JSON error payloads (`error_code`, `message`, `details`) for `400` (`INVALID_SCHEDULE_EDIT`), `404` (`RESOURCE_NOT_FOUND`), `409` (`DUPLICATE_ASSIGNMENT`, `ROSTER_CONFLICT`), and `422` (`COVERAGE_GAP`, `VALIDATION_RULE_ERROR`).

---

## Documented Assumptions
1. **Calendar & Shift Granularity:** Scheduling operates at a **day-level** granularity per `(brand, process, work_date)` with a `shift_type` match (`DAY` by default). Sub-day hourly shift splits are not modeled.
2. **ISO Week Boundary:** `max_working_days_per_week` (default `6`) is evaluated across Monday–Sunday calendar weeks (`week_date_range` in `calendar_rules.py`).
3. **Leave Approval Semantics:** Only `LeaveStatus.APPROVED` requests exclude an employee from auto-scheduling and block manual `WORKING` edits; `PENDING` and `REJECTED` requests leave capacity intact.
4. **Multi-Process Coverage Within a Day:** A single employee (typical in single-resource brands) can hold multiple `WORKING` `RosterEntry` rows on the same `work_date` (one per active `(brand, process)`), while `count_week_working_days` counts distinct working dates so multi-process work on one day counts as 1 working day toward the weekly cap.
5. **Authentication Scope:** The system assumes internal single-tenant ops-manager usage without user login/RBAC layers.

---

## Deployment Instructions
### Option A: Single-Container Docker / Render (Recommended)
The root [Dockerfile](Dockerfile) builds `frontend/dist` and serves both `/api/*` and the React SPA from FastAPI on port `8000` (configured in [render.yaml](render.yaml)):
```bash
docker build -t rosterops-command .
docker run -p 8000:8000 -e CORS_ORIGINS='["*"]' rosterops-command
```

### Option B: Split Backend + Static Frontend
1. **Backend (Container or Process Manager):**
   - Set environment variables:
     ```bash
     export DATABASE_URL="sqlite:////var/data/roster.db"   # or PostgreSQL URL
     export CORS_ORIGINS='["https://roster.example.com"]'
     ```
   - Run with Uvicorn:
     ```bash
     uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
     ```
     *(Keep `--workers 1` when using SQLite to avoid write-lock contention; switch `DATABASE_URL` to PostgreSQL + pooled workers for multi-instance deployments.)*
2. **Frontend (Static Hosting / Nginx):**
   - Build with the production API base URL:
     ```bash
     cd frontend
     VITE_API_URL=https://api.roster.example.com npm run build
     ```
   - Serve `frontend/dist/` from Nginx, Vercel, Netlify, or a CDN.

---

## Tell Us How You Think

### 1. How did you model employees, brands, processes, pods, and their relationships?
We modeled the domain in SQLAlchemy 2.0 (`backend/app/models_org.py` and `models_roster.py`) around a clear operational boundary:
- **`Pod`** (`pods`) is the top-level operational unit, holding `lead_employee_id` (`SET NULL` on delete) and grouping both `Employee` and `Brand` records (`1:N`).
- **`Employee`** (`employees`) belongs to **one home `Pod`** (`pod_id`), tracks `is_pod_lead`, `weekly_off_days` (hard weekly offs), `preferred_off_days` (soft preferences), `max_working_days_per_week`, and `shift_type`.
- **`Brand`** (`brands`) belongs to a `Pod`, and **`Process`** (`processes`) defines the service catalog (`CS`, `ACC`, `RET`, `NDR`, `OV`).
- **`BrandProcessRule`** (`brand_process_rules`, unique on `(brand_id, process_id)`) decouples **client SLA calendars** (`calendar_type`, `custom_working_days`, `min_staff`, `priority`, `shift_type`) from employee schedules.
- **`Assignment`** (`assignments`, unique on `(employee_id, brand_id, process_id)`) forms the many-to-many skill/ownership bridge, with `is_primary` distinguishing dedicated brand owners from cross-trained backup floaters.
- **`RosterEntry`** and **`RosterConflict`** (`models_roster.py`) store daily schedule outputs (with nullable `brand_id`/`process_id` so leaves, weekly offs, public holidays, and standby days appear in every view) and flagged gaps/overrides.

### 2. How does your system generate a roster and determine whether it satisfies the required constraints?
`generate_monthly_roster` (`backend/app/engine/scheduler.py`) executes `run_schedule_in_memory` deterministically across every date in `YYYY-MM`:
1. Loads an `EngineContext` snapshot of active pods, employees, brands, processes, rules, assignments, `PublicHoliday` dates, and `APPROVED` `LeaveRequest` windows.
2. On each `work_date`, filters `BrandProcessRule` items whose client calendar is operating (`is_rule_operating_day`).
3. Sorts active rules by tightness (`rule_priority_key`: `365_DAYS` rules first, then ascending candidate count, descending `min_staff`, `priority`).
4. **Pass 1 (Assigned Staff):** Runs `select_rule_staff` (`assigner.py`), which enforces **hard constraints** (`is_active`, `shift_type` match, no shift clash on the date, not in `weekly_off_days`, no `APPROVED` leave, and under `max_working_days_per_week` in the Mon–Sun week) and splits survivors into `preferred` vs `pref_override` (on `preferred_off_days`).
5. **Pass 2 (Pod-Reserve Weekly-Off Relief):** After all dedicated shifts on `work_date` are placed, `select_pod_reserve_relief` (`assigner.py`) automatically assigns idle same-pod floaters/associates to relieve recurring `weekly_off_days` collisions on 365-day / 7-day brands (while intentionally surfacing `APPROVED` leave gaps on single-owner brands for explicit manager review). Any remaining shortfall emits a `MANDATORY` `RosterConflict` with ranked backups.
6. Emits explicit `WEEKLY_OFF`, `PUBLIC_HOLIDAY`, `PLANNED_LEAVE`, `COMP_OFF`, or standby `WORKING` rows for unallocated active employees, then `build_coverage_matrix` + `compute_roster_summary` verify every operating slot as `ADEQUATE` vs `GAP` (counting only brand-assigned shifts in `working_entries`). When leaves are created, approved, or deleted, `reconcile_leave_window` updates only affected dates without wiping unrelated manual edits.

### 3. How did you handle the difference between single-resource brands and brands with multiple employees?
There are no fragile special-case branches in the scheduler—the difference emerges naturally from `Assignment` cardinality and `rule_priority_key`:
- **Single-resource brands (~80%)** have only 1 `Assignment` per `(brand, process)`. That gives them `candidate_count = 1`, so `rule_priority_key` automatically schedules them *before* multi-employee rules. When that single owner works multiple processes for the brand (or multiple brands like `emp_11` on `NAVA` + `PURA`), `select_rule_staff` allows same-day multi-process assignment (`count_week_working_days` excludes `work_date` itself so multiple brand/process slots on one day count as 1 working day).
- **Multi-employee brands (~20%)** have 2–3 `Assignment` rows—either across distinct processes (`APEX`, `NORD`, `PULS`) or sharing a process (`URBN CS` with `min_staff=2`, 2 primary specialists with staggered Tue/Thu weekly offs + 1 cross-trained floater `is_primary=False`). `select_rule_staff` ranks `is_primary=True` ahead of floaters, so primary staff carry daily load while floaters automatically step in on weekly offs or leaves.

### 4. What happens when an employee manages all processes for a brand but is unavailable on a required working day?
When a single-resource employee has an `APPROVED` leave (e.g., `emp_02` Priya Nair on `VELO`, Dec 14–15) or a mandatory `weekly_off_days` collision on a `365_DAYS` brand (e.g., `emp_03` Rohan Kulkarni on `LUMA`, Wednesdays), `select_rule_staff` excludes them rather than silently breaking their leave/weekly-off.
1. `len(selected) < req_staff` triggers `classify_gap_conflict`:
   - If the employee owns 1 brand, it logs `SINGLE_RESOURCE_UNAVAILABLE` (`MANDATORY`) for every uncovered process on that brand.
   - If the employee owns >1 brand (e.g., `emp_11` Arjun Kapoor across `NAVA` and `PURA`), `len(brand_count_by_emp[emp_id]) > 1` triggers `MULTI_BRAND_CASCADE` (`MANDATORY`) across every affected brand and process.
2. `find_backup_candidates` immediately scans for active, off-conflict-free colleagues and ranks up to 3 backups (prioritizing same-pod floaters/associates with matching process skill and lowest weekly load) into `suggested_resolution`.
3. In the UI, the manager sees red gap badges, opens the Conflict Drawer or What-If Simulator, and assigns a backup via `EntryEditModal`, which calls `reconcile_date_conflicts` and marks the gap `is_resolved=True`.

### 5. How does your system handle conflicting requirements or insufficient staffing?
The engine explicitly separates **hard constraints (`MANDATORY`)** from **soft constraints (`PREFERENCE`)** rather than failing the whole generation run or silently dropping requirements:
- **Soft preference vs. mandatory coverage:** If an employee's `preferred_off_days` (e.g., Saturday `[5]`) collides with a brand's mandatory operating day (`NO_SUNDAYS_OR_HOLIDAYS`), coverage wins, the employee is scheduled, and a `PREFERENCE_OVERRIDDEN` (`PREFERENCE`) warning is surfaced.
- **Partial shortfall on shared processes:** If a `min_staff=2` rule (like `URBN CS`) loses two assignees on the same day (`1/2` covered), the engine records `INSUFFICIENT_STAFFING` (`MANDATORY`) with backup candidates instead of zeroing out the shift.
- **Manual override guardrails:** `validate_edit_fields` (`reconcile.py`) raises HTTP `400` (`InvalidScheduleEditError`) if someone tries to manually mark an employee `WORKING` during an `APPROVED` leave. Other manual conflicts (`WEEKLY_OFF_VIOLATION`, `SHIFT_MISMATCH`, `MAX_WORKING_DAYS_EXCEEDED`) are permitted as explicit `is_manual_override=True` decisions if an ops manager intentionally overrides them, while `validate_date_conflicts` immediately logs `MANDATORY` alerts so risks stay visible.

### 6. Which parts of the process did you automate, and which did you leave under human control? Why?
- **Automated:** Calendar evaluation (`BrandProcessRule` vs `PublicHoliday`), constraint-ordered monthly roster generation, hard-rule enforcement (`APPROVED` leaves, weekly offs, weekly day caps, shift matching), multi-brand cascade & gap classification, ranked pod-backup discovery, and What-If impact simulation. These are deterministic, high-volume checks across 36+ employees × 30/31 days × 40+ rules where manual spreadsheets fail silently.
- **Left under human control:** Approving/rejecting leave requests, granting overtime/exceeding `max_working_days_per_week`, reassigning a specific backup floater to resolve a `MANDATORY` gap, and deciding whether to cross-train staff to honor `PREFERENCE_OVERRIDDEN` warnings. Reassigning a human onto an unfamiliar brand or approving extra days involves client nuance and fairness trade-offs that a manager should explicitly confirm—supported by one-click backup suggestions and instant impact reconciliation.

### 7. If the company doubled its team and brand count, what would you change about your solution?
At ~72+ employees and ~36+ brands:
1. **Database & Concurrency:** Migrate `DATABASE_URL` from SQLite to PostgreSQL so multi-user concurrent edits, row-level locking, and multiple Uvicorn workers work cleanly without SQLite write-lock contention.
2. **Incremental / Pod-Scoped Scheduling & Indexing:** Add composite DB indexes on `(roster_month, work_date, employee_id)` and `(roster_month, brand_id, process_id)`, and support pod-scoped partial regeneration instead of wiping/re-inserting the entire company month.
3. **UI Virtualization & Pagination:** Paginate or virtualize rows in `CompanyMatrixView` and filter `/api/roster` server-side by Pod/Brand by default so the browser DOM stays fast as the matrix grows beyond 70×31 cells.
4. **Fairness Rotation Across Floaters:** Track cumulative monthly standby/backup assignments per floater so `select_rule_staff` and `find_backup_candidates` balance monthly load evenly rather than relying primarily on `week_days` and `employee_id` tie-breaking.

### 8. If you had one additional week to work on this, what would you improve first?
1. **Cross-Pod & Brand-Affinity Backup Scoring + One-Click Auto-Fill:** Upgrade `find_backup_candidates` to score prior experience on the exact brand (historical `RosterEntry` count) and add a one-click "Apply Suggested Backup" action directly inside `ConflictDrawer` and `SimulatorResults` rather than opening `EntryEditModal` per cell.
2. **Shift-Time & Timezone Support:** Extend `shift_type` from string tags (`DAY`) into structured start/end hours with timezone-aware overlap detection for brands spanning US/EU/IST support windows.
3. **Audit History & Role-Based Approvals:** Add an immutable `RosterAuditLog` table recording who made each `is_manual_override` edit, alongside Pod Lead vs. Ops Admin roles for leave approval and roster sign-off.
