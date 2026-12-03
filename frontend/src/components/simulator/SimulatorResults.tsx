import type { SimulateChangeResponse } from '../../types/roster';

interface SimulatorResultsProps {
  result: SimulateChangeResponse | null;
}

export function SimulatorResults({ result }: SimulatorResultsProps) {
  return (
    <section className="panel-card">
      <div className="panel-header">
        <h2 className="panel-title">Cascading brand impact and backup preview</h2>
        {result && (
          <div style={{ display: 'flex', gap: '0.45rem' }}>
            <span className="badge badge-neutral num">Days: {result.affected_days}</span>
            <span className="badge badge-mandatory num">New gaps: {result.new_gap_count}</span>
            <span className="badge badge-ok num">Absorbed: {result.absorbed_count}</span>
          </div>
        )}
      </div>

      <div style={{ padding: '1rem 1.15rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        {!result ? (
          <p className="kpi-sub">
            Select an absence or rule change scenario on the left and run simulation to inspect
            cascading brand gaps and eligible pod backup specialists without altering the live roster.
          </p>
        ) : result.impacts.length === 0 ? (
          <div className="toast-banner toast-ok">
            No coverage gaps or operating rule impacts detected for this change.
          </div>
        ) : (
          result.impacts.map((item, idx) => (
            <article
              key={`${item.work_date}-${item.brand_id}-${item.process_id}-${idx}`}
              className={`conflict-card ${item.absorbed_by_team ? 'preference' : 'mandatory'}`}
            >
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: '0.5rem',
                }}
              >
                <strong>
                  <span className="num">{item.brand_code}</span> ({item.brand_name}) ·{' '}
                  {item.process_code}
                </strong>
                <span
                  className={`badge num ${
                    item.absorbed_by_team ? 'badge-ok' : 'badge-mandatory'
                  }`}
                >
                  {item.work_date} · {item.simulated_staff}/{item.required_staff} (was{' '}
                  {item.previous_staff})
                </span>
              </div>

              <p style={{ margin: 0, fontSize: 'var(--text-sm)', color: 'var(--text-secondary)' }}>
                {item.message}
              </p>

              {item.backup_candidates.length > 0 && (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
                  {item.backup_candidates.map((cand) => (
                    <span key={cand.employee_id} className="badge badge-neutral">
                      {cand.employee_name} ({cand.pod_name}) — {cand.reason}
                    </span>
                  ))}
                </div>
              )}
            </article>
          ))
        )}
      </div>
    </section>
  );
}
