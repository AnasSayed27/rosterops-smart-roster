# 01 — Data Model Study Guide

This guide explains how the database schema in `backend/app/models_org.py` and `backend/app/models_roster.py` (re-exported via `backend/app/models.py`) models multi-pod e-commerce operations, separating **client SLA calendars** from **employee availability** and tracking **daily schedules and conflicts**.

---

## High-Level Entity Map

```
Pod (1) ────────< Employee (N)
 │                     │
 │ (1:N)               ├──< LeaveRequest (N)
 ▼                     ├──< Assignment (N) >── Brand (1) ──< BrandProcessRule (N) >── Process (1)
Brand (N)              │
                       └──< RosterEntry (N)     [and RosterConflict tracks gaps/overrides]
```

---

## 1. Organizational Structure (`models_org.py`)

### `Pod` (`pods` table)
- **What it is:** An operational team unit (`Alpha`, `Bravo`, `Charlie`, `Delta`).
- **Key columns:** `id`, `name` (unique), `lead_employee_id` (nullable FK to `employees.id` with `use_alter=True` and `ondelete="SET NULL"` to avoid circular-FK creation issues), `lead_name`, `description`.
- **Relationships:** Groups multiple `Employee` records (`Pod.employees`) and multiple client `Brand` records (`Pod.brands`).

### `Employee` (`employees` table)
- **What it is:** An operations specialist, senior specialist, floater, associate, or pod lead.
- **Key columns:**
  - `pod_id` (FK to `pods.id`, `ondelete="RESTRICT"`): **Every employee belongs to exactly one Pod.**
  - `is_pod_lead`: Flags the pod's designated lead.
  - `weekly_off_days` (JSON list of ints `0..6`, where `0=Mon .. 6=Sun`): **Mandatory** weekly rest days (e.g., `[6]` for Sunday off, or `[2]` for Wednesday off on 365-day teams).
  - `preferred_off_days` (JSON list of ints `0..6`): **Soft** rest preferences (e.g., `[5]` for Saturday) that the scheduler honors when staffed, but may override if mandatory client coverage would otherwise fail.
  - `max_working_days_per_week` (int, default `6`): Weekly workload cap enforced across Monday–Sunday ISO weeks.
  - `shift_type` (str, default `"DAY"`), `is_active` (bool).
- **Why it works this way:** An employee belongs to one home `Pod`, but via `Assignment` they can support **multiple Brands and multiple Processes**.

### `Brand` (`brands` table)
- **What it is:** A client account (18 seeded brands total: 14 single-resource accounts like `VeloWear`/`VELO` and `LumaSkin`/`LUMA`, plus 4 multi-employee accounts like `ApexGear`/`APEX` and `UrbanCart`/`URBN`).
- **Key columns:** `id`, `name` (unique), `code` (unique short ticker shown in matrix cells), `pod_id` (FK to `pods.id`, `ondelete="RESTRICT"`), `tier` (`ENTERPRISE`, `GROWTH`, `STANDARD`), `is_active`.

### `Process` (`processes` table)
- **What it is:** An operational service line (`CS` Customer Support, `ACC` Abandoned Cart Conversions, `RET` Retention, `NDR` Non-Delivery Report, `OV` Order Verification).
- **Key columns:** `id`, `name` (unique), `code` (unique), `description`.

---

## 2. Separating Client Calendars from Employee Schedules

A core domain trap in roster apps is mixing up *"when the client expects service"* with *"when an employee works."* Our schema keeps them strictly decoupled across two tables:

### `BrandProcessRule` (`brand_process_rules` table)
- **What it is:** The **client SLA / operating calendar** for a specific `(brand_id, process_id)` pair (`uq_brand_process_rule` unique constraint).
- **Key columns:**
  - `calendar_type` (`CalendarType` enum in `backend/app/enums.py`):
    - `365_DAYS`: Operates every day, including Sundays and public holidays.
    - `EXCEPT_PUBLIC_HOLIDAYS`: Operates Sundays, closes on `PublicHoliday` dates.
    - `NO_SUNDAYS_OR_HOLIDAYS`: Closed on Sundays (`weekday() == 6`) and `PublicHoliday` dates.
    - `CUSTOM_DAYS`: Operates only on weekday indices listed in `custom_working_days` (e.g., `[0, 1, 2, 3, 4]` for Mon–Fri).
  - `min_staff` (int, default `1`; e.g., `2` for `URBN` `CS`), `priority` (int, default `1`), `shift_type` (default `"DAY"`).
- **Why separate it:** One brand can run `CS` on `365_DAYS` while running `RET` on `EXCEPT_PUBLIC_HOLIDAYS` and `NDR` on `NO_SUNDAYS_OR_HOLIDAYS`—all without altering individual employee profiles.

### `Assignment` (`assignments` table)
- **What it is:** The many-to-many skill/ownership bridge linking `(employee_id, brand_id, process_id)` (`uq_emp_brand_process` unique constraint).
- **Key columns:** `employee_id`, `brand_id`, `process_id`, `is_primary` (bool, default `True`).
- **How single-resource vs. multi-resource brands are represented:**
  - **Single-resource brand (~80%):** One employee holds `Assignment` rows for all processes under that brand (e.g., `Priya Nair` owns `VELO CS`, `VELO ACC`, and `VELO NDR`; `Arjun Kapoor` owns both `NAVA` and `PURA`).
  - **Multi-resource brand (~20%):** Multiple employees hold assignments on the same brand—either split by process (`APEX`, `NORD`, `PULS`) or sharing a process with `is_primary=True` / `False` (`URBN CS` has `Neha Agarwal`, `Tarun Khanna`, and floater `Akash Verma`).

---

## 3. Calendars, Absences, and Schedule Outputs (`models_roster.py`)

### `PublicHoliday` (`public_holidays` table)
- Stores unique `holiday_date`, `name`, and `is_national` flag. Checked by `is_rule_operating_day()` for `EXCEPT_PUBLIC_HOLIDAYS` and `NO_SUNDAYS_OR_HOLIDAYS` rules.

### `LeaveRequest` (`leave_requests` table)
- Stores `employee_id`, `start_date`, `end_date`, `leave_type` (`LeaveType`: `PLANNED_LEAVE`, `COMP_OFF`, `SICK_LEAVE`, `UNAVAILABLE`), `status` (`LeaveStatus`: `APPROVED`, `PENDING`, `REJECTED`), and `reason`.
- **Important rule:** Only `APPROVED` leaves block scheduling (`load_engine_context` filters on `LeaveStatus.APPROVED`). `PENDING` or `REJECTED` requests do not pull an employee off the roster.

### `RosterEntry` (`roster_entries` table)
- **What it is:** One generated or manually edited daily cell for an employee in a `roster_month` (`YYYY-MM`).
- **Key columns:** `work_date`, `employee_id`, `brand_id` (nullable), `process_id` (nullable), `status` (`RosterStatus`: `WORKING`, `WEEKLY_OFF`, `PUBLIC_HOLIDAY`, `PLANNED_LEAVE`, `COMP_OFF`), `is_manual_override` (bool), `notes`.
- **Why `brand_id` and `process_id` are nullable:** Every active employee gets full daily visibility across the month. Non-working statuses (`WEEKLY_OFF`, `PUBLIC_HOLIDAY`, `PLANNED_LEAVE`, `COMP_OFF`) and unallocated standby/oversight days (`WORKING` with `"Pod Lead Oversight"` or `"Standby / Cross-Trained Reserve"`) use `brand_id=None, process_id=None`. Conversely, an employee covering multiple processes on one day (e.g., `VELO CS` + `VELO ACC` + `VELO NDR`) has multiple `WORKING` rows for that `work_date`.

### `RosterConflict` (`roster_conflicts` table)
- **What it is:** Persistent audit trail of every detected coverage gap or soft-preference override in a `roster_month`.
- **Key columns:** `work_date`, `brand_id`, `process_id`, `employee_id` (all nullable FKs), `conflict_type` (e.g., `SINGLE_RESOURCE_UNAVAILABLE`, `MULTI_BRAND_CASCADE`, `INSUFFICIENT_STAFFING`, `PREFERENCE_OVERRIDDEN`, `WEEKLY_OFF_VIOLATION`, `SHIFT_MISMATCH`, `MAX_WORKING_DAYS_EXCEEDED`), `severity` (`ConflictSeverity`: `MANDATORY` vs. `PREFERENCE`), `message`, `suggested_resolution` (ranked backup recommendations), and `is_resolved` (bool).
