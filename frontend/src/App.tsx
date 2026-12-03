import { useState } from 'react';
import { AdminWorkspace } from './components/admin/AdminWorkspace';
import { ConflictDrawer } from './components/drawers/ConflictDrawer';
import { KpiStrip } from './components/KpiStrip';
import { EntryEditModal, type EditTarget } from './components/modals/EntryEditModal';
import { ChangeSimulator } from './components/simulator/ChangeSimulator';
import { TopNav } from './components/TopNav';
import { BrandView } from './components/views/BrandView';
import { CompanyMatrixView } from './components/views/CompanyMatrixView';
import { EmployeeView } from './components/views/EmployeeView';
import { PodView } from './components/views/PodView';
import { ProcessView } from './components/views/ProcessView';
import { useRosterData } from './hooks/useRosterData';
import type {
  Employee,
  MainTab,
  RosterConflict,
  RosterEditImpactResponse,
  RosterEntry,
} from './types/roster';

export function App() {
  const [month, setMonth] = useState('2026-12');
  const [activeTab, setActiveTab] = useState<MainTab>('company');
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<EditTarget | null>(null);

  const {
    org,
    roster,
    loading,
    generating,
    banner,
    setBanner,
    loadAll,
    handleGenerate,
  } = useRosterData(month);

  const handleCellClick = (employee: Employee, workDate: string, cellEntries: RosterEntry[]) => {
    setEditTarget({ employee, workDate, cellEntries });
  };

  const handleAssignForSlot = (brandId: number, processId: number, workDate: string) => {
    const brand = org.brands.find((b) => b.id === brandId);
    const samePodReserve =
      org.employees.find(
        (e) =>
          e.is_active &&
          e.pod_id === brand?.pod_id &&
          !e.is_pod_lead &&
          (e.role.toLowerCase().includes('floater') || e.role.toLowerCase().includes('associate')),
      ) ?? org.employees.find((e) => e.is_active);
    if (!samePodReserve) return;

    const cellEntries = (roster?.entries ?? []).filter(
      (e) => e.employee_id === samePodReserve.id && e.work_date === workDate,
    );
    setEditTarget({
      employee: samePodReserve,
      workDate,
      cellEntries,
      prefillBrandId: brandId,
      prefillProcessId: processId,
      openInBackupMode: true,
    });
  };

  const handleSavedEdit = async (impact: RosterEditImpactResponse) => {
    await loadAll(month, false);
    setBanner({
      kind: 'ok',
      text: `Schedule updated. Resolved ${impact.resolved_conflicts} conflict(s); introduced ${impact.newly_introduced_conflicts.length} new conflict(s).`,
    });
  };

  const handleQuickInspectConflict = (conflict: RosterConflict) => {
    const isGap =
      conflict.severity === 'MANDATORY' &&
      conflict.brand_id !== null &&
      conflict.process_id !== null &&
      conflict.conflict_type !== 'WEEKLY_OFF_VIOLATION' &&
      conflict.conflict_type !== 'SHIFT_MISMATCH' &&
      conflict.conflict_type !== 'MAX_WORKING_DAYS_EXCEEDED' &&
      conflict.conflict_type !== 'LEAVE_CONFLICT';

    const emp =
      (conflict.employee_id ? org.employees.find((e) => e.id === conflict.employee_id) : undefined) ??
      org.employees[0];
    if (!emp) return;

    const cellEntries = (roster?.entries ?? []).filter(
      (e) => e.employee_id === emp.id && e.work_date === conflict.work_date,
    );
    setDrawerOpen(false);
    setEditTarget({
      employee: emp,
      workDate: conflict.work_date,
      cellEntries,
      prefillBrandId: conflict.brand_id ?? undefined,
      prefillProcessId: conflict.process_id ?? undefined,
      openInBackupMode: isGap,
    });
  };

  const entries = roster?.entries ?? [];
  const conflicts = roster?.conflicts ?? [];
  const coverage = roster?.coverage ?? [];

  return (
    <div className="app-shell">
      <TopNav
        month={month}
        onMonthChange={setMonth}
        activeTab={activeTab}
        onTabChange={setActiveTab}
        summary={roster?.summary ?? null}
        generating={generating}
        onGenerate={handleGenerate}
        onOpenConflicts={() => setDrawerOpen(true)}
      />

      <main className="main-content">
        {banner && (
          <div
            className={`toast-banner ${banner.kind === 'ok' ? 'toast-ok' : 'toast-err'}`}
            role={banner.kind === 'err' ? 'alert' : 'status'}
            aria-live="polite"
          >
            <span>{banner.text}</span>
            <button type="button" className="btn" onClick={() => setBanner(null)}>
              Dismiss
            </button>
          </div>
        )}

        <KpiStrip
          summary={roster?.summary ?? null}
          pods={org.pods}
          employees={org.employees}
          brands={org.brands}
        />

        {loading && !roster ? (
          <section className="panel-card" style={{ padding: '2rem', textAlign: 'center' }}>
            Loading operational roster data...
          </section>
        ) : (
          <>
            {activeTab === 'company' && (
              <CompanyMatrixView
                month={month}
                pods={org.pods}
                employees={org.employees}
                brands={org.brands}
                processes={org.processes}
                entries={entries}
                conflicts={conflicts}
                onCellClick={handleCellClick}
              />
            )}
            {activeTab === 'pod' && (
              <PodView
                month={month}
                pods={org.pods}
                employees={org.employees}
                brands={org.brands}
                entries={entries}
                coverage={coverage}
                conflicts={conflicts}
                onCellClick={handleCellClick}
              />
            )}
            {activeTab === 'brand' && (
              <BrandView
                month={month}
                pods={org.pods}
                brands={org.brands}
                processes={org.processes}
                rules={org.rules}
                assignments={org.assignments}
                employees={org.employees}
                coverage={coverage}
                conflicts={conflicts}
                onSlotClick={handleAssignForSlot}
              />
            )}
            {activeTab === 'process' && (
              <ProcessView
                month={month}
                processes={org.processes}
                brands={org.brands}
                coverage={coverage}
                onSlotClick={handleAssignForSlot}
              />
            )}
            {activeTab === 'employee' && (
              <EmployeeView
                month={month}
                pods={org.pods}
                employees={org.employees}
                brands={org.brands}
                processes={org.processes}
                assignments={org.assignments}
                leaves={org.leaves}
                entries={entries}
                conflicts={conflicts}
                onCellClick={handleCellClick}
              />
            )}
            {activeTab === 'simulator' && (
              <ChangeSimulator
                month={month}
                employees={org.employees}
                brands={org.brands}
                processes={org.processes}
                rules={org.rules}
                onApplied={() => loadAll(month, false)}
              />
            )}
            {activeTab === 'admin' && (
              <AdminWorkspace
                month={month}
                org={org}
                onRefresh={() => loadAll(month, false)}
              />
            )}
          </>
        )}
      </main>

      <ConflictDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        conflicts={conflicts}
        brands={org.brands}
        processes={org.processes}
        employees={org.employees}
        onQuickInspect={handleQuickInspectConflict}
      />

      <EntryEditModal
        open={Boolean(editTarget)}
        month={month}
        target={editTarget}
        employees={org.employees}
        brands={org.brands}
        processes={org.processes}
        onClose={() => setEditTarget(null)}
        onSaved={handleSavedEdit}
      />
    </div>
  );
}

export default App;
