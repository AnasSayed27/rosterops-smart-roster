export type CalendarType =
  | '365_DAYS'
  | 'EXCEPT_PUBLIC_HOLIDAYS'
  | 'NO_SUNDAYS_OR_HOLIDAYS'
  | 'CUSTOM_DAYS';

export type LeaveType =
  | 'PLANNED_LEAVE'
  | 'COMP_OFF'
  | 'SICK_LEAVE'
  | 'UNAVAILABLE';

export type LeaveStatus = 'APPROVED' | 'PENDING' | 'REJECTED';

export type RosterStatus =
  | 'WORKING'
  | 'WEEKLY_OFF'
  | 'PUBLIC_HOLIDAY'
  | 'PLANNED_LEAVE'
  | 'COMP_OFF';

export type ConflictSeverity = 'MANDATORY' | 'PREFERENCE';

export type MainTab =
  | 'company'
  | 'pod'
  | 'brand'
  | 'process'
  | 'employee'
  | 'simulator'
  | 'admin';

export interface Pod {
  id: number;
  name: string;
  lead_employee_id: number | null;
  lead_name: string | null;
  description: string | null;
}

export interface Employee {
  id: number;
  name: string;
  email: string;
  role: string;
  pod_id: number;
  is_pod_lead: boolean;
  weekly_off_days: number[];
  preferred_off_days: number[];
  max_working_days_per_week: number;
  shift_type: string;
  is_active: boolean;
}

export interface Brand {
  id: number;
  name: string;
  code: string;
  pod_id: number;
  tier: string;
  is_active: boolean;
}

export interface ProcessItem {
  id: number;
  name: string;
  code: string;
  description: string | null;
}

export interface BrandProcessRule {
  id: number;
  brand_id: number;
  process_id: number;
  calendar_type: CalendarType;
  custom_working_days: number[];
  min_staff: number;
  priority: number;
  shift_type: string;
}

export interface Assignment {
  id: number;
  employee_id: number;
  brand_id: number;
  process_id: number;
  is_primary: boolean;
}

export interface PublicHoliday {
  id: number;
  holiday_date: string;
  name: string;
  is_national: boolean;
}

export interface LeaveRequest {
  id: number;
  employee_id: number;
  start_date: string;
  end_date: string;
  leave_type: LeaveType;
  status: LeaveStatus;
  reason: string | null;
}

export interface RosterEntry {
  id: number;
  roster_month: string;
  work_date: string;
  employee_id: number;
  brand_id: number | null;
  process_id: number | null;
  status: RosterStatus;
  is_manual_override: boolean;
  notes: string | null;
}

export interface RosterConflict {
  id: number;
  roster_month: string;
  work_date: string;
  brand_id: number | null;
  process_id: number | null;
  employee_id: number | null;
  conflict_type: string;
  severity: ConflictSeverity;
  message: string;
  suggested_resolution: string | null;
  is_resolved: boolean;
}

export interface RosterSummary {
  month: string;
  total_entries: number;
  working_entries: number;
  conflict_count: number;
  mandatory_conflicts: number;
  preference_conflicts: number;
  coverage_rate: number;
}

export interface CoverageCell {
  work_date: string;
  brand_id: number;
  brand_code: string;
  brand_name: string;
  process_id: number;
  process_code: string;
  required_staff: number;
  assigned_staff: number;
  is_operating_day: boolean;
  status: string;
  assigned_employee_ids: number[];
}

export interface RosterQueryResponse {
  month: string;
  entries: RosterEntry[];
  conflicts: RosterConflict[];
  coverage: CoverageCell[];
  summary: RosterSummary;
}

export interface RosterGenerateResponse {
  summary: RosterSummary;
  conflicts: RosterConflict[];
}

export interface RosterEditImpactResponse {
  entry: RosterEntry;
  conflicts: RosterConflict[];
  newly_introduced_conflicts: RosterConflict[];
  resolved_conflicts: number;
}

export interface BackupCandidate {
  employee_id: number;
  employee_name: string;
  pod_name: string;
  reason: string;
  is_same_pod: boolean;
  has_process_skill: boolean;
}

export interface SimulationImpactItem {
  work_date: string;
  brand_id: number;
  brand_code: string;
  brand_name: string;
  process_id: number;
  process_code: string;
  previous_staff: number;
  simulated_staff: number;
  required_staff: number;
  absorbed_by_team: boolean;
  backup_candidates: BackupCandidate[];
  message: string;
}

export interface SimulateChangeRequest {
  month: string;
  employee_id?: number | null;
  start_date?: string | null;
  end_date?: string | null;
  leave_type?: LeaveType;
  rule_id?: number | null;
  new_calendar_type?: CalendarType | null;
  new_custom_working_days?: number[] | null;
  new_min_staff?: number | null;
}

export interface SimulateChangeResponse {
  month: string;
  affected_days: number;
  new_gap_count: number;
  absorbed_count: number;
  impacts: SimulationImpactItem[];
}
