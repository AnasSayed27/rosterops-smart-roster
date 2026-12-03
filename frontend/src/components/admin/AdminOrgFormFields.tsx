import type { Employee, Pod } from '../../types/roster';
import type { AdminEntityKind, FormDraft } from './adminTypes';

interface AdminOrgFormFieldsProps {
  kind: AdminEntityKind;
  draft: FormDraft;
  onChange: (key: string, value: string | number | boolean | number[]) => void;
  pods: Pod[];
  employees: Employee[];
}

const WEEKDAYS = [
  { idx: 0, label: 'Mon' },
  { idx: 1, label: 'Tue' },
  { idx: 2, label: 'Wed' },
  { idx: 3, label: 'Thu' },
  { idx: 4, label: 'Fri' },
  { idx: 5, label: 'Sat' },
  { idx: 6, label: 'Sun' },
];

export function AdminOrgFormFields({
  kind,
  draft,
  onChange,
  pods,
  employees,
}: AdminOrgFormFieldsProps) {
  const toggleWeekday = (field: 'weekly_off_days' | 'preferred_off_days', dayIdx: number) => {
    const current = Array.isArray(draft[field]) ? (draft[field] as number[]) : [];
    const next = current.includes(dayIdx)
      ? current.filter((d) => d !== dayIdx)
      : [...current, dayIdx].sort((a, b) => a - b);
    onChange(field, next);
  };

  if (kind === 'pods') {
    return (
      <div className="form-grid">
        <div className="form-field">
          <label htmlFor="f-pod-name">Pod name</label>
          <input
            id="f-pod-name"
            className="field-control"
            required
            value={String(draft.name ?? '')}
            onChange={(e) => onChange('name', e.target.value)}
          />
        </div>
        <div className="form-field">
          <label htmlFor="f-pod-lead">Pod lead</label>
          <select
            id="f-pod-lead"
            className="field-control"
            value={String(draft.lead_employee_id ?? '')}
            onChange={(e) => onChange('lead_employee_id', e.target.value)}
          >
            <option value="">Unassigned</option>
            {employees.map((emp) => (
              <option key={emp.id} value={String(emp.id)}>
                {emp.name}
              </option>
            ))}
          </select>
        </div>
        <div className="form-field" style={{ gridColumn: '1 / -1' }}>
          <label htmlFor="f-pod-desc">Description</label>
          <input
            id="f-pod-desc"
            className="field-control"
            value={String(draft.description ?? '')}
            onChange={(e) => onChange('description', e.target.value)}
          />
        </div>
      </div>
    );
  }

  if (kind === 'employees') {
    const weeklyOffs = Array.isArray(draft.weekly_off_days) ? (draft.weekly_off_days as number[]) : [6];
    const prefOffs = Array.isArray(draft.preferred_off_days) ? (draft.preferred_off_days as number[]) : [];

    return (
      <div className="form-grid">
        <div className="form-field">
          <label htmlFor="f-emp-name">Full name</label>
          <input
            id="f-emp-name"
            className="field-control"
            required
            value={String(draft.name ?? '')}
            onChange={(e) => onChange('name', e.target.value)}
          />
        </div>
        <div className="form-field">
          <label htmlFor="f-emp-email">Email</label>
          <input
            id="f-emp-email"
            type="email"
            className="field-control"
            required
            value={String(draft.email ?? '')}
            onChange={(e) => onChange('email', e.target.value)}
          />
        </div>
        <div className="form-field">
          <label htmlFor="f-emp-role">Role</label>
          <input
            id="f-emp-role"
            className="field-control"
            required
            value={String(draft.role ?? '')}
            onChange={(e) => onChange('role', e.target.value)}
          />
        </div>
        <div className="form-field">
          <label htmlFor="f-emp-pod">Pod</label>
          <select
            id="f-emp-pod"
            className="field-control"
            required
            value={String(draft.pod_id ?? '')}
            onChange={(e) => onChange('pod_id', Number(e.target.value))}
          >
            {pods.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>
        <div className="form-field">
          <label htmlFor="f-emp-max">Max days / week</label>
          <input
            id="f-emp-max"
            type="number"
            min={1}
            max={7}
            className="field-control num"
            value={Number(draft.max_working_days_per_week ?? 6)}
            onChange={(e) => onChange('max_working_days_per_week', Number(e.target.value))}
          />
        </div>
        <div className="form-field">
          <label htmlFor="f-emp-shift">Shift type</label>
          <input
            id="f-emp-shift"
            className="field-control"
            value={String(draft.shift_type ?? 'DAY')}
            onChange={(e) => onChange('shift_type', e.target.value.toUpperCase())}
          />
        </div>

        <div className="form-field" style={{ gridColumn: '1 / -1' }}>
          <fieldset className="weekday-fieldset">
            <legend>Mandatory weekly off days</legend>
            <div className="weekday-checks">
              {WEEKDAYS.map((d) => (
                <label key={d.idx} className="weekday-check-item">
                  <input
                    type="checkbox"
                    checked={weeklyOffs.includes(d.idx)}
                    onChange={() => toggleWeekday('weekly_off_days', d.idx)}
                  />
                  {d.label}
                </label>
              ))}
            </div>
          </fieldset>
        </div>

        <div className="form-field" style={{ gridColumn: '1 / -1' }}>
          <fieldset className="weekday-fieldset">
            <legend>Preferred off days (soft constraint)</legend>
            <div className="weekday-checks">
              {WEEKDAYS.map((d) => (
                <label key={d.idx} className="weekday-check-item">
                  <input
                    type="checkbox"
                    checked={prefOffs.includes(d.idx)}
                    onChange={() => toggleWeekday('preferred_off_days', d.idx)}
                  />
                  {d.label}
                </label>
              ))}
            </div>
          </fieldset>
        </div>

        <div className="form-field" style={{ gridColumn: '1 / -1' }}>
          <label htmlFor="f-emp-lead" className="weekday-check-item" style={{ inlineSize: 'fit-content' }}>
            <input
              id="f-emp-lead"
              type="checkbox"
              checked={Boolean(draft.is_pod_lead)}
              onChange={(e) => onChange('is_pod_lead', e.target.checked)}
            />
            Pod Lead
          </label>
        </div>
      </div>
    );
  }

  if (kind === 'brands') {
    return (
      <div className="form-grid">
        <div className="form-field">
          <label htmlFor="f-brand-name">Brand name</label>
          <input
            id="f-brand-name"
            className="field-control"
            required
            value={String(draft.name ?? '')}
            onChange={(e) => onChange('name', e.target.value)}
          />
        </div>
        <div className="form-field">
          <label htmlFor="f-brand-code">Code</label>
          <input
            id="f-brand-code"
            className="field-control num"
            required
            value={String(draft.code ?? '')}
            onChange={(e) => onChange('code', e.target.value.toUpperCase())}
          />
        </div>
        <div className="form-field">
          <label htmlFor="f-brand-pod">Pod</label>
          <select
            id="f-brand-pod"
            className="field-control"
            value={String(draft.pod_id ?? '')}
            onChange={(e) => onChange('pod_id', Number(e.target.value))}
          >
            {pods.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>
        <div className="form-field">
          <label htmlFor="f-brand-tier">Tier</label>
          <select
            id="f-brand-tier"
            className="field-control"
            value={String(draft.tier ?? 'STANDARD')}
            onChange={(e) => onChange('tier', e.target.value)}
          >
            <option value="ENTERPRISE">ENTERPRISE</option>
            <option value="GROWTH">GROWTH</option>
            <option value="STANDARD">STANDARD</option>
          </select>
        </div>
      </div>
    );
  }

  return (
    <div className="form-grid">
      <div className="form-field">
        <label htmlFor="f-proc-name">Process name</label>
        <input
          id="f-proc-name"
          className="field-control"
          required
          value={String(draft.name ?? '')}
          onChange={(e) => onChange('name', e.target.value)}
        />
      </div>
      <div className="form-field">
        <label htmlFor="f-proc-code">Code</label>
        <input
          id="f-proc-code"
          className="field-control num"
          required
          value={String(draft.code ?? '')}
          onChange={(e) => onChange('code', e.target.value.toUpperCase())}
        />
      </div>
      <div className="form-field" style={{ gridColumn: '1 / -1' }}>
        <label htmlFor="f-proc-desc">Description</label>
        <input
          id="f-proc-desc"
          className="field-control"
          value={String(draft.description ?? '')}
          onChange={(e) => onChange('description', e.target.value)}
        />
      </div>
    </div>
  );
}
