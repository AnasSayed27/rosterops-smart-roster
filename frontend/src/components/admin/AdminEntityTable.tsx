import { Check, Pencil, Trash2, X } from 'lucide-react';
import type { OrgBundle } from '../../api/orgApi';
import type { LeaveStatus } from '../../types/roster';
import { formatCalendarType, formatWeekdayList } from '../../utils/dateUtils';
import type { AdminEntityKind, FormDraft } from './adminTypes';

interface AdminEntityTableProps {
  activeTab: AdminEntityKind;
  org: OrgBundle;
  onEdit: (id: number, initial: FormDraft) => void;
  onDelete: (id: number) => void;
  onLeaveDecision?: (leaveId: number, status: LeaveStatus) => void;
}

export function AdminEntityTable({
  activeTab,
  org,
  onEdit,
  onDelete,
  onLeaveDecision,
}: AdminEntityTableProps) {
  const podById = new Map(org.pods.map((p) => [p.id, p]));
  const empById = new Map(org.employees.map((e) => [e.id, e]));
  const brandById = new Map(org.brands.map((b) => [b.id, b]));
  const procById = new Map(org.processes.map((p) => [p.id, p]));

  const actions = (id: number, label: string, initial: FormDraft) => (
    <td style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
      <button type="button" className="btn" aria-label={`Edit ${label}`} onClick={() => onEdit(id, initial)}>
        <Pencil size={14} aria-hidden="true" />
      </button>
      <button type="button" className="btn btn-danger" aria-label={`Delete ${label}`} onClick={() => onDelete(id)}>
        <Trash2 size={14} aria-hidden="true" />
      </button>
    </td>
  );

  return (
    <div className="matrix-scroll" style={{ maxBlockSize: '60dvh' }} tabIndex={0} role="region" aria-label="Configuration records">
      <table className="simple-table">
        <thead>
          {activeTab === 'employees' && <tr><th>Name</th><th>Pod</th><th>Role</th><th>Weekly off</th><th>Preferred off</th><th>Shift</th><th>Actions</th></tr>}
          {activeTab === 'pods' && <tr><th>Name</th><th>Pod lead</th><th>Description</th><th>Actions</th></tr>}
          {activeTab === 'brands' && <tr><th>Code</th><th>Name</th><th>Pod</th><th>Tier</th><th>Actions</th></tr>}
          {activeTab === 'processes' && <tr><th>Code</th><th>Name</th><th>Description</th><th>Actions</th></tr>}
          {activeTab === 'rules' && <tr><th>Brand</th><th>Process</th><th>Calendar</th><th>Min staff</th><th>Shift</th><th>Priority</th><th>Actions</th></tr>}
          {activeTab === 'assignments' && <tr><th>Employee</th><th>Brand</th><th>Process</th><th>Type</th><th>Actions</th></tr>}
          {activeTab === 'leaves' && <tr><th>Employee</th><th>Dates</th><th>Type</th><th>Status</th><th>Reason</th><th>Actions</th></tr>}
          {activeTab === 'holidays' && <tr><th>Date</th><th>Name</th><th>Scope</th><th>Actions</th></tr>}
        </thead>
        <tbody>
          {activeTab === 'employees' && org.employees.map((e) => (
            <tr key={e.id}>
              <td>
                <strong>{e.name}</strong>
                {e.is_pod_lead ? ' · Pod Lead' : ''}
                <div className="kpi-sub">{e.email}</div>
              </td>
              <td>{podById.get(e.pod_id)?.name}</td>
              <td>{e.role}</td>
              <td className="num">{formatWeekdayList(e.weekly_off_days)}</td>
              <td className="num">{formatWeekdayList(e.preferred_off_days)}</td>
              <td className="num">{e.shift_type}</td>
              {actions(e.id, e.name, { ...e })}
            </tr>
          ))}
          {activeTab === 'pods' && org.pods.map((p) => (
            <tr key={p.id}>
              <td><strong>{p.name}</strong></td>
              <td>{p.lead_name ?? '—'}</td>
              <td>{p.description ?? '—'}</td>
              {actions(p.id, p.name, { name: p.name, lead_employee_id: p.lead_employee_id ?? '', description: p.description ?? '' })}
            </tr>
          ))}
          {activeTab === 'brands' && org.brands.map((b) => (
            <tr key={b.id}>
              <td className="num"><strong>{b.code}</strong></td>
              <td>{b.name}</td>
              <td>{podById.get(b.pod_id)?.name}</td>
              <td>{b.tier}</td>
              {actions(b.id, b.code, { name: b.name, code: b.code, pod_id: b.pod_id, tier: b.tier })}
            </tr>
          ))}
          {activeTab === 'processes' && org.processes.map((p) => (
            <tr key={p.id}>
              <td className="num"><strong>{p.code}</strong></td>
              <td>{p.name}</td>
              <td>{p.description ?? '—'}</td>
              {actions(p.id, p.code, { name: p.name, code: p.code, description: p.description ?? '' })}
            </tr>
          ))}
          {activeTab === 'rules' && org.rules.map((r) => (
            <tr key={r.id}>
              <td className="num"><strong>{brandById.get(r.brand_id)?.code}</strong></td>
              <td className="num">{procById.get(r.process_id)?.code}</td>
              <td>{formatCalendarType(r.calendar_type)}</td>
              <td className="num">{r.min_staff}</td>
              <td className="num">{r.shift_type}</td>
              <td className="num">{r.priority}</td>
              {actions(r.id, `rule ${r.id}`, {
                brand_id: r.brand_id,
                process_id: r.process_id,
                calendar_type: r.calendar_type,
                custom_working_days: r.custom_working_days,
                min_staff: r.min_staff,
                priority: r.priority,
                shift_type: r.shift_type,
              })}
            </tr>
          ))}
          {activeTab === 'assignments' && org.assignments.map((a) => (
            <tr key={a.id}>
              <td>{empById.get(a.employee_id)?.name}</td>
              <td className="num">{brandById.get(a.brand_id)?.code}</td>
              <td className="num">{procById.get(a.process_id)?.code}</td>
              <td>{a.is_primary ? 'Primary' : 'Backup'}</td>
              {actions(a.id, `assignment ${a.id}`, { employee_id: a.employee_id, brand_id: a.brand_id, process_id: a.process_id, is_primary: a.is_primary })}
            </tr>
          ))}
          {activeTab === 'leaves' && org.leaves.map((l) => (
            <tr key={l.id}>
              <td>{empById.get(l.employee_id)?.name}</td>
              <td className="num">{l.start_date} to {l.end_date}</td>
              <td>{l.leave_type}</td>
              <td>
                <span className={`badge ${l.status === 'APPROVED' ? 'badge-ok' : l.status === 'PENDING' ? 'badge-preference' : 'badge-mandatory'}`}>
                  {l.status}
                </span>
              </td>
              <td>{l.reason ?? '—'}</td>
              <td style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                {l.status === 'PENDING' && onLeaveDecision && (
                  <>
                    <button
                      type="button"
                      className="btn btn-primary"
                      aria-label={`Approve leave ${l.id}`}
                      onClick={() => onLeaveDecision(l.id, 'APPROVED')}
                    >
                      <Check size={14} aria-hidden="true" /> Approve
                    </button>
                    <button
                      type="button"
                      className="btn"
                      aria-label={`Reject leave ${l.id}`}
                      onClick={() => onLeaveDecision(l.id, 'REJECTED')}
                    >
                      <X size={14} aria-hidden="true" />
                    </button>
                  </>
                )}
                <button
                  type="button"
                  className="btn"
                  aria-label={`Edit leave ${l.id}`}
                  onClick={() => onEdit(l.id, { employee_id: l.employee_id, start_date: l.start_date, end_date: l.end_date, leave_type: l.leave_type, status: l.status, reason: l.reason ?? '' })}
                >
                  <Pencil size={14} aria-hidden="true" />
                </button>
                <button
                  type="button"
                  className="btn btn-danger"
                  aria-label={`Delete leave ${l.id}`}
                  onClick={() => onDelete(l.id)}
                >
                  <Trash2 size={14} aria-hidden="true" />
                </button>
              </td>
            </tr>
          ))}
          {activeTab === 'holidays' && org.holidays.map((h) => (
            <tr key={h.id}>
              <td className="num">{h.holiday_date}</td>
              <td><strong>{h.name}</strong></td>
              <td>{h.is_national ? 'National' : 'Regional'}</td>
              {actions(h.id, h.name, { holiday_date: h.holiday_date, name: h.name, is_national: h.is_national })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
