import { useEffect, useMemo, useRef, useState } from 'react';
import { X } from 'lucide-react';
import type {
  Brand,
  ConflictSeverity,
  Employee,
  ProcessItem,
  RosterConflict,
} from '../../types/roster';
import { useDialogLightDismiss } from '../../utils/dialogLightDismiss';

interface ConflictDrawerProps {
  open: boolean;
  onClose: () => void;
  conflicts: RosterConflict[];
  brands: Brand[];
  processes: ProcessItem[];
  employees: Employee[];
  onQuickInspect: (conflict: RosterConflict) => void;
}

export function ConflictDrawer({
  open,
  onClose,
  conflicts,
  brands,
  processes,
  employees,
  onQuickInspect,
}: ConflictDrawerProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [filter, setFilter] = useState<'ALL' | ConflictSeverity>('ALL');

  const brandById = useMemo(() => new Map(brands.map((b) => [b.id, b])), [brands]);
  const procById = useMemo(() => new Map(processes.map((p) => [p.id, p])), [processes]);
  const empById = useMemo(() => new Map(employees.map((e) => [e.id, e])), [employees]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  useDialogLightDismiss(dialogRef, open, onClose);

  const openConflicts = conflicts.filter((c) => !c.is_resolved);
  const visible = openConflicts.filter((c) => filter === 'ALL' || c.severity === filter);
  const mandatoryCount = openConflicts.filter((c) => c.severity === 'MANDATORY').length;
  const prefCount = openConflicts.filter((c) => c.severity === 'PREFERENCE').length;

  return (
    <dialog
      ref={dialogRef}
      className="drawer-dialog"
      aria-labelledby="conflict-drawer-title"
      {...({ closedby: 'any' } as Record<string, string>)}
      onClose={onClose}
    >
      <div className="dialog-header">
        <div>
          <h1 id="conflict-drawer-title" className="dialog-title">
            Conflicts and validation (<span className="num">{openConflicts.length}</span>)
          </h1>
          <span className="kpi-sub">
            {mandatoryCount} mandatory blockers · {prefCount} preference overrides
          </span>
        </div>
        <button
          type="button"
          className="btn"
          aria-label="Close conflict drawer"
          autoFocus
          onClick={onClose}
        >
          <X size={16} aria-hidden="true" />
        </button>
      </div>

      <div className="subtabs-row">
        <div className="segmented-control" role="group" aria-label="Filter conflict severity">
          <button
            type="button"
            className="segmented-option"
            aria-pressed={filter === 'ALL'}
            onClick={() => setFilter('ALL')}
          >
            All ({openConflicts.length})
          </button>
          <button
            type="button"
            className="segmented-option"
            aria-pressed={filter === 'MANDATORY'}
            onClick={() => setFilter('MANDATORY')}
          >
            Mandatory ({mandatoryCount})
          </button>
          <button
            type="button"
            className="segmented-option"
            aria-pressed={filter === 'PREFERENCE'}
            onClick={() => setFilter('PREFERENCE')}
          >
            Preference ({prefCount})
          </button>
        </div>
      </div>

      <div className="dialog-body">
        {visible.length === 0 ? (
          <p className="kpi-sub">No active conflicts match the selected filter.</p>
        ) : (
          visible.map((conflict) => {
            const brand = conflict.brand_id ? brandById.get(conflict.brand_id) : undefined;
            const proc = conflict.process_id ? procById.get(conflict.process_id) : undefined;
            const emp = conflict.employee_id ? empById.get(conflict.employee_id) : undefined;
            return (
              <article
                key={conflict.id}
                className={`conflict-card ${
                  conflict.severity === 'MANDATORY' ? 'mandatory' : 'preference'
                }`}
              >
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    gap: '0.5rem',
                  }}
                >
                  <span
                    className={`badge ${
                      conflict.severity === 'MANDATORY' ? 'badge-mandatory' : 'badge-preference'
                    }`}
                  >
                    {conflict.severity} · {conflict.conflict_type}
                  </span>
                  <span className="num kpi-sub">{conflict.work_date}</span>
                </div>

                <div style={{ fontWeight: 600, fontSize: 'var(--text-body)' }}>
                  {brand ? `${brand.code} (${brand.name})` : 'Roster'}{' '}
                  {proc ? `· ${proc.code}` : ''} {emp ? `· ${emp.name}` : ''}
                </div>

                <p style={{ margin: 0, fontSize: 'var(--text-sm)', color: 'var(--text-secondary)' }}>
                  {conflict.message}
                </p>

                {conflict.suggested_resolution && (
                  <p
                    style={{
                      margin: 0,
                      fontSize: 'var(--text-sm)',
                      padding: '0.5rem 0.65rem',
                      borderRadius: '6px',
                      background: 'var(--bg-subtle)',
                      border: '1px solid var(--border-subtle)',
                    }}
                  >
                    <strong>Resolution:</strong> {conflict.suggested_resolution}
                  </p>
                )}

                <div>
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => onQuickInspect(conflict)}
                  >
                    {conflict.severity === 'MANDATORY' ? 'Assign backup / resolve' : 'Inspect day'}
                  </button>
                </div>
              </article>
            );
          })
        )}
      </div>
    </dialog>
  );
}
