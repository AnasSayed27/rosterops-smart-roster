import type { Brand, Employee, Pod, RosterSummary } from '../types/roster';

interface KpiStripProps {
  summary: RosterSummary | null;
  pods: Pod[];
  employees: Employee[];
  brands: Brand[];
}

export function KpiStrip({ summary, pods, employees, brands }: KpiStripProps) {
  const activeEmployees = employees.filter((e) => e.is_active).length;
  const activeBrands = brands.filter((b) => b.is_active).length;
  const coveragePct = summary ? `${summary.coverage_rate.toFixed(1)}%` : '--';

  return (
    <section className="kpi-strip" aria-label="Operational summary metrics">
      <article className="kpi-card">
        <span className="kpi-label">Brand coverage rate</span>
        <strong className="kpi-value num">{coveragePct}</strong>
        <span className="kpi-sub">Operating brand-process slots met</span>
      </article>

      <article className="kpi-card">
        <span className="kpi-label">Mandatory blockers</span>
        <strong
          className="kpi-value num"
          style={{
            color: (summary?.mandatory_conflicts ?? 0) > 0 ? 'var(--danger-text)' : 'var(--ok-text)',
          }}
        >
          {summary?.mandatory_conflicts ?? 0}
        </strong>
        <span className="kpi-sub">Unstaffed SLA or constraint alerts</span>
      </article>

      <article className="kpi-card">
        <span className="kpi-label">Preference overrides</span>
        <strong
          className="kpi-value num"
          style={{
            color: (summary?.preference_conflicts ?? 0) > 0 ? 'var(--warn-text)' : 'var(--text-primary)',
          }}
        >
          {summary?.preference_conflicts ?? 0}
        </strong>
        <span className="kpi-sub">Preferred off-days overridden for coverage</span>
      </article>

      <article className="kpi-card">
        <span className="kpi-label">Assigned brand shifts</span>
        <strong className="kpi-value num">{summary?.working_entries ?? 0}</strong>
        <span className="kpi-sub">
          Across {summary?.total_entries ?? 0} daily roster records
        </span>
      </article>

      <article className="kpi-card">
        <span className="kpi-label">Active footprint</span>
        <strong className="kpi-value num">
          {activeEmployees} staff · {activeBrands} brands
        </strong>
        <span className="kpi-sub">Organized across {pods.length} operational pods</span>
      </article>
    </section>
  );
}
