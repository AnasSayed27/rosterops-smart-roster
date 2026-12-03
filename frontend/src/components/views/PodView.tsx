import { useMemo, useState } from 'react';
import type {
  Brand,
  CoverageCell,
  Employee,
  Pod,
  RosterConflict,
  RosterEntry,
} from '../../types/roster';
import { getMonthDays, statusShortCode } from '../../utils/dateUtils';

interface PodViewProps {
  month: string;
  pods: Pod[];
  employees: Employee[];
  brands: Brand[];
  entries: RosterEntry[];
  coverage: CoverageCell[];
  conflicts: RosterConflict[];
  onCellClick: (employee: Employee, workDate: string, cellEntries: RosterEntry[]) => void;
}

export function PodView({
  month,
  pods,
  employees,
  brands,
  entries,
  coverage,
  conflicts,
  onCellClick,
}: PodViewProps) {
  const [selectedPodId, setSelectedPodId] = useState<number>(pods[0]?.id ?? 0);
  const activePod = pods.find((p) => p.id === selectedPodId) ?? pods[0];
  const days = useMemo(() => getMonthDays(month), [month]);

  const podEmployees = useMemo(
    () => employees.filter((e) => e.pod_id === activePod?.id && e.is_active),
    [employees, activePod],
  );
  const podBrands = useMemo(
    () => brands.filter((b) => b.pod_id === activePod?.id && b.is_active),
    [brands, activePod],
  );
  const podBrandIds = useMemo(() => new Set(podBrands.map((b) => b.id)), [podBrands]);
  const brandById = useMemo(() => new Map(brands.map((b) => [b.id, b])), [brands]);

  const dailyHealth = useMemo(() => {
    const map = new Map<string, { met: number; total: number; gaps: number }>();
    for (const cell of coverage) {
      if (!podBrandIds.has(cell.brand_id) || !cell.is_operating_day) continue;
      const prev = map.get(cell.work_date) ?? { met: 0, total: 0, gaps: 0 };
      prev.total += 1;
      if (cell.assigned_staff >= cell.required_staff) prev.met += 1;
      else prev.gaps += 1;
      map.set(cell.work_date, prev);
    }
    return map;
  }, [coverage, podBrandIds]);

  const podConflicts = conflicts.filter(
    (c) => !c.is_resolved && (c.brand_id ? podBrandIds.has(c.brand_id) : false),
  );

  const conflictEmpDateSet = useMemo(() => {
    const set = new Set<string>();
    for (const c of conflicts) {
      if (c.employee_id && !c.is_resolved) {
        set.add(`${c.employee_id}:${c.work_date}`);
      }
    }
    return set;
  }, [conflicts]);

  const entryMap = useMemo(() => {
    const map = new Map<string, RosterEntry[]>();
    for (const e of entries) {
      const k = `${e.employee_id}:${e.work_date}`;
      const arr = map.get(k) ?? [];
      arr.push(e);
      map.set(k, arr);
    }
    return map;
  }, [entries]);

  const totalSlots = Array.from(dailyHealth.values()).reduce((s, d) => s + d.total, 0);
  const metSlots = Array.from(dailyHealth.values()).reduce((s, d) => s + d.met, 0);
  const podHealthPct = totalSlots ? ((metSlots / totalSlots) * 100).toFixed(1) : '100.0';

  if (!activePod) {
    return (
      <section className="panel-card">
        <div className="panel-header">No pods configured.</div>
      </section>
    );
  }

  return (
    <section className="panel-card">
      <div className="panel-header">
        <div>
          <h2 id="pod-view-title" className="panel-title">
            Pod {activePod.name} — Lead: {activePod.lead_name ?? 'Unassigned'}
          </h2>
          <p className="panel-subtitle">
            {activePod.description} · SLA health: <strong className="num">{podHealthPct}%</strong> ·{' '}
            {podBrands.length} brands · {podEmployees.length} staff · {podConflicts.length} open
            conflicts
          </p>
        </div>

        <div className="toolbar-filters">
          <div className="segmented-control" role="group" aria-label="Select pod">
            {pods.map((pod) => (
              <button
                key={pod.id}
                type="button"
                className="segmented-option"
                aria-pressed={pod.id === activePod.id}
                onClick={() => setSelectedPodId(pod.id)}
              >
                {pod.name}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div
        className="matrix-scroll"
        tabIndex={0}
        role="region"
        aria-labelledby="pod-view-title"
      >
        <table className="roster-table">
          <caption>Daily pod coverage summary and employee assignments</caption>
          <thead>
            <tr>
              <th scope="col" className="sticky-col">
                Pod member / Daily SLA
              </th>
              {days.map((d) => (
                <th
                  key={d.dateStr}
                  scope="col"
                  className={`day-col-head ${d.isSunday ? 'day-col-sunday' : ''}`}
                >
                  <div className="num">{String(d.dayNum).padStart(2, '0')}</div>
                  <div>{d.weekdayShort}</div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr className="pod-group-row">
              <th scope="row" className="sticky-col">
                Daily brand-process SLA
              </th>
              {days.map((d) => {
                const h = dailyHealth.get(d.dateStr);
                const hasGap = (h?.gaps ?? 0) > 0;
                return (
                  <td key={d.dateStr} style={{ textAlign: 'center' }}>
                    <span className={`badge num ${hasGap ? 'badge-mandatory' : 'badge-ok'}`}>
                      {h ? `${h.met}/${h.total}` : '—'}
                    </span>
                  </td>
                );
              })}
            </tr>

            {podEmployees.map((emp) => (
              <tr key={emp.id}>
                <th scope="row" className="sticky-col">
                  <div className="emp-meta-cell">
                    <span className="emp-name-line">
                      {emp.name}
                      {emp.is_pod_lead ? ' · Pod Lead' : ''}
                    </span>
                    <span className="emp-sub-line">{emp.role}</span>
                  </div>
                </th>
                {days.map((d) => {
                  const list = entryMap.get(`${emp.id}:${d.dateStr}`) ?? [];
                  const primary = list[0];
                  const hasConflict = conflictEmpDateSet.has(`${emp.id}:${d.dateStr}`);
                  const isOverride = list.some((e) => e.is_manual_override);
                  let cls = 'cell-off';
                  let text = '—';
                  if (primary) {
                    if (primary.status === 'WORKING') {
                      cls = 'cell-working';
                      text =
                        Array.from(
                          new Set(
                            list
                              .map((e) => (e.brand_id ? brandById.get(e.brand_id)?.code : null))
                              .filter(Boolean),
                          ),
                        ).join('+') || (emp.is_pod_lead ? 'LEAD' : 'STBY');
                    } else {
                      text = statusShortCode(primary.status);
                      cls =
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
                    <td key={d.dateStr}>
                      <button
                        type="button"
                        className={`cell-btn ${cls} ${isOverride ? 'cell-override' : ''} ${
                          hasConflict ? 'cell-conflict' : ''
                        }`}
                        aria-label={`${emp.name} on ${d.dateStr}: ${text}`}
                        onClick={() => onCellClick(emp, d.dateStr, list)}
                      >
                        <span className="num">{text}</span>
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
