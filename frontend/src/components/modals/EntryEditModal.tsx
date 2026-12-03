import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import { Trash2, X } from 'lucide-react';
import { rosterApi } from '../../api/rosterApi';
import type {
  BackupCandidate,
  Brand,
  Employee,
  ProcessItem,
  RosterEditImpactResponse,
  RosterEntry,
  RosterStatus,
} from '../../types/roster';
import { useDialogLightDismiss } from '../../utils/dialogLightDismiss';

export interface EditTarget {
  employee: Employee;
  workDate: string;
  cellEntries: RosterEntry[];
  prefillBrandId?: number;
  prefillProcessId?: number;
  openInBackupMode?: boolean;
}

interface EntryEditModalProps {
  open: boolean;
  month: string;
  target: EditTarget | null;
  employees: Employee[];
  brands: Brand[];
  processes: ProcessItem[];
  onClose: () => void;
  onSaved: (impact: RosterEditImpactResponse) => void;
}

const STATUS_OPTIONS: RosterStatus[] = [
  'WORKING',
  'WEEKLY_OFF',
  'PUBLIC_HOLIDAY',
  'PLANNED_LEAVE',
  'COMP_OFF',
];

export function EntryEditModal({
  open,
  month,
  target,
  employees,
  brands,
  processes,
  onClose,
  onSaved,
}: EntryEditModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [selectedEntryId, setSelectedEntryId] = useState<number | null>(null);
  const [targetEmpId, setTargetEmpId] = useState<number>(0);
  const [status, setStatus] = useState<RosterStatus>('WORKING');
  const [brandId, setBrandId] = useState<string>('');
  const [processId, setProcessId] = useState<string>('');
  const [notes, setNotes] = useState<string>('');
  const [mode, setMode] = useState<'edit' | 'backup'>('edit');
  const [saving, setSaving] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [impact, setImpact] = useState<RosterEditImpactResponse | null>(null);
  const [backups, setBackups] = useState<BackupCandidate[]>([]);

  const employee = target?.employee ?? null;
  const workDate = target?.workDate ?? '';
  const cellEntries = target?.cellEntries ?? [];

  const brandById = useMemo(() => new Map(brands.map((b) => [b.id, b])), [brands]);
  const procById = useMemo(() => new Map(processes.map((p) => [p.id, p])), [processes]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    else if (!open && dialog.open) dialog.close();
  }, [open]);

  useDialogLightDismiss(dialogRef, open, onClose);

  useEffect(() => {
    if (!open || !target) return;
    const primary = target.cellEntries[0];
    if (target.openInBackupMode) {
      setMode('backup');
      setSelectedEntryId(null);
      setTargetEmpId(target.employee.id);
      setStatus('WORKING');
      setBrandId(target.prefillBrandId ? String(target.prefillBrandId) : '');
      setProcessId(target.prefillProcessId ? String(target.prefillProcessId) : '');
      setNotes('Backup coverage assignment');
    } else if (primary) {
      setMode('edit');
      setSelectedEntryId(primary.id);
      setTargetEmpId(target.employee.id);
      setStatus(primary.status);
      setBrandId(primary.brand_id ? String(primary.brand_id) : '');
      setProcessId(primary.process_id ? String(primary.process_id) : '');
      setNotes(primary.notes ?? '');
    } else {
      setMode('backup');
      setSelectedEntryId(null);
      setTargetEmpId(target.employee.id);
      setStatus('WORKING');
      setBrandId('');
      setProcessId('');
      setNotes('');
    }
    setError(null);
    setImpact(null);
  }, [open, target]);

  useEffect(() => {
    if (!open || status !== 'WORKING' || !brandId || !processId || !workDate) {
      setBackups([]);
      return;
    }
    let cancelled = false;
    rosterApi
      .getBackups(workDate, Number(brandId), Number(processId))
      .then((list) => {
        if (!cancelled) {
          setBackups(list);
          if (target?.openInBackupMode && list.length > 0) {
            setTargetEmpId(list[0].employee_id);
          }
        }
      })
      .catch(() => {
        if (!cancelled) setBackups([]);
      });
    return () => {
      cancelled = true;
    };
  }, [open, status, brandId, processId, workDate, target]);

  const selectEntryForEdit = (entry: RosterEntry) => {
    setMode('edit');
    setSelectedEntryId(entry.id);
    setTargetEmpId(entry.employee_id);
    setStatus(entry.status);
    setBrandId(entry.brand_id ? String(entry.brand_id) : '');
    setProcessId(entry.process_id ? String(entry.process_id) : '');
    setNotes(entry.notes ?? '');
    setError(null);
  };

  const handleDeleteEntry = async (entryId: number) => {
    setDeletingId(entryId);
    setError(null);
    try {
      const res = await rosterApi.deleteEntry(entryId);
      setImpact(res);
      onSaved(res);
      if (cellEntries.length <= 1) {
        onClose();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete schedule entry.');
    } finally {
      setDeletingId(null);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!employee) return;
    setSaving(true);
    setError(null);
    try {
      const bId = status === 'WORKING' && brandId ? Number(brandId) : null;
      const pId = status === 'WORKING' && processId ? Number(processId) : null;
      const res =
        mode === 'edit' && selectedEntryId
          ? await rosterApi.updateEntry(selectedEntryId, {
              status,
              brand_id: bId,
              process_id: pId,
              is_manual_override: true,
              notes: notes || null,
            })
          : await rosterApi.createEntry({
              roster_month: month,
              work_date: workDate,
              employee_id: targetEmpId || employee.id,
              status,
              brand_id: bId,
              process_id: pId,
              is_manual_override: true,
              notes: notes || null,
            });
      setImpact(res);
      onSaved(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update schedule entry.');
    } finally {
      setSaving(false);
    }
  };

  const activeEntry = cellEntries.find((item) => item.id === selectedEntryId) ?? cellEntries[0];

  return (
    <dialog
      ref={dialogRef}
      className="modal-dialog"
      aria-labelledby="entry-edit-title"
      {...({ closedby: 'any' } as Record<string, string>)}
      onClose={onClose}
    >
      <div className="dialog-header">
        <div>
          <h1 id="entry-edit-title" className="dialog-title">
            Schedule edit and impact validation
          </h1>
          <span className="kpi-sub num">
            {target?.openInBackupMode
              ? `Assigning backup cover · ${workDate}`
              : `${employee?.name ?? ''} · ${workDate}`}
          </span>
        </div>
        <button type="button" className="btn" aria-label="Close edit modal" onClick={onClose}>
          <X size={16} aria-hidden="true" />
        </button>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="dialog-body">
          {cellEntries.length > 0 && !target?.openInBackupMode && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
              <span className="kpi-sub" style={{ fontWeight: 600 }}>
                Entries on {workDate} ({cellEntries.length})
              </span>
              {cellEntries.map((entry) => {
                const b = entry.brand_id ? brandById.get(entry.brand_id) : null;
                const p = entry.process_id ? procById.get(entry.process_id) : null;
                const isSelected = mode === 'edit' && activeEntry?.id === entry.id;
                return (
                  <div
                    key={entry.id}
                    className={`day-entry-row ${isSelected ? 'selected' : ''}`}
                  >
                    <div style={{ fontSize: 'var(--text-sm)' }}>
                      <strong className="num">
                        {b && p ? `${b.code} · ${p.code}` : entry.status}
                      </strong>{' '}
                      <span style={{ color: 'var(--text-secondary)' }}>
                        ({entry.status}
                        {entry.is_manual_override ? ', Manual override' : ''})
                      </span>
                      {entry.notes && (
                        <div style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>
                          {entry.notes}
                        </div>
                      )}
                    </div>
                    <div style={{ display: 'flex', gap: '0.35rem' }}>
                      <button
                        type="button"
                        className="btn"
                        onClick={() => selectEntryForEdit(entry)}
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger"
                        disabled={deletingId === entry.id}
                        aria-label={`Delete entry ${b?.code ?? entry.status}`}
                        onClick={() => handleDeleteEntry(entry.id)}
                      >
                        <Trash2 size={14} aria-hidden="true" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <div className="segmented-control" role="group" aria-label="Edit mode">
            {cellEntries.length > 0 && (
              <button
                type="button"
                className="segmented-option"
                aria-pressed={mode === 'edit'}
                onClick={() => {
                  if (activeEntry) selectEntryForEdit(activeEntry);
                  else setMode('edit');
                }}
              >
                Edit selected row
              </button>
            )}
            <button
              type="button"
              className="segmented-option"
              aria-pressed={mode === 'backup'}
              onClick={() => {
                setMode('backup');
                setStatus('WORKING');
              }}
            >
              Add shift / backup staff
            </button>
          </div>

          <div className="form-grid">
            {mode === 'backup' && (
              <div className="form-field">
                <label htmlFor="edit-emp-select">Employee / Backup</label>
                <select
                  id="edit-emp-select"
                  className="field-control"
                  value={targetEmpId}
                  onChange={(e) => setTargetEmpId(Number(e.target.value))}
                >
                  {employees
                    .filter((emp) => emp.is_active)
                    .map((emp) => (
                      <option key={emp.id} value={emp.id}>
                        {emp.name} ({emp.role})
                      </option>
                    ))}
                </select>
              </div>
            )}

            <div className="form-field">
              <label htmlFor="edit-status-select">Shift status</label>
              <select
                id="edit-status-select"
                className="field-control"
                autoFocus
                value={status}
                onChange={(e) => setStatus(e.target.value as RosterStatus)}
              >
                {STATUS_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>

            {status === 'WORKING' && (
              <>
                <div className="form-field">
                  <label htmlFor="edit-brand-select">Brand</label>
                  <select
                    id="edit-brand-select"
                    className="field-control"
                    required
                    value={brandId}
                    onChange={(e) => setBrandId(e.target.value)}
                  >
                    <option value="">Select brand...</option>
                    {brands.map((b) => (
                      <option key={b.id} value={String(b.id)}>
                        {b.code} — {b.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-field">
                  <label htmlFor="edit-proc-select">Process</label>
                  <select
                    id="edit-proc-select"
                    className="field-control"
                    required
                    value={processId}
                    onChange={(e) => setProcessId(e.target.value)}
                  >
                    <option value="">Select process...</option>
                    {processes.map((p) => (
                      <option key={p.id} value={String(p.id)}>
                        {p.code} — {p.name}
                      </option>
                    ))}
                  </select>
                </div>
              </>
            )}
          </div>

          {mode === 'edit' && status !== 'WORKING' && cellEntries.length > 1 && (
            <div className="toast-banner toast-err" role="note">
              Setting status to {status} converts all {cellEntries.length} shifts on {workDate} for{' '}
              {employee?.name} so working and non-working statuses never conflict.
            </div>
          )}

          <div className="form-field">
            <label htmlFor="edit-notes-input">Operational notes</label>
            <input
              id="edit-notes-input"
              type="text"
              className="field-control"
              placeholder="Reason for override or backup coverage..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>

          {backups.length > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
              <span className="kpi-sub" style={{ fontWeight: 600 }}>
                Ranked backup suggestions (click to select):
              </span>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
                {backups.map((b) => (
                  <button
                    key={b.employee_id}
                    type="button"
                    className={`subtab-btn ${
                      mode === 'backup' && targetEmpId === b.employee_id ? 'active' : ''
                    }`}
                    onClick={() => {
                      setMode('backup');
                      setStatus('WORKING');
                      setTargetEmpId(b.employee_id);
                    }}
                  >
                    {b.employee_name} ({b.pod_name}) · {b.reason}
                  </button>
                ))}
              </div>
            </div>
          )}

          {error && (
            <div className="toast-banner toast-err" role="alert">
              {error}
            </div>
          )}

          {impact && (
            <div className="conflict-card" role="status" aria-live="polite">
              <strong>Coverage validation result</strong>
              <span className="kpi-sub">
                Resolved: <strong className="num">{impact.resolved_conflicts}</strong> · Newly
                introduced: <strong className="num">{impact.newly_introduced_conflicts.length}</strong>
              </span>
              {impact.newly_introduced_conflicts.map((c) => (
                <div key={c.id} className="badge badge-mandatory">
                  {c.severity}: {c.message}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="dialog-footer">
          <button type="button" className="btn" onClick={onClose}>
            Close
          </button>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? 'Validating...' : 'Save and validate impact'}
          </button>
        </div>
      </form>
    </dialog>
  );
}
