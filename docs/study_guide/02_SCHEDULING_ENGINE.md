# 02 — Scheduling Engine Study Guide

The scheduling engine lives in `backend/app/engine/` and uses a **deterministic greedy constraint-satisfaction loop** in pure Python—no LLMs, no black-box solvers, and 100% reproducible outputs given the same database state.

---

## Module Breakdown

| File | Responsibility |
| :--- | :--- |
| `calendar_rules.py` | Loads `EngineContext`, parses `YYYY-MM` dates, evaluates `BrandProcessRule` operating calendars (`is_rule_operating_day`), and computes rule sorting keys (`rule_priority_key`). |
| `scheduler.py` | Runs the day-by-day greedy loop (`run_schedule_in_memory`) and persists monthly `RosterEntry` and `RosterConflict` rows (`generate_monthly_roster`). |
| `assigner.py` | Selects eligible employees per rule (`select_rule_staff`), preferring non-preferred-off staff first, and generates daily off/standby rows (`build_idle_or_off_entry`). |
| `backup.py` | Counts weekly working days (`count_week_working_days`), classifies gap conflicts (`classify_gap_conflict`), and ranks cross-trained/same-pod backup candidates (`find_backup_candidates`). |
| `validator.py` & `date_validator.py` | Builds the daily brand-process coverage matrix (`build_coverage_matrix`), KPI summary (`compute_roster_summary`), and post-edit date re-validation (`validate_date_conflicts`). |
| `reconcile.py` & `impact.py` | Validates manual cell edits (`validate_edit_fields`), reconciles resolved vs. newly introduced conflicts (`reconcile_date_conflicts`), and executes `PATCH`/`POST` edits (`update_entry_with_impact`, `create_entry_with_impact`). |
| `simulator.py` | Runs in-memory "What-If" comparisons (`simulate_roster_change`) without mutating persisted roster rows. |

---

## Step-by-Step Walkthrough of `run_schedule_in_memory`

### Step 1: Load Snapshot (`load_engine_context`)
Before looping, `calendar_rules.load_engine_context(db)` loads all `Pod`, `Employee`, `Brand`, `Process`, `BrandProcessRule`, `Assignment`, `PublicHoliday`, and `APPROVED` `LeaveRequest` rows into an in-memory `EngineContext` dataclass.
- `run_schedule_in_memory` accepts optional `extra_leaves` and `rule_overrides` so `simulator.py` can reuse the exact same algorithm for non-destructive what-if previews.

### Step 2: Index Active Assignments
`scheduler.py` builds two lookup maps over active employees and active brands:
- `assigned_by_pair[(brand_id, process_id)]`: list of `Assignment` objects eligible for that slot.
- `brand_count_by_emp[employee_id]`: set of `brand_id`s each employee owns (used later to detect `MULTI_BRAND_CASCADE` gaps).

### Step 3: Iterate Day-by-Day Across the Month
For each `work_date` in `parse_month_dates(month)`:
1. **Filter active operating rules:** Every active brand's `BrandProcessRule` is checked with `is_rule_operating_day(cal_type, custom_working_days, work_date, ctx.holiday_dates)`:
   - `365_DAYS` → always `True`
   - `EXCEPT_PUBLIC_HOLIDAYS` → `True` unless `work_date` is a `PublicHoliday`
   - `NO_SUNDAYS_OR_HOLIDAYS` → `True` unless Sunday (`weekday() == 6`) or `PublicHoliday`
   - `CUSTOM_DAYS` → `True` if `work_date.weekday()` is in `custom_working_days`
2. **Prioritize Tightest Constraints First (`rule_priority_key`):**
   Active rules on `work_date` are sorted deterministically by:
   ```python
   (
       0 if rule.calendar_type == CalendarType.DAYS_365 else 1,  # 1. 365-day SLAs first
       candidate_count,                                          # 2. Fewest assigned candidates (single-resource = 1)
       -rule.min_staff,                                          # 3. Higher headcount demand first
       rule.priority,                                            # 4. Configured rule priority
       rule.brand_id,                                            # 5. Deterministic tie-breakers
       rule.process_id,
   )
   ```
   **Why this ordering matters (~80% single-resource vs ~20% multi-resource):**
   Single-resource brands have `candidate_count = 1`, and 365-day brands run every day. By allocating them before multi-employee or flexible rules, a shared floater or cross-trained specialist is never accidentally consumed by an easier slot before a tight 365-day or single-owner slot is checked.

### Step 4: Hard Filtering & Soft Preference Handling (`select_rule_staff`)
For each prioritized `(rule, req_staff)`:
1. **Hard Exclusions** (never violated automatically):
   - Inactive employee (`not emp.is_active`)
   - Shift mismatch (`emp.shift_type != rule.shift_type` or already assigned to a different shift on `work_date`)
   - Mandatory weekly off (`work_date.weekday() in emp.weekly_off_days`)
   - Approved absence (`find_approved_leave(emp_id, work_date, all_leaves)` returns a match)
   - Weekly cap reached (`not already_working and week_days >= emp.max_working_days_per_week` across the Mon–Sun week)
2. **Two-Bucket Ranking:**
   Eligible candidates are ranked by `(0 if is_primary else 1, entries_today_by_emp, week_days, emp_id)` and split into:
   - `preferred`: candidates NOT on `preferred_off_days`
   - `pref_override`: candidates whose `preferred_off_days` includes `work_date.weekday()`
3. **Greedy Selection & Preference Override:**
   - First fill up to `req_staff` from `preferred`.
   - If still short (`len(selected) < req_staff`), pull from `pref_override`, record each such assignment, and emit a `PREFERENCE_OVERRIDDEN` conflict (`severity = PREFERENCE`) so managers see the trade-off without blocking coverage.

### Step 5: Gap Classification & Ranked Backup Recommendations
If `len(selected) < req_staff` after checking both buckets:
1. `classify_gap_conflict` inspects the assigned pool and produces a specific `MANDATORY` conflict type:
   - `NO_ASSIGNED_EMPLOYEE` (0 assignments configured)
   - `MULTI_BRAND_CASCADE` (a blocked assignee owns >1 brand)
   - `SINGLE_RESOURCE_UNAVAILABLE` (1 assigned owner is blocked by leave or weekly off)
   - `INSUFFICIENT_STAFFING` (partial coverage, e.g., `1/2` on `URBN CS`)
   - `NO_AVAILABLE_EMPLOYEE` (multiple assignees, all blocked)
2. `find_backup_candidates` scans all active employees not yet assigned to this slot who pass hard constraints (shift match, not on weekly off, not on approved leave, under `max_working_days_per_week`) and are either **in the same Pod** or **skilled in the target `process_id`**. It ranks up to 3 candidates by:
   `same pod` → `process skill` → `free today` → `floater/associate role` → `not preferred off` → `non-lead before pod lead` → `fewest weekly days` → `emp_id`.
3. The formatted backup string is stored in `RosterConflict.suggested_resolution`.

### Step 6: Full Daily Employee Visibility (`build_idle_or_off_entry`)
After all rules for `work_date` are processed, any active employee with `entries_today_by_emp[emp.id] == 0` receives one explicit entry (`PLANNED_LEAVE`, `COMP_OFF`, `WEEKLY_OFF`, `PUBLIC_HOLIDAY`, or `WORKING` with `"Pod Lead Oversight"` / `"Standby / Cross-Trained Reserve"`). That guarantees every employee has a complete cell for every date in all 5 stakeholder views.
