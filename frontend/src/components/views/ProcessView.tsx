import { useMemo, useState } from 'react';
import type { Brand, CoverageCell, ProcessItem } from '../../types/roster';
import { getMonthDays } from '../../utils/dateUtils';

interface ProcessViewProps {
  month: string;
  processes: ProcessItem[];
  brands: Brand[];
  coverage: CoverageCell[];
  onSlotClick: (brandId: number, processId: number, workDate: string) => void;
}

export function ProcessView({
  month,
  processes,
  brands,
  coverage,
  onSlotClick,
}: ProcessViewProps) {
  const [selectedProcessId, setSelectedProcessId] = useState<number>(processes[0]?.id ?? 0);
  const activeProcess = processes.find((p) => p.id === selectedProcessId) ?? processes[0];
  const days = useMemo(() => getMonthDays(month), [month]);
  const brandById = useMemo(() => new Map(brands.map((b) => [b.id, b])), [brands]);

  const procCoverage = useMemo(() => {
    if (!activeProcess) return [];
    return coverage.filter((c) => c.process_id === activeProcess.id);
  }, [coverage, activeProcess]);

  const brandRows = useMemo(() => {
    const ids = Array.from(new Set(procCoverage.map((c) => c.brand_id)));
    return ids
      .map((id) => brandById.get(id))
      .filter((b): b is Brand => Boolean(b))
      .sort((a, b) => a.code.localeCompare(b.code));
  }, [procCoverage, brandById]);

  const covMap = useMemo(() => {
    const map = new Map<string, CoverageCell>();
    for (const c of procCoverage) {
      map.set(`${c.brand_id}:${c.work_date}`, c);
    }
    return map;
  }, [procCoverage]);

  if (!activeProcess) {
    return (
      <section className="panel-card">
        <div className="panel-header">No processes found.</div>
      </section>
    );
  }

  return (
    <section className="panel-card">
      <div className="panel-header">
        <div>
          <h2 id="process-view-title" className="panel-title">
            Process-wise staffing: {activeProcess.name} ({activeProcess.code})
          </h2>
          <p className="panel-subtitle">
            {activeProcess.description ?? 'Daily staffing across active brand lines'} · Click any
            brand slot to assign backup cover.
          </p>
        </div>

        <div className="segmented-control" role="group" aria-label="Select process">
          {processes.map((proc) => (
            <button
              key={proc.id}
              type="button"
              className="segmented-option"
              aria-pressed={proc.id === activeProcess.id}
              onClick={() => setSelectedProcessId(proc.id)}
            >
              {proc.code}
            </button>
          ))}
        </div>
      </div>

      <div
        className="matrix-scroll"
        tabIndex={0}
        role="region"
        aria-labelledby="process-view-title"
      >
        <table className="roster-table">
          <caption>Daily process staffing across brands</caption>
          <thead>
            <tr>
              <th scope="col" className="sticky-col">
                Brand ({brandRows.length})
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
                Daily {activeProcess.code} total (assigned / required)
              </th>
              {days.map((d) => {
                let req = 0;
                let assigned = 0;
                for (const b of brandRows) {
                  const c = covMap.get(`${b.id}:${d.dateStr}`);
                  if (c && c.is_operating_day) {
                    req += c.required_staff;
                    assigned += c.assigned_staff;
                  }
                }
                const short = assigned < req;
                return (
                  <td key={d.dateStr} style={{ textAlign: 'center' }}>
                    <span className={`badge num ${short ? 'badge-mandatory' : 'badge-ok'}`}>
                      {assigned}/{req}
                    </span>
                  </td>
                );
              })}
            </tr>

            {brandRows.map((brand) => (
              <tr key={brand.id}>
                <th scope="row" className="sticky-col">
                  <div className="emp-meta-cell">
                    <span className="emp-name-line">
                      <span className="num">{brand.code}</span> · {brand.name}
                    </span>
                    <span className="emp-sub-line">Tier: {brand.tier}</span>
                  </div>
                </th>
                {days.map((d) => {
                  const c = covMap.get(`${brand.id}:${d.dateStr}`);
                  if (!c || !c.is_operating_day) {
                    return (
                      <td key={d.dateStr} style={{ textAlign: 'center' }}>
                        <span className="badge badge-neutral num">—</span>
                      </td>
                    );
                  }
                  const met = c.assigned_staff >= c.required_staff;
                  return (
                    <td key={d.dateStr} style={{ textAlign: 'center' }}>
                      <button
                        type="button"
                        className={`cell-btn ${met ? 'cell-working' : 'cell-gap'}`}
                        aria-label={`${brand.name} ${activeProcess.code} on ${d.dateStr}: ${c.assigned_staff} of ${c.required_staff}`}
                        onClick={() => onSlotClick(brand.id, activeProcess.id, d.dateStr)}
                      >
                        <span className="num">
                          {c.assigned_staff}/{c.required_staff}
                        </span>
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
