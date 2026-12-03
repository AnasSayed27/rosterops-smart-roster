import { useEffect, useState, type FormEvent } from 'react';
import { FlaskConical, Play } from 'lucide-react';
import { orgApi } from '../../api/orgApi';
import { rosterApi } from '../../api/rosterApi';
import type {
  Brand,
  BrandProcessRule,
  CalendarType,
  Employee,
  LeaveType,
  ProcessItem,
  SimulateChangeResponse,
} from '../../types/roster';
import { SimulatorResults } from './SimulatorResults';

interface ChangeSimulatorProps {
  month: string;
  employees: Employee[];
  brands: Brand[];
  processes: ProcessItem[];
  rules: BrandProcessRule[];
  onApplied: () => Promise<void>;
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

export function ChangeSimulator({
  month,
  employees,
  brands,
  processes,
  rules,
  onApplied,
}: ChangeSimulatorProps) {
  const [mode, setMode] = useState<'leave' | 'rule'>('leave');
  const [employeeId, setEmployeeId] = useState<number>(employees[1]?.id ?? employees[0]?.id ?? 0);
  const [startDate, setStartDate] = useState<string>(`${month}-16`);
  const [endDate, setEndDate] = useState<string>(`${month}-17`);
  const [leaveType, setLeaveType] = useState<LeaveType>('PLANNED_LEAVE');

  const [ruleId, setRuleId] = useState<number>(rules[0]?.id ?? 0);
  const [newCalType, setNewCalType] = useState<CalendarType>('365_DAYS');
  const [newCustomDays, setNewCustomDays] = useState<number[]>([0, 1, 2, 3, 4]);
  const [newMinStaff, setNewMinStaff] = useState<number>(2);

  const [loading, setLoading] = useState(false);
  const [applying, setApplying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [appliedMsg, setAppliedMsg] = useState<string | null>(null);
  const [result, setResult] = useState<SimulateChangeResponse | null>(null);

  // Keep date inputs synced whenever the global month selector changes.
  useEffect(() => {
    if (!startDate.startsWith(month)) {
      setStartDate(`${month}-16`);
    }
    if (!endDate.startsWith(month)) {
      setEndDate(`${month}-17`);
    }
    setResult(null);
    setAppliedMsg(null);
  }, [month]);

  useEffect(() => {
    if (!employeeId && employees.length > 0) {
      setEmployeeId(employees[1]?.id ?? employees[0].id);
    }
  }, [employees, employeeId]);

  useEffect(() => {
    if (!ruleId && rules.length > 0) {
      setRuleId(rules[0].id);
    }
  }, [rules, ruleId]);

  const brandById = new Map(brands.map((b) => [b.id, b]));
  const procById = new Map(processes.map((p) => [p.id, p]));

  const toggleCustomDay = (dayIdx: number) => {
    setNewCustomDays((prev) =>
      prev.includes(dayIdx)
        ? prev.filter((d) => d !== dayIdx)
        : [...prev, dayIdx].sort((a, b) => a - b),
    );
  };

  const runSimulation = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setAppliedMsg(null);
    try {
      const payload =
        mode === 'leave'
          ? {
              month,
              employee_id: employeeId,
              start_date: startDate,
              end_date: endDate,
              leave_type: leaveType,
            }
          : {
              month,
              rule_id: ruleId,
              new_calendar_type: newCalType,
              new_custom_working_days: newCalType === 'CUSTOM_DAYS' ? newCustomDays : undefined,
              new_min_staff: newMinStaff,
            };
      setResult(await rosterApi.simulateChange(payload));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Simulation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleApplyAndRegenerate = async (preserveOverrides: boolean) => {
    setApplying(true);
    setError(null);
    setAppliedMsg(null);
    try {
      if (mode === 'leave') {
        await orgApi.createLeave({
          employee_id: employeeId,
          start_date: startDate,
          end_date: endDate,
          leave_type: leaveType,
          status: 'APPROVED',
          reason: 'Applied via What-If Change Simulator',
        });
        if (!preserveOverrides) {
          await rosterApi.generateRoster(month, true, false);
        }
      } else {
        await orgApi.updateRule(ruleId, {
          calendar_type: newCalType,
          custom_working_days: newCalType === 'CUSTOM_DAYS' ? newCustomDays : [],
          min_staff: newMinStaff,
        });
        await rosterApi.generateRoster(month, true, preserveOverrides);
      }
      await onApplied();
      setAppliedMsg(
        preserveOverrides
          ? 'Change applied and roster reconciled while preserving manual overrides.'
          : 'Change applied and full monthly roster regenerated.',
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to apply simulated change.');
    } finally {
      setApplying(false);
    }
  };

  const applyPreset = (nameFragment: string) => {
    const match = employees.find((emp) =>
      emp.name.toLowerCase().includes(nameFragment.toLowerCase()),
    );
    if (match) {
      setMode('leave');
      setEmployeeId(match.id);
      setStartDate(`${month}-16`);
      setEndDate(`${month}-18`);
    }
  };

  return (
    <div className="split-grid">
      <section className="panel-card">
        <div className="panel-header">
          <h2 className="panel-title">
            <FlaskConical size={16} aria-hidden="true" /> What-if change simulator
          </h2>
        </div>

        <div className="subtabs-row">
          <div className="segmented-control" role="group" aria-label="Simulation scenario type">
            <button
              type="button"
              className="segmented-option"
              aria-pressed={mode === 'leave'}
              onClick={() => setMode('leave')}
            >
              Employee unavailability
            </button>
            <button
              type="button"
              className="segmented-option"
              aria-pressed={mode === 'rule'}
              onClick={() => setMode('rule')}
            >
              Brand rule change
            </button>
          </div>
        </div>

        <form
          onSubmit={runSimulation}
          style={{ padding: '1rem 1.15rem', display: 'flex', flexDirection: 'column', gap: '0.85rem' }}
        >
          {mode === 'leave' ? (
            <>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
                <button type="button" className="subtab-btn" onClick={() => applyPreset('Priya')}>
                  Preset: Single-resource (VELO)
                </button>
                <button type="button" className="subtab-btn" onClick={() => applyPreset('Neha')}>
                  Preset: Shared CS (URBN)
                </button>
              </div>
              <div className="form-field">
                <label htmlFor="sim-emp">Employee</label>
                <select
                  id="sim-emp"
                  className="field-control"
                  value={employeeId}
                  onChange={(e) => setEmployeeId(Number(e.target.value))}
                >
                  {employees
                    .filter((e) => e.is_active)
                    .map((emp) => (
                      <option key={emp.id} value={emp.id}>
                        {emp.name} — {emp.role}
                      </option>
                    ))}
                </select>
              </div>
              <div className="form-grid">
                <div className="form-field">
                  <label htmlFor="sim-start">Start date</label>
                  <input
                    id="sim-start"
                    type="date"
                    className="field-control num"
                    required
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                  />
                </div>
                <div className="form-field">
                  <label htmlFor="sim-end">End date</label>
                  <input
                    id="sim-end"
                    type="date"
                    className="field-control num"
                    required
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                  />
                </div>
              </div>
              <div className="form-field">
                <label htmlFor="sim-leave-type">Absence type</label>
                <select
                  id="sim-leave-type"
                  className="field-control"
                  value={leaveType}
                  onChange={(e) => setLeaveType(e.target.value as LeaveType)}
                >
                  <option value="PLANNED_LEAVE">PLANNED_LEAVE</option>
                  <option value="COMP_OFF">COMP_OFF</option>
                  <option value="SICK_LEAVE">SICK_LEAVE</option>
                  <option value="UNAVAILABLE">UNAVAILABLE</option>
                </select>
              </div>
            </>
          ) : (
            <>
              <div className="form-field">
                <label htmlFor="sim-rule">Brand process rule</label>
                <select
                  id="sim-rule"
                  className="field-control"
                  value={ruleId}
                  onChange={(e) => setRuleId(Number(e.target.value))}
                >
                  {rules.map((r) => (
                    <option key={r.id} value={r.id}>
                      {brandById.get(r.brand_id)?.code} · {procById.get(r.process_id)?.code} (
                      {r.calendar_type}, min {r.min_staff})
                    </option>
                  ))}
                </select>
              </div>
              <div className="form-field">
                <label htmlFor="sim-cal">New calendar rule</label>
                <select
                  id="sim-cal"
                  className="field-control"
                  value={newCalType}
                  onChange={(e) => setNewCalType(e.target.value as CalendarType)}
                >
                  <option value="365_DAYS">365_DAYS</option>
                  <option value="EXCEPT_PUBLIC_HOLIDAYS">EXCEPT_PUBLIC_HOLIDAYS</option>
                  <option value="NO_SUNDAYS_OR_HOLIDAYS">NO_SUNDAYS_OR_HOLIDAYS</option>
                  <option value="CUSTOM_DAYS">CUSTOM_DAYS</option>
                </select>
              </div>
              {newCalType === 'CUSTOM_DAYS' && (
                <fieldset className="weekday-fieldset">
                  <legend>Custom operating days</legend>
                  <div className="weekday-checks">
                    {WEEKDAYS.map((d) => (
                      <label key={d.idx} className="weekday-check-item">
                        <input
                          type="checkbox"
                          checked={newCustomDays.includes(d.idx)}
                          onChange={() => toggleCustomDay(d.idx)}
                        />
                        {d.label}
                      </label>
                    ))}
                  </div>
                </fieldset>
              )}
              <div className="form-field">
                <label htmlFor="sim-min">New minimum staff</label>
                <input
                  id="sim-min"
                  type="number"
                  min={1}
                  max={10}
                  className="field-control num"
                  value={newMinStaff}
                  onChange={(e) => setNewMinStaff(Number(e.target.value))}
                />
              </div>
            </>
          )}

          {error && (
            <div className="toast-banner toast-err" role="alert">
              {error}
            </div>
          )}
          {appliedMsg && (
            <div className="toast-banner toast-ok" role="status">
              {appliedMsg}
            </div>
          )}

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              <Play size={14} aria-hidden="true" />
              {loading ? 'Simulating...' : 'Simulate impact'}
            </button>
            {result && (
              <>
                <button
                  type="button"
                  className="btn"
                  disabled={applying}
                  onClick={() => handleApplyAndRegenerate(true)}
                >
                  {applying ? 'Applying...' : 'Apply (keep overrides)'}
                </button>
                <button
                  type="button"
                  className="btn"
                  disabled={applying}
                  onClick={() => handleApplyAndRegenerate(false)}
                >
                  Full regenerate
                </button>
              </>
            )}
          </div>
        </form>
      </section>

      <SimulatorResults result={result} />
    </div>
  );
}
