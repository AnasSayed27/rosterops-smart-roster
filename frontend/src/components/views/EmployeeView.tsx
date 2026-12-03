import { useMemo, useState } from 'react';
import type {
  Assignment,
  Brand,
  Employee,
  LeaveRequest,
  Pod,
  ProcessItem,
  RosterConflict,
  RosterEntry,
} from '../../types/roster';
import { formatWeekdayList, getMonthDays, statusLabel } from '../../utils/dateUtils';

interface EmployeeViewProps {
  month: string;
  pods: Pod[];
  employees: Employee[];
  brands: Brand[];
  processes: ProcessItem[];
  assignments: Assignment[];
  leaves: LeaveRequest[];
  entries: RosterEntry[];
  conflicts: RosterConflict[];
  onCellClick: (employee: Employee, workDate: string, cellEntries: RosterEntry[]) => void;
}

export function EmployeeView({
  month,
  pods,
  employees,
  brands,
  processes,
  assignments,
  leaves,
  entries,
  conflicts,
  onCellClick,
}: EmployeeViewProps) {
  const [selectedEmpId, setSelectedEmpId] = useState<number>(employees[0]?.id ?? 0);
  const emp = employees.find((e) => e.id === selectedEmpId) ?? employees[0];
  const days = useMemo(() => getMonthDays(month), [month]);

  const podById = useMemo(() => new Map(pods.map((p) => [p.id, p])), [pods]);
  const brandById = useMemo(() => new Map(brands.map((b) => [b.id, b])), [brands]);
  const procById = useMemo(() => new Map(processes.map((p) => [p.id, p])), [processes]);

  const empEntriesByDate = useMemo(() => {
    const map = new Map<string, RosterEntry[]>();
    if (!emp) return map;
    for (const entry of entries) {
      if (entry.employee_id !== emp.id) continue;
      const list = map.get(entry.work_date) ?? [];
      list.push(entry);
      map.set(entry.work_date, list);
    }
    return map;
  }, [entries, emp]);

  const empConflictDates = useMemo(() => {
    const set = new Set<string>();
    if (!emp) return set;
    for (const c of conflicts) {
      if (c.employee_id === emp.id && !c.is_resolved) {
        set.add(c.work_date);
      }
    }
    return set;
  }, [conflicts, emp]);

  if (!emp) {
    return (
      <section className="panel-card">
        <div className="panel-header">No employees loaded.</div>
      </section>
    );
  }

  const empAssignments = assignments.filter((a) => a.employee_id === emp.id);
  const empLeaves = leaves.filter((l) => l.employee_id === emp.id);

  let workingDays = 0;
  let brandDays = 0;
  let offDays = 0;
  let leaveDays = 0;
  let holidayDays = 0;

  for (const d of days) {
    const list = empEntriesByDate.get(d.dateStr) ?? [];
    const primary = list[0];
    if (!primary) continue;
    if (primary.status === 'WORKING') {
      workingDays += 1;
      if (list.some((item) => item.brand_id !== null)) brandDays += 1;
    } else if (primary.status === 'WEEKLY_OFF') offDays += 1;
    else if (primary.status === 'PUBLIC_HOLIDAY') holidayDays += 1;
    else leaveDays += 1;
  }

  const utilPct = days.length ? ((brandDays / days.length) * 100).toFixed(1) : '0.0';

  return (
    <section className="panel-card">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">
            {emp.name} — {emp.role} (Pod {podById.get(emp.pod_id)?.name ?? ''})
          </h2>
          <p className="panel-subtitle">
            Weekly off: {formatWeekdayList(emp.weekly_off_days)} · Preferred off:{' '}
            {formatWeekdayList(emp.preferred_off_days)} · Max {emp.max_working_days_per_week}d/wk ·
            Brand utilization: <strong className="num">{utilPct}%</strong> ({brandDays}/{workingDays}{' '}
            work · {offDays} off · {leaveDays} leave · {holidayDays} holiday)
          </p>
        </div>

        <div className="toolbar-filters">
          <label htmlFor="employee-view-select">Employee</label>
          <select
            id="employee-view-select"
            className="field-control"
            value={emp.id}
            onChange={(e) => setSelectedEmpId(Number(e.target.value))}
          >
            {employees.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name} ({podById.get(item.pod_id)?.name ?? ''})
              </option>
            ))}
          </select>
        </div>
      </div>

      <div style={{ padding: '1.1rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <div className="split-grid">
          <div className="panel-card">
            <div className="panel-header">
              <h3 className="panel-title">Assigned brands and leaves</h3>
            </div>
            <div style={{ padding: '0.85rem 1rem', display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              {empAssignments.length === 0 ? (
                <p className="kpi-sub" style={{ margin: 0 }}>
                  {emp.is_pod_lead
                    ? 'Pod lead oversight across pod accounts.'
                    : 'Pod reserve / floater — eligible for automatic weekly-off relief and manual backup cover.'}
                </p>
              ) : (
                empAssignments.map((a) => (
                  <div
                    key={a.id}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      borderBlockEnd: '1px solid var(--border-subtle)',
                      paddingBlockEnd: '0.45rem',
                      fontSize: 'var(--text-sm)',
                    }}
                  >
                    <span>
                      <strong className="num">{brandById.get(a.brand_id)?.code}</strong>{' '}
                      {brandById.get(a.brand_id)?.name} — {procById.get(a.process_id)?.code}
                    </span>
                    <span className={`badge ${a.is_primary ? 'badge-ok' : 'badge-neutral'}`}>
                      {a.is_primary ? 'Primary' : 'Backup'}
                    </span>
                  </div>
                ))
              )}

              <h4 style={{ margin: '0.5rem 0 0.1rem', fontSize: 'var(--text-sm)', fontWeight: 700 }}>
                Leaves and comp-offs
              </h4>
              {empLeaves.length === 0 ? (
                <p className="kpi-sub" style={{ margin: 0 }}>
                  No leaves recorded.
                </p>
              ) : (
                empLeaves.map((l) => (
                  <div key={l.id} className="kpi-sub">
                    <strong className="num">
                      {l.start_date} to {l.end_date}
                    </strong>{' '}
                    · {l.leave_type} ({l.status}) {l.reason ? `— ${l.reason}` : ''}
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="calendar-grid-7">
            {days.map((d) => {
              const list = empEntriesByDate.get(d.dateStr) ?? [];
              const primary = list[0];
              const hasConflict = empConflictDates.has(d.dateStr);
              const isOverride = list.some((e) => e.is_manual_override);
              const brandsText = list
                .filter((e) => e.status === 'WORKING' && e.brand_id !== null)
                .map(
                  (e) =>
                    `${brandById.get(e.brand_id!)?.code ?? ''}/${procById.get(e.process_id ?? -1)?.code ?? ''}`,
                )
                .join(', ');

              const statusCls = !primary
                ? 'cell-off'
                : primary.status === 'WORKING'
                  ? 'cell-working'
                  : primary.status === 'WEEKLY_OFF'
                    ? 'cell-off'
                    : primary.status === 'PUBLIC_HOLIDAY'
                      ? 'cell-holiday'
                      : primary.status === 'COMP_OFF'
                        ? 'cell-compoff'
                        : 'cell-leave';

              return (
                <button
                  key={d.dateStr}
                  type="button"
                  className={`cal-day-box ${statusCls} ${hasConflict ? 'cell-conflict' : ''} ${
                    isOverride ? 'cell-override' : ''
                  }`}
                  onClick={() => onCellClick(emp, d.dateStr, list)}
                >
                  <div
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      inlineSize: '100%',
                      fontWeight: 700,
                      fontSize: 'var(--text-sm)',
                    }}
                  >
                    <span className="num">{String(d.dayNum).padStart(2, '0')}</span>
                    <span>{d.weekdayShort}</span>
                  </div>
                  <div className="num" style={{ fontSize: '0.75rem', fontWeight: 700 }}>
                    {primary
                      ? primary.status === 'WORKING'
                        ? brandsText || (emp.is_pod_lead ? 'Pod oversight' : 'Standby')
                        : statusLabel(primary.status)
                      : 'Unscheduled'}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
