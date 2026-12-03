# 03 — Edge Cases & Real Conflicts Caught

Every edge case below is implemented in `backend/app/engine/`, triggered by the starter dataset in `backend/app/seed_data.py`, and verified in `backend/tests/test_scheduler.py` and `backend/tests/test_conflicts.py`.

---

## 1. Single-Resource Employee Takes Planned Leave on Mandatory Operating Days
- **Real Trigger (`seed_data.py`):** **Priya Nair (`emp_02`)** is the sole employee assigned to **VeloWear (`VELO`)** across `CS`, `ACC`, and `NDR` (`NO_SUNDAYS_OR_HOLIDAYS`, `min_staff=1`). She has an `APPROVED` `PLANNED_LEAVE` on **2026-12-14 (Mon) – 2026-12-15 (Tue)**.
- **How the Engine Catches It:** `select_rule_staff` excludes Priya via `find_approved_leave`. Because `len(assigned_ids) == 1` and Priya only owns one brand, `classify_gap_conflict` emits `SINGLE_RESOURCE_UNAVAILABLE` (`severity=MANDATORY`) for `VELO CS`, `VELO ACC`, and `VELO NDR` on both dates.
- **Resolution Flow:** `find_backup_candidates` surfaces Pod Alpha reserves (e.g., **Dev Sharma**, Cross-Trained Floater). Verified in `test_conflicts.py::test_manual_edit_resolves_gap_and_blocks_approved_leave_override`, where adding Dev Sharma via `create_entry_with_impact` marks the conflict `is_resolved=True`.

---

## 2. Multi-Brand Cascade Gap from One Employee's Absence
- **Real Trigger (`seed_data.py`):** **Arjun Kapoor (`emp_11`)** in Pod Bravo is the sole specialist assigned to **two separate brands**: **NavaTea (`NAVA`)** (`CS`, `ACC`) and **PuraOil (`PURA`)** (`CS`, `OV`). Arjun has an `APPROVED` `PLANNED_LEAVE` on **2026-12-21 (Mon) – 2026-12-22 (Tue)**.
- **How the Engine Catches It:** `brand_count_by_emp[emp_11]` has size 2 (`NAVA` and `PURA`). When Arjun is excluded by leave, `classify_gap_conflict` detects `len(brand_count_by_emp[emp_id]) > 1` and flags every uncovered slot across both brands as `MULTI_BRAND_CASCADE` (`severity=MANDATORY`).
- **Verification:** `test_conflicts.py::test_detects_single_resource_multi_brand_and_preference_conflicts` explicitly asserts that on `2026-12-21`, both `NAVA` and `PURA` appear under `MULTI_BRAND_CASCADE`.

---

## 3. Insufficient Staffing on a Shared High-Volume Process (`min_staff = 2`)
- **Real Trigger (`seed_data.py` + `test_conflicts.py`):** **UrbanCart (`URBN`)** in Pod Delta requires `min_staff = 2` for `CS` on a `365_DAYS` calendar. Assigned staff are **Neha Agarwal (`emp_32`, primary)**, **Tarun Khanna (`emp_33`, primary)**, and **Akash Verma (`emp_35`, secondary floater)**.
  - When only Neha takes her seeded `COMP_OFF` on **2026-12-18 (Fri)**, Tarun + Akash absorb the workload (`2/2` met, zero gap — verified in `test_staggered_365_day_and_shared_cs_absorption` and `test_simulate_change_single_vs_shared_team`).
  - When a second assigned specialist (**Tarun Khanna**) also has an `APPROVED` `SICK_LEAVE` on `2026-12-18`, only Akash Verma (`1/2`) remains.
- **How the Engine Catches It:** Because `selected_count == 1 > 0` yet `1 < 2`, `classify_gap_conflict` logs `INSUFFICIENT_STAFFING` (`severity=MANDATORY`) and recommends Pod Delta backups (e.g., **Simran Kaur**). Verified in `test_conflicts.py::test_shared_process_insufficient_staffing_conflict`.

---

## 4. Soft Preference Override vs. Mandatory Hard Constraint
- **Real Trigger (`seed_data.py`):** Five single-resource specialists (**Priya Nair** `VELO`, **Sneha Iyer** `KORA`, **Divya Menon** `SOLA`, **Harsh Vardhan** `VERD`, **Shreya Kulkarni** `AURA`) have `weekly_off_days = [6]` (Sunday) and `preferred_off_days = [5]` (Saturday), while their brands' `NO_SUNDAYS_OR_HOLIDAYS` / `EXCEPT_PUBLIC_HOLIDAYS` rules **require Saturday coverage**.
- **How the Engine Catches It:** `select_rule_staff` splits eligible candidates into `preferred` and `pref_override`. Finding zero backup in `preferred`, it assigns the specialist from `pref_override` to protect the client SLA and records `PREFERENCE_OVERRIDDEN` (`severity=PREFERENCE`) instead of breaking coverage or silently ignoring the preference.
- **Contrast with Mandatory Guardrails:** Pending leaves (e.g., **Varun Chawla `emp_29`** on Dec 28–29 with `LeaveStatus.PENDING`) are **not** treated as absences (`test_scheduler.py`), whereas attempting to manually schedule an employee on an `APPROVED` leave raises `InvalidScheduleEditError` (HTTP `400` in `reconcile.py::validate_edit_fields`).

---

## 5. 365-Day Single-Resource Weekly-Off Collision & Manual Override Guardrails
- **Real Trigger (`seed_data.py`):**
  - **LumaSkin (`LUMA`)** runs `CS` on `365_DAYS` with only **Rohan Kulkarni (`emp_03`)** assigned (`weekly_off_days=[2]`, Wednesday).
  - **OrbiSound (`ORBI`)** runs `CS` on `365_DAYS` with only **Pooja Reddy (`emp_20`)** assigned (`weekly_off_days=[3]`, Thursday).
  - Unlike `APEX`, `NORD`, and `PULS` (which pair a staggered primary specialist with a cross-trained floater), `LUMA` and `ORBI` lack a secondary assignment.
- **How the Engine Catches It:** Because mandatory `weekly_off_days` are never auto-violated, every Wednesday on `LUMA CS` and every Thursday on `ORBI CS` raises `SINGLE_RESOURCE_UNAVAILABLE` (`MANDATORY`) explaining `"has mandatory weekly off (Wed/Thu)"` and recommending a same-pod floater (`Dev Sharma` / `Gaurav Jain`).
- **Post-Edit Validation (`date_validator.py`):** If a manager manually forces an employee into a `WORKING` cell via `PATCH /api/roster/entries/{id}` or `POST /api/roster/entries`, `validate_date_conflicts` immediately catches and flags:
  - `WEEKLY_OFF_VIOLATION` (`MANDATORY`) — working on `weekly_off_days`
  - `SHIFT_MISMATCH` (`MANDATORY`) — employee `shift_type != rule.shift_type`
  - `MAX_WORKING_DAYS_EXCEEDED` (`MANDATORY`) — working more than `max_working_days_per_week` in that Mon–Sun ISO week
