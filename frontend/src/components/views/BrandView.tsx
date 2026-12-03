import { useMemo, useState } from 'react';
import type {
  Assignment,
  Brand,
  BrandProcessRule,
  CoverageCell,
  Employee,
  Pod,
  ProcessItem,
  RosterConflict,
} from '../../types/roster';
import { formatCalendarType, getMonthDays } from '../../utils/dateUtils';

interface BrandViewProps {
  month: string;
  pods: Pod[];
  brands: Brand[];
  processes: ProcessItem[];
  rules: BrandProcessRule[];
  assignments: Assignment[];
  employees: Employee[];
  coverage: CoverageCell[];
  conflicts: RosterConflict[];
  onSlotClick: (brandId: number, processId: number, workDate: string) => void;
}

export function BrandView({
  month,
  pods,
  brands,
  processes,
  rules,
  assignments,
  employees,
  coverage,
  conflicts,
  onSlotClick,
}: BrandViewProps) {
  const [podFilter, setPodFilter] = useState<string>('ALL');
  const [brandFilter, setBrandFilter] = useState<string>('ALL');
  const days = useMemo(() => getMonthDays(month), [month]);

  const podById = useMemo(() => new Map(pods.map((p) => [p.id, p])), [pods]);
  const procById = useMemo(() => new Map(processes.map((p) => [p.id, p])), [processes]);
  const empById = useMemo(() => new Map(employees.map((e) => [e.id, e])), [employees]);

  const covMap = useMemo(() => {
    const map = new Map<string, CoverageCell>();
    for (const c of coverage) {
      map.set(`${c.brand_id}:${c.process_id}:${c.work_date}`, c);
    }
    return map;
  }, [coverage]);

  const openMandatoryByRule = useMemo(() => {
    const map = new Map<string, number>();
    for (const c of conflicts) {
      if (!c.is_resolved && c.severity === 'MANDATORY' && c.brand_id && c.process_id) {
        const k = `${c.brand_id}:${c.process_id}`;
        map.set(k, (map.get(k) ?? 0) + 1);
      }
    }
    return map;
  }, [conflicts]);

  const filteredBrands = brands.filter(
    (b) =>
      b.is_active &&
      (podFilter === 'ALL' || String(b.pod_id) === podFilter) &&
      (brandFilter === 'ALL' || String(b.id) === brandFilter),
  );

  return (
    <section className="panel-card">
      <div className="panel-header">
        <div>
          <h2 id="brand-view-title" className="panel-title">
            Brand-wise operating calendar and coverage (<span className="num">{month}</span>)
          </h2>
          <p className="panel-subtitle">
            Click any operating day cell to assign backup coverage or adjust process staffing.
          </p>
        </div>

        <div className="toolbar-filters">
          <label htmlFor="brand-pod-filter">Pod</label>
          <select
            id="brand-pod-filter"
            className="field-control"
            value={podFilter}
            onChange={(e) => {
              setPodFilter(e.target.value);
              setBrandFilter('ALL');
            }}
          >
            <option value="ALL">All pods</option>
            {pods.map((p) => (
              <option key={p.id} value={String(p.id)}>
                {p.name}
              </option>
            ))}
          </select>

          <label htmlFor="brand-select-filter">Brand</label>
          <select
            id="brand-select-filter"
            className="field-control"
            value={brandFilter}
            onChange={(e) => setBrandFilter(e.target.value)}
          >
            <option value="ALL">All brands ({brands.length})</option>
            {brands.map((b) => (
              <option key={b.id} value={String(b.id)}>
                {b.code} — {b.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div
        className="matrix-scroll"
        tabIndex={0}
        role="region"
        aria-labelledby="brand-view-title"
      >
        <table className="roster-table">
          <caption>Brand process rules, assigned staff, and daily headcount status</caption>
          <thead>
            <tr>
              <th scope="col" className="sticky-col">
                Brand · Process · Calendar · Staff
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
            {filteredBrands.map((brand) => {
              const brandRules = rules.filter((r) => r.brand_id === brand.id);
              const podName = podById.get(brand.pod_id)?.name ?? '';

              return brandRules.map((rule) => {
                const proc = procById.get(rule.process_id);
                const staffNames = assignments
                  .filter((a) => a.brand_id === brand.id && a.process_id === rule.process_id)
                  .map((a) => {
                    const emp = empById.get(a.employee_id);
                    return emp ? `${emp.name.split(' ')[0]}${a.is_primary ? '' : '*'}` : '';
                  })
                  .filter(Boolean);
                const gapCount = openMandatoryByRule.get(`${brand.id}:${rule.process_id}`) ?? 0;

                return (
                  <tr key={rule.id}>
                    <th scope="row" className="sticky-col">
                      <div className="emp-meta-cell">
                        <span className="emp-name-line">
                          <span className="num">{brand.code}</span> · {proc?.code ?? rule.process_id}{' '}
                          ({podName})
                          {gapCount > 0 && (
                            <span className="badge badge-mandatory num">{gapCount} gap(s)</span>
                          )}
                        </span>
                        <span className="emp-sub-line">
                          {formatCalendarType(rule.calendar_type)} · Min {rule.min_staff} ·{' '}
                          {staffNames.join(', ') || 'Unassigned'}
                        </span>
                      </div>
                    </th>
                    {days.map((d) => {
                      const cell = covMap.get(`${brand.id}:${rule.process_id}:${d.dateStr}`);
                      if (!cell || !cell.is_operating_day) {
                        return (
                          <td key={d.dateStr} style={{ textAlign: 'center' }}>
                            <span className="badge badge-neutral num">Off</span>
                          </td>
                        );
                      }
                      const isMet = cell.assigned_staff >= cell.required_staff;
                      const assignedNames =
                        cell.assigned_employee_ids
                          .map((id) => empById.get(id)?.name ?? String(id))
                          .join(', ') || 'No staff assigned';
                      return (
                        <td key={d.dateStr} style={{ textAlign: 'center' }}>
                          <button
                            type="button"
                            className={`cell-btn ${isMet ? 'cell-working' : 'cell-gap'}`}
                            title={`${brand.code} ${proc?.code ?? ''} on ${d.dateStr}: ${assignedNames}`}
                            aria-label={`${brand.name} ${proc?.code ?? ''} on ${d.dateStr}: ${cell.assigned_staff} of ${cell.required_staff} staff (${assignedNames})`}
                            onClick={() => onSlotClick(brand.id, rule.process_id, d.dateStr)}
                          >
                            <span className="num">
                              {cell.assigned_staff}/{cell.required_staff}
                            </span>
                          </button>
                        </td>
                      );
                    })}
                  </tr>
                );
              });
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
