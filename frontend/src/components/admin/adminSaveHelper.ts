import { orgApi, type OrgBundle } from '../../api/orgApi';
import type { AdminEntityKind, FormDraft } from './adminTypes';

export function buildEntityDefaultDraft(
  kind: AdminEntityKind,
  month: string,
  org: OrgBundle,
): FormDraft {
  switch (kind) {
    case 'pods':
      return { name: '', lead_employee_id: '', description: '' };
    case 'employees':
      return {
        name: '',
        email: '',
        role: 'Ops Associate',
        pod_id: org.pods[0]?.id ?? 1,
        is_pod_lead: false,
        weekly_off_days: [6],
        preferred_off_days: [],
        max_working_days_per_week: 6,
        shift_type: 'DAY',
      };
    case 'brands':
      return { name: '', code: '', pod_id: org.pods[0]?.id ?? 1, tier: 'STANDARD' };
    case 'processes':
      return { name: '', code: '', description: '' };
    case 'rules':
      return {
        brand_id: org.brands[0]?.id ?? 1,
        process_id: org.processes[0]?.id ?? 1,
        calendar_type: 'NO_SUNDAYS_OR_HOLIDAYS',
        custom_working_days: [0, 1, 2, 3, 4],
        min_staff: 1,
        priority: 1,
        shift_type: 'DAY',
      };
    case 'assignments':
      return {
        employee_id: org.employees[0]?.id ?? 1,
        brand_id: org.brands[0]?.id ?? 1,
        process_id: org.processes[0]?.id ?? 1,
        is_primary: true,
      };
    case 'leaves':
      return {
        employee_id: org.employees[0]?.id ?? 1,
        start_date: `${month}-15`,
        end_date: `${month}-15`,
        leave_type: 'PLANNED_LEAVE',
        status: 'APPROVED',
        reason: '',
      };
    case 'holidays':
      return { holiday_date: `${month}-25`, name: '', is_national: true };
  }
}

export async function saveAdminEntity(
  kind: AdminEntityKind,
  editingId: number | null,
  d: FormDraft,
  org: OrgBundle,
): Promise<void> {
  if (kind === 'pods') {
    const leadId = d.lead_employee_id ? Number(d.lead_employee_id) : null;
    const leadName = leadId ? org.employees.find((e) => e.id === leadId)?.name ?? null : null;
    const payload = {
      name: String(d.name),
      lead_employee_id: leadId,
      lead_name: leadName,
      description: String(d.description || '') || null,
    };
    if (editingId) await orgApi.updatePod(editingId, payload);
    else await orgApi.createPod(payload);
  } else if (kind === 'employees') {
    const payload = {
      name: String(d.name),
      email: String(d.email),
      role: String(d.role),
      pod_id: Number(d.pod_id),
      is_pod_lead: Boolean(d.is_pod_lead),
      weekly_off_days: Array.isArray(d.weekly_off_days) ? (d.weekly_off_days as number[]) : [6],
      preferred_off_days: Array.isArray(d.preferred_off_days)
        ? (d.preferred_off_days as number[])
        : [],
      max_working_days_per_week: Number(d.max_working_days_per_week ?? 6),
      shift_type: String(d.shift_type || 'DAY'),
    };
    if (editingId) await orgApi.updateEmployee(editingId, payload);
    else await orgApi.createEmployee(payload);
  } else if (kind === 'brands') {
    const payload = {
      name: String(d.name),
      code: String(d.code),
      pod_id: Number(d.pod_id),
      tier: String(d.tier),
    };
    if (editingId) await orgApi.updateBrand(editingId, payload);
    else await orgApi.createBrand(payload);
  } else if (kind === 'processes') {
    const payload = {
      name: String(d.name),
      code: String(d.code),
      description: String(d.description || '') || null,
    };
    if (editingId) await orgApi.updateProcess(editingId, payload);
    else await orgApi.createProcess(payload);
  } else if (kind === 'rules') {
    const calType = d.calendar_type as never;
    const payload = {
      brand_id: Number(d.brand_id),
      process_id: Number(d.process_id),
      calendar_type: calType,
      custom_working_days:
        String(d.calendar_type) === 'CUSTOM_DAYS' && Array.isArray(d.custom_working_days)
          ? (d.custom_working_days as number[])
          : [],
      min_staff: Number(d.min_staff ?? 1),
      priority: Number(d.priority ?? 1),
      shift_type: String(d.shift_type || 'DAY'),
    };
    if (editingId) await orgApi.updateRule(editingId, payload);
    else await orgApi.createRule(payload);
  } else if (kind === 'assignments') {
    if (editingId) {
      await orgApi.updateAssignment(editingId, { is_primary: Boolean(d.is_primary) });
    } else {
      await orgApi.createAssignment({
        employee_id: Number(d.employee_id),
        brand_id: Number(d.brand_id),
        process_id: Number(d.process_id),
        is_primary: Boolean(d.is_primary),
      });
    }
  } else if (kind === 'leaves') {
    const payload = {
      employee_id: Number(d.employee_id),
      start_date: String(d.start_date),
      end_date: String(d.end_date),
      leave_type: d.leave_type as never,
      status: d.status as never,
      reason: String(d.reason || '') || null,
    };
    if (editingId) await orgApi.updateLeave(editingId, payload);
    else await orgApi.createLeave(payload);
  } else if (kind === 'holidays') {
    const payload = {
      holiday_date: String(d.holiday_date),
      name: String(d.name),
      is_national: Boolean(d.is_national),
    };
    if (editingId) await orgApi.updateHoliday(editingId, payload);
    else await orgApi.createHoliday(payload);
  }
}

export async function deleteAdminEntity(kind: AdminEntityKind, id: number): Promise<void> {
  const deleters: Record<AdminEntityKind, (targetId: number) => Promise<void>> = {
    pods: orgApi.deletePod,
    employees: orgApi.deleteEmployee,
    brands: orgApi.deleteBrand,
    processes: orgApi.deleteProcess,
    rules: orgApi.deleteRule,
    assignments: orgApi.deleteAssignment,
    leaves: orgApi.deleteLeave,
    holidays: orgApi.deleteHoliday,
  };
  await deleters[kind](id);
}
