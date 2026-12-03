# 04 — Interview Defense: Why Relational SQLite + Deterministic Greedy Logic?

When defending this architecture in a technical interview, use these three core engineering points:

1. **Explicit, Auditable Relational Modeling Over Unstructured Rules:**
   Separating `Pod`, `Employee`, `Brand`, `Process`, `BrandProcessRule`, and `Assignment` in SQLite/SQLAlchemy 2.0 cleanly models the real operational boundary: *an employee belongs to one Pod, serves multiple Brands/Processes via `Assignment`, and obeys client SLAs (`BrandProcessRule`) that are completely decoupled from personal `weekly_off_days` and `LeaveRequest` windows*. Adding a new brand, changing a calendar from `NO_SUNDAYS_OR_HOLIDAYS` to `365_DAYS`, or reassigning a floater requires a single database row change—zero code edits and zero prompt engineering.

2. **Deterministic, Reproducible Constraint Satisfaction Over AI / Black-Box Solvers:**
   Operations managers cannot debug a hallucinated LLM schedule or wait for an opaque MILP/CP-SAT solver to fail silently without explaining *why*. Our pure-Python greedy loop (`run_schedule_in_memory`) sorts rules by tightness (`365_DAYS` first, then fewest assigned candidates so ~80% single-resource accounts are protected before flexible multi-staff slots), enforces hard constraints (`APPROVED` leaves, `weekly_off_days`, `shift_type`, `max_working_days_per_week`), and distinguishes `PREFERENCE` overrides from `MANDATORY` blockers. Every run for a given DB state produces the **exact same schedule, conflict classification, and ranked pod backup suggestions** in milliseconds.

3. **Real-Time Validation & Non-Destructive What-If Simulation:**
   Because the scheduling and validation engine is stateless and runs in-memory (`run_schedule_in_memory`, `validate_date_conflicts`, `simulate_roster_change`), the same code powers monthly generation, instant `PATCH`/`POST` manual-edit impact reconciliation (`reconcile_date_conflicts`), and non-destructive leave/rule simulations—guaranteeing zero drift between what the simulator previews and what the roster generator actually commits.
