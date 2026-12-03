import { Fragment, useMemo, useState } from 'react';
import type {
  Brand,
  Employee,
  Pod,
  ProcessItem,
  RosterConflict,
  RosterEntry,
} from '../../types/roster';
import { formatWeekdayList, getMonthDays, statusShortCode } from '../../utils/dateUtils';

interface CompanyMatrixViewProps {
  month: string;
  pods: Pod[];
  employees: Employee[];
  brands: Brand[];
  processes: ProcessItem[];
  entries: RosterEntry[];
  conflicts: RosterConflict[];
  onCellClick: (employee: Employee, workDate: string, cellEntries: RosterEntry[]) => void;
}

type MatrixQuickFilter = 'ALL' | 'CONFLICTS' | 'LEADS' | 'RESERVES';

export function CompanyMatrixView({
  month,
  pods,
  employees,
  brands,
  processes,
  entries,
  conflicts,
  onCellClick,
}: CompanyMatrixViewProps) {
  const [podFilter, setPodFilter] = useState<string>('ALL');
  const [quickFilter, setQuickFilter] = useState<MatrixQuickFilter>('ALL');
  const [searchTerm, setSearchTerm] = useState('');

  const days = useMemo(() => getMonthDays(month), [month]);
  const brandById = useMemo(() => new Map(brands.map((b) => [b.id, b])), [brands]);
  const procById = useMemo(() => new Map(processes.map((p) => [p.id, p])), [processes]);

  const entryMap = useMemo(() => {
    const map = new Map<string, RosterEntry[]>();
    for (const entry of entries) {
      const key = `${entry.employee_id}:${entry.work_date}`;
      const list = map.get(key) ?? [];
      list.push(entry);
      map.set(key, list);
    }
    return map;
  }, [entries]);

  const conflictEmpDateSet = useMemo(() => {
    const set = new Set<string>();
    for (const c of conflicts) {
      if (c.employee_id && !c.is_resolved) {
        set.add(`${c.employee_id}:${c.work_date}`);
      }
    }
    return set;
  }, [conflicts]);

  const conflictEmpIds = useMemo(() => {
    const set = new Set<number>();
    for (const c of conflicts) {
      if (c.employee_id && !c.is_resolved) {
        set.add(c.employee_id);
      }
    }
    return set;
  }, [conflicts]);

  const visiblePods = pods.filter((p) => podFilter === 'ALL' || String(p.id) === podFilter);

  return (
    <section className="panel-card">
      <div className="panel-header">
        <div>
          <h2 id="company-matrix-title" className="panel-title">
            Company-wide monthly roster (<span className="num" style={{ whiteSpace: 'nowrap' }}>{month}</span>)
          </h2>
          <p className="panel-subtitle">
            Click any schedule cell to edit multi-process shifts, assign backup coverage, or log an override.
          </p>
        </div>

        <div className="toolbar-filters">
          <div className="segmented-control" role="group" aria-label="Quick employee filter">
            {(
              [
                ['ALL', 'All staff'],
                ['CONFLICTS', 'Has conflicts'],
                ['LEADS', 'Pod leads'],
                ['RESERVES', 'Floaters & associates'],
              ] as [MatrixQuickFilter, string][]
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                className="segmented-option"
                aria-pressed={quickFilter === key}
                onClick={() => setQuickFilter(key)}
              >
                {label}
              </button>
            ))}
          </div>

          <label htmlFor="company-pod-filter">Pod</label>
          <select
            id="company-pod-filter"
            className="field-control"
            value={podFilter}
            onChange={(e) => setPodFilter(e.target.value)}
          >
            <option value="ALL">All pods ({pods.length})</option>
            {pods.map((pod) => (
              <option key={pod.id} value={String(pod.id)}>
                {pod.name}
              </option>
            ))}
          </select>

          <search>
            <label htmlFor="company-emp-search" style={{ marginInlineEnd: '0.4rem' }}>
              Find
            </label>
            <input
              id="company-emp-search"
              type="search"
              className="field-control"
              placeholder="Employee name or role..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </search>
        </div>
      </div>

      <div
        className="matrix-scroll"
        tabIndex={0}
        role="region"
        aria-labelledby="company-matrix-title"
      >
        <table className="roster-table">
          <caption>Monthly employee schedule grouped by operational pod</caption>
          <thead>
            <tr>
              <th scope="col" className="sticky-col">
                Pod / Employee
              </th>
              {days.map((day) => (
                <th
                  key={day.dateStr}
                  scope="col"
                  className={`day-col-head ${day.isSunday ? 'day-col-sunday' : ''}`}
                >
                  <div className="num">{String(day.dayNum).padStart(2, '0')}</div>
                  <div>{day.weekdayShort}</div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visiblePods.map((pod) => {
              const q = searchTerm.trim().toLowerCase();
              const podEmployees = employees.filter((e) => {
                if (e.pod_id !== pod.id || !e.is_active) return false;
                if (
                  q &&
                  !e.name.toLowerCase().includes(q) &&
                  !e.role.toLowerCase().includes(q)
                ) {
                  return false;
                }
                if (quickFilter === 'CONFLICTS' && !conflictEmpIds.has(e.id)) return false;
                if (quickFilter === 'LEADS' && !e.is_pod_lead) return false;
                if (
                  quickFilter === 'RESERVES' &&
                  !e.role.toLowerCase().includes('floater') &&
                  !e.role.toLowerCase().includes('associate')
                ) {
                  return false;
                }
                return true;
              });
              if (!podEmployees.length) return null;

              return (
                <Fragment key={pod.id}>
                  <tr className="pod-group-row">
                    <td colSpan={days.length + 1}>
                      Pod {pod.name} — Lead: {pod.lead_name ?? 'Unassigned'} (
                      <span className="num">{podEmployees.length}</span> staff)
                    </td>
                  </tr>
                  {podEmployees.map((emp) => (
                    <tr key={emp.id}>
                      <th scope="row" className="sticky-col">
                        <div className="emp-meta-cell">
                          <span className="emp-name-line">
                            {emp.name}
                            {emp.is_pod_lead ? ' · Pod Lead' : ''}
                          </span>
                          <span className="emp-sub-line">
                            {emp.role} · Off: {formatWeekdayList(emp.weekly_off_days)}
                          </span>
                        </div>
                      </th>
                      {days.map((day) => {
                        const cellEntries = entryMap.get(`${emp.id}:${day.dateStr}`) ?? [];
                        const hasConflict = conflictEmpDateSet.has(`${emp.id}:${day.dateStr}`);
                        const primary = cellEntries[0];
                        const isOverride = cellEntries.some((e) => e.is_manual_override);

                        let cellClass = 'cell-off';
                        let label = '—';
                        let sub = '';

                        if (primary) {
                          if (primary.status === 'WORKING') {
                            cellClass = 'cell-working';
                            const brandCodes = Array.from(
                              new Set(
                                cellEntries
                                  .map((e) => (e.brand_id ? brandById.get(e.brand_id)?.code : null))
                                  .filter(Boolean),
                              ),
                            );
                            const procCodes = Array.from(
                              new Set(
                                cellEntries
                                  .map((e) => (e.process_id ? procById.get(e.process_id)?.code : null))
                                  .filter(Boolean),
                              ),
                            );
                            label = brandCodes.join('+') || (emp.is_pod_lead ? 'LEAD' : 'STBY');
                            sub = procCodes.join('/');
                          } else {
                            label = statusShortCode(primary.status);
                            cellClass =
                              primary.status === 'WEEKLY_OFF'
                                ? 'cell-off'
                                : primary.status === 'PUBLIC_HOLIDAY'
                                  ? 'cell-holiday'
                                  : primary.status === 'COMP_OFF'
                                    ? 'cell-compoff'
                                    : 'cell-leave';
                          }
                        }

                        return (
                          <td key={day.dateStr}>
                            <button
                              type="button"
                              className={`cell-btn ${cellClass} ${isOverride ? 'cell-override' : ''} ${
                                hasConflict ? 'cell-conflict' : ''
                              }`}
                              aria-label={`${emp.name} on ${day.dateStr}: ${label} ${sub}`}
                              onClick={() => onCellClick(emp, day.dateStr, cellEntries)}
                            >
                              <span className="num">{label}</span>
                              {sub && <span className="cell-subtext num">{sub}</span>}
                            </button>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="legend-bar">
        <span className="legend-item">
          <span className="legend-swatch" style={{ background: 'var(--ok-bg)' }} /> Working / Relief
        </span>
        <span className="legend-item">
          <span className="legend-swatch" style={{ background: 'var(--off-bg)' }} /> Weekly off
        </span>
        <span className="legend-item">
          <span className="legend-swatch" style={{ background: 'var(--holiday-bg)' }} /> Public holiday
        </span>
        <span className="legend-item">
          <span className="legend-swatch" style={{ background: 'var(--leave-bg)' }} /> Planned leave
        </span>
        <span className="legend-item">
          <span className="legend-swatch" style={{ background: 'var(--warn-bg)' }} /> Comp-off
        </span>
        <span className="legend-item">
          <span
            className="legend-swatch"
            style={{ background: '#fff', boxShadow: 'inset 0 0 0 2px #dc2626' }}
          />{' '}
          Conflict / Blue dot = Manual override
        </span>
      </div>
    </section>
  );
}
