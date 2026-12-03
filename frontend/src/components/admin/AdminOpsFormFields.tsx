import type { Brand, Employee, ProcessItem } from '../../types/roster';
import type { AdminEntityKind, FormDraft } from './adminTypes';

interface AdminOpsFormFieldsProps {
  kind: AdminEntityKind;
  draft: FormDraft;
  onChange: (key: string, value: string | number | boolean | number[]) => void;
  employees: Employee[];
  brands: Brand[];
  processes: ProcessItem[];
  isEdit: boolean;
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

export function AdminOpsFormFields({
  kind,
  draft,
  onChange,
  employees,
  brands,
  processes,
  isEdit,
}: AdminOpsFormFieldsProps) {
  if (kind === 'rules') {
    const customDays = Array.isArray(draft.custom_working_days)
      ? (draft.custom_working_days as number[])
      : [];
    const toggleCustomDay = (dayIdx: number) => {
      const next = customDays.includes(dayIdx)
        ? customDays.filter((d) => d !== dayIdx)
        : [...customDays, dayIdx].sort((a, b) => a - b);
      onChange('custom_working_days', next);
    };

    return (
      <div className="form-grid">
        {!isEdit && (
          <>
            <div className="form-field">
              <label htmlFor="f-rule-brand">Brand</label>
              <select
                id="f-rule-brand"
                className="field-control"
                value={String(draft.brand_id ?? '')}
                onChange={(e) => onChange('brand_id', Number(e.target.value))}
              >
                {brands.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.code} — {b.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label htmlFor="f-rule-proc">Process</label>
              <select
                id="f-rule-proc"
                className="field-control"
                value={String(draft.process_id ?? '')}
                onChange={(e) => onChange('process_id', Number(e.target.value))}
              >
                {processes.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.code} — {p.name}
                  </option>
                ))}
              </select>
            </div>
          </>
        )}
        <div className="form-field">
          <label htmlFor="f-rule-cal">Calendar type</label>
          <select
            id="f-rule-cal"
            className="field-control"
            value={String(draft.calendar_type ?? 'NO_SUNDAYS_OR_HOLIDAYS')}
            onChange={(e) => onChange('calendar_type', e.target.value)}
          >
            <option value="365_DAYS">365_DAYS</option>
            <option value="EXCEPT_PUBLIC_HOLIDAYS">EXCEPT_PUBLIC_HOLIDAYS</option>
            <option value="NO_SUNDAYS_OR_HOLIDAYS">NO_SUNDAYS_OR_HOLIDAYS</option>
            <option value="CUSTOM_DAYS">CUSTOM_DAYS</option>
          </select>
        </div>
        <div className="form-field">
          <label htmlFor="f-rule-min">Minimum staff</label>
          <input
            id="f-rule-min"
            type="number"
            min={1}
            className="field-control num"
            value={Number(draft.min_staff ?? 1)}
            onChange={(e) => onChange('min_staff', Number(e.target.value))}
          />
        </div>
        <div className="form-field">
          <label htmlFor="f-rule-prio">Priority (1 = highest)</label>
          <input
            id="f-rule-prio"
            type="number"
            min={1}
            className="field-control num"
            value={Number(draft.priority ?? 1)}
            onChange={(e) => onChange('priority', Number(e.target.value))}
          />
        </div>
        <div className="form-field">
          <label htmlFor="f-rule-shift">Shift type</label>
          <input
            id="f-rule-shift"
            className="field-control"
            value={String(draft.shift_type ?? 'DAY')}
            onChange={(e) => onChange('shift_type', e.target.value.toUpperCase())}
          />
        </div>

        {String(draft.calendar_type) === 'CUSTOM_DAYS' && (
          <div className="form-field" style={{ gridColumn: '1 / -1' }}>
            <fieldset className="weekday-fieldset">
              <legend>Custom operating days</legend>
              <div className="weekday-checks">
                {WEEKDAYS.map((d) => (
                  <label key={d.idx} className="weekday-check-item">
                    <input
                      type="checkbox"
                      checked={customDays.includes(d.idx)}
                      onChange={() => toggleCustomDay(d.idx)}
                    />
                    {d.label}
                  </label>
                ))}
              </div>
            </fieldset>
          </div>
        )}
      </div>
    );
  }

  if (kind === 'assignments') {
    return (
      <div className="form-grid">
        {!isEdit && (
          <>
            <div className="form-field">
              <label htmlFor="f-asg-emp">Employee</label>
              <select
                id="f-asg-emp"
                className="field-control"
                value={String(draft.employee_id ?? '')}
                onChange={(e) => onChange('employee_id', Number(e.target.value))}
              >
                {employees.map((emp) => (
                  <option key={emp.id} value={emp.id}>
                    {emp.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label htmlFor="f-asg-brand">Brand</label>
              <select
                id="f-asg-brand"
                className="field-control"
                value={String(draft.brand_id ?? '')}
                onChange={(e) => onChange('brand_id', Number(e.target.value))}
              >
                {brands.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.code} — {b.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label htmlFor="f-asg-proc">Process</label>
              <select
                id="f-asg-proc"
                className="field-control"
                value={String(draft.process_id ?? '')}
                onChange={(e) => onChange('process_id', Number(e.target.value))}
              >
                {processes.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.code} — {p.name}
                  </option>
                ))}
              </select>
            </div>
          </>
        )}
        <div className="form-field">
          <label htmlFor="f-asg-primary" className="weekday-check-item" style={{ inlineSize: 'fit-content' }}>
            <input
              id="f-asg-primary"
              type="checkbox"
              checked={Boolean(draft.is_primary)}
              onChange={(e) => onChange('is_primary', e.target.checked)}
            />
            Primary assignment
          </label>
        </div>
      </div>
    );
  }

  if (kind === 'leaves') {
    return (
      <div className="form-grid">
        {!isEdit && (
          <div className="form-field">
            <label htmlFor="f-lv-emp">Employee</label>
            <select
              id="f-lv-emp"
              className="field-control"
              value={String(draft.employee_id ?? '')}
              onChange={(e) => onChange('employee_id', Number(e.target.value))}
            >
              {employees.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.name}
                </option>
              ))}
            </select>
          </div>
        )}
        <div className="form-field">
          <label htmlFor="f-lv-start">Start date</label>
          <input
            id="f-lv-start"
            type="date"
            className="field-control num"
            required
            value={String(draft.start_date ?? '')}
            onChange={(e) => onChange('start_date', e.target.value)}
          />
        </div>
        <div className="form-field">
          <label htmlFor="f-lv-end">End date</label>
          <input
            id="f-lv-end"
            type="date"
            className="field-control num"
            required
            value={String(draft.end_date ?? '')}
            onChange={(e) => onChange('end_date', e.target.value)}
          />
        </div>
        <div className="form-field">
          <label htmlFor="f-lv-type">Leave type</label>
          <select
            id="f-lv-type"
            className="field-control"
            value={String(draft.leave_type ?? 'PLANNED_LEAVE')}
            onChange={(e) => onChange('leave_type', e.target.value)}
          >
            <option value="PLANNED_LEAVE">PLANNED_LEAVE</option>
            <option value="COMP_OFF">COMP_OFF</option>
            <option value="SICK_LEAVE">SICK_LEAVE</option>
            <option value="UNAVAILABLE">UNAVAILABLE</option>
          </select>
        </div>
        <div className="form-field">
          <label htmlFor="f-lv-status">Approval status</label>
          <select
            id="f-lv-status"
            className="field-control"
            value={String(draft.status ?? 'APPROVED')}
            onChange={(e) => onChange('status', e.target.value)}
          >
            <option value="APPROVED">APPROVED</option>
            <option value="PENDING">PENDING</option>
            <option value="REJECTED">REJECTED</option>
          </select>
        </div>
        <div className="form-field" style={{ gridColumn: '1 / -1' }}>
          <label htmlFor="f-lv-reason">Reason</label>
          <input
            id="f-lv-reason"
            className="field-control"
            value={String(draft.reason ?? '')}
            onChange={(e) => onChange('reason', e.target.value)}
          />
        </div>
      </div>
    );
  }

  return (
    <div className="form-grid">
      <div className="form-field">
        <label htmlFor="f-hol-date">Holiday date</label>
        <input
          id="f-hol-date"
          type="date"
          className="field-control num"
          required
          value={String(draft.holiday_date ?? '')}
          onChange={(e) => onChange('holiday_date', e.target.value)}
        />
      </div>
      <div className="form-field">
        <label htmlFor="f-hol-name">Holiday name</label>
        <input
          id="f-hol-name"
          className="field-control"
          required
          value={String(draft.name ?? '')}
          onChange={(e) => onChange('name', e.target.value)}
        />
      </div>
      <div className="form-field">
        <label htmlFor="f-hol-nat" className="weekday-check-item" style={{ inlineSize: 'fit-content' }}>
          <input
            id="f-hol-nat"
            type="checkbox"
            checked={Boolean(draft.is_national)}
            onChange={(e) => onChange('is_national', e.target.checked)}
          />
          National public holiday
        </label>
      </div>
    </div>
  );
}
