import { useEffect, useRef, useState, type FormEvent } from 'react';
import { X } from 'lucide-react';
import type { OrgBundle } from '../../api/orgApi';
import { useDialogLightDismiss } from '../../utils/dialogLightDismiss';
import { AdminOpsFormFields } from './AdminOpsFormFields';
import { AdminOrgFormFields } from './AdminOrgFormFields';
import type { AdminEntityKind, FormDraft } from './adminTypes';

interface AdminEntityModalProps {
  open: boolean;
  kind: AdminEntityKind;
  editingId: number | null;
  initialDraft: FormDraft;
  org: OrgBundle;
  onClose: () => void;
  onSave: (draft: FormDraft) => Promise<void>;
}

const ORG_KINDS = new Set<AdminEntityKind>(['pods', 'employees', 'brands', 'processes']);

export function AdminEntityModal({
  open,
  kind,
  editingId,
  initialDraft,
  org,
  onClose,
  onSave,
}: AdminEntityModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [draft, setDraft] = useState<FormDraft>(initialDraft);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    else if (!open && dialog.open) dialog.close();
  }, [open]);

  useDialogLightDismiss(dialogRef, open, onClose);

  useEffect(() => {
    if (open) {
      setDraft(initialDraft);
      setError(null);
    }
  }, [open, initialDraft]);

  const handleField = (key: string, value: string | number | boolean | number[]) => {
    setDraft((prev) => ({ ...prev, [key]: value }));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await onSave(draft);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Save failed.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <dialog
      ref={dialogRef}
      className="modal-dialog"
      aria-labelledby="admin-modal-title"
      {...({ closedby: 'any' } as Record<string, string>)}
      onClose={onClose}
    >
      <div className="dialog-header">
        <h1 id="admin-modal-title" className="dialog-title">
          {editingId ? 'Edit' : 'Add'} {kind.slice(0, 1).toUpperCase() + kind.slice(1)}
        </h1>
        <button type="button" className="btn" aria-label="Close modal" autoFocus onClick={onClose}>
          <X size={16} aria-hidden="true" />
        </button>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="dialog-body">
          {ORG_KINDS.has(kind) ? (
            <AdminOrgFormFields
              kind={kind}
              draft={draft}
              onChange={handleField}
              pods={org.pods}
              employees={org.employees}
            />
          ) : (
            <AdminOpsFormFields
              kind={kind}
              draft={draft}
              onChange={handleField}
              employees={org.employees}
              brands={org.brands}
              processes={org.processes}
              isEdit={editingId !== null}
            />
          )}

          {error && (
            <div className="toast-banner toast-err" role="alert">
              {error}
            </div>
          )}
        </div>

        <div className="dialog-footer">
          <button type="button" className="btn" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? 'Saving...' : 'Save changes'}
          </button>
        </div>
      </form>
    </dialog>
  );
}
