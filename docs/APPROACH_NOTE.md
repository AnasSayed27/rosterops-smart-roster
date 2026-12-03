# Approach Note — Multi-Pod Workforce Roster & Conflict Engine

## 1. Problem & Operational Reality
Multi-brand e-commerce operations run on pod structures where **~80% of accounts rely on a single dedicated specialist** across multiple service lines (`CS`, `ACC`, `RET`, `NDR`, `OV`), while **~20% use multi-employee teams** with split or shared (`min_staff >= 2`) processes. Meanwhile, client operating calendars (`365_DAYS`, `EXCEPT_PUBLIC_HOLIDAYS`, `NO_SUNDAYS_OR_HOLIDAYS`, `CUSTOM_DAYS`) operate independently of each employee's fixed `weekly_off_days`, `preferred_off_days`, `max_working_days_per_week`, and `LeaveRequest` windows.

## 2. Solution Architecture
- **Backend (`FastAPI` + `SQLAlchemy 2.0` + `SQLite` + `Pydantic v2`):**
  - Relational schema (`backend/app/models_org.py`, `models_roster.py`) enforcing SQLite foreign keys (`PRAGMA foreign_keys=ON`) and decoupling client rules (`BrandProcessRule`) from employee ownership (`Assignment`) and daily schedule outputs (`RosterEntry`, `RosterConflict`).
  - Modular pure-Python deterministic engine (`backend/app/engine/`) split cleanly into calendar evaluation (`calendar_rules.py`), staff selection (`assigner.py`), conflict classification & backup ranking (`backup.py`), monthly generation (`scheduler.py`), post-edit reconciliation (`validator.py`, `date_validator.py`, `reconcile.py`, `impact.py`), and non-destructive simulation (`simulator.py`).
  - Full CRUD & roster REST API (`backend/app/routes/`) with custom structured HTTP exceptions (`backend/app/exceptions.py`) and CSV export (`roster_export.py`).
- **Frontend (`React 19` + `TypeScript` + `Vite`):**
  - Operational dashboard (`frontend/src/`) exposing **5 stakeholder views** (Company Matrix, Pod-Wise, Brand-Wise, Process-Wise, Employee-Wise), a **Conflict & Validation Drawer** (`MANDATORY` vs `PREFERENCE`), an interactive **Manual Edit & Impact Modal**, a **What-If Change Simulator**, and a **Config & Admin Workspace** for live CRUD without code changes.

## 3. Key Engineering Decisions
1. **Tightest-Constraint-First Greedy Ordering:** Sorting active daily rules by `(365_DAYS first, fewest assigned candidates, -min_staff, priority)` ensures single-resource and 365-day client SLAs claim capacity before flexible multi-staff rules.
2. **Hard vs. Soft Constraint Separation:** `APPROVED` leaves, mandatory `weekly_off_days`, shift mismatches, and weekly day caps never auto-violate; `preferred_off_days` may be overridden to preserve mandatory coverage, emitting a `PREFERENCE_OVERRIDDEN` warning rather than a false coverage failure.
3. **Actionable Conflict Resolution:** Unmet slots are classified (`SINGLE_RESOURCE_UNAVAILABLE`, `MULTI_BRAND_CASCADE`, `INSUFFICIENT_STAFFING`, `NO_AVAILABLE_EMPLOYEE`, `NO_ASSIGNED_EMPLOYEE`) and paired with ranked same-pod/process-skilled backup candidates (`find_backup_candidates`).
4. **Unified In-Memory Engine for Generation & Simulation:** `simulate_roster_change` invokes `run_schedule_in_memory` with ephemeral `extra_leaves` or `rule_overrides`, guaranteeing simulation previews match actual scheduler behavior without mutating the database.
