import { useState } from 'react';
import { Plus } from 'lucide-react';
import { orgApi, type OrgBundle } from '../../api/orgApi';
import type { LeaveStatus } from '../../types/roster';
import { AdminEntityModal } from './AdminEntityModal';
import { AdminEntityTable } from './AdminEntityTable';
import {
  buildEntityDefaultDraft,
  deleteAdminEntity,
  saveAdminEntity,
} from './adminSaveHelper';
import { ADMIN_TABS, type AdminEntityKind, type FormDraft } from './adminTypes';

interface AdminWorkspaceProps {
  month: string;
  org: OrgBundle;
  onRefresh: () => Promise<void>;
}

export function AdminWorkspace({ month, org, onRefresh }: AdminWorkspaceProps) {
  const [activeTab, setActiveTab] = useState<AdminEntityKind>('employees');
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [draft, setDraft] = useState<FormDraft>({});
  const [error, setError] = useState<string | null>(null);

  const openNew = () => {
    setEditingId(null);
    setDraft(buildEntityDefaultDraft(activeTab, month, org));
    setModalOpen(true);
  };

  const openEdit = (id: number, initial: FormDraft) => {
    setEditingId(id);
    setDraft(initial);
    setModalOpen(true);
  };

  const handleSave = async (nextDraft: FormDraft) => {
    await saveAdminEntity(activeTab, editingId, nextDraft, org);
    await onRefresh();
  };

  const handleDelete = async (id: number) => {
    setError(null);
    try {
      await deleteAdminEntity(activeTab, id);
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed.');
    }
  };

  const handleLeaveDecision = async (leaveId: number, status: LeaveStatus) => {
    setError(null);
    try {
      await orgApi.updateLeave(leaveId, { status });
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Leave update failed.');
    }
  };

  return (
    <section className="panel-card">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">System configuration and master data</h2>
          <p className="panel-subtitle">
            Add or update pods, staff, brand rules, assignments, leaves, and holidays with automatic conflict reconciliation.
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={openNew}>
          <Plus size={15} aria-hidden="true" />
          Add record
        </button>
      </div>

      <div className="subtabs-row">
        <div className="segmented-control" role="group" aria-label="Configuration entity type" style={{ flexWrap: 'wrap' }}>
          {ADMIN_TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              className="segmented-option"
              aria-pressed={activeTab === tab.id}
              onClick={() => {
                setActiveTab(tab.id);
                setError(null);
              }}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="toast-banner toast-err" role="alert" style={{ margin: '0.75rem 1.15rem 0' }}>
          {error}
        </div>
      )}

      <AdminEntityTable
        activeTab={activeTab}
        org={org}
        onEdit={openEdit}
        onDelete={handleDelete}
        onLeaveDecision={handleLeaveDecision}
      />

      <AdminEntityModal
        open={modalOpen}
        kind={activeTab}
        editingId={editingId}
        initialDraft={draft}
        org={org}
        onClose={() => setModalOpen(false)}
        onSave={handleSave}
      />
    </section>
  );
}
