import { apiClient, buildApiUrl } from './client';
import type {
  BackupCandidate,
  RosterEditImpactResponse,
  RosterGenerateResponse,
  RosterQueryResponse,
  RosterStatus,
  SimulateChangeRequest,
  SimulateChangeResponse,
} from '../types/roster';

export interface RosterFilterParams {
  month: string;
  podId?: number | null;
  brandId?: number | null;
  processId?: number | null;
  employeeId?: number | null;
}

function buildFilterQuery(params: RosterFilterParams): string {
  const qs = new URLSearchParams({ month: params.month });
  if (params.podId) qs.set('pod_id', String(params.podId));
  if (params.brandId) qs.set('brand_id', String(params.brandId));
  if (params.processId) qs.set('process_id', String(params.processId));
  if (params.employeeId) qs.set('employee_id', String(params.employeeId));
  return qs.toString();
}

export const rosterApi = {
  generateRoster: (
    month: string,
    forceRegenerate = true,
    preserveManualOverrides = false,
  ) =>
    apiClient.post<RosterGenerateResponse>('/api/roster/generate', {
      month,
      force_regenerate: forceRegenerate,
      preserve_manual_overrides: preserveManualOverrides,
    }),

  getRoster: (params: RosterFilterParams) =>
    apiClient.get<RosterQueryResponse>(`/api/roster?${buildFilterQuery(params)}`),

  getRosterView: <T>(viewType: string, params: RosterFilterParams) =>
    apiClient.get<T>(`/api/roster/views/${viewType}?${buildFilterQuery(params)}`),

  updateEntry: (
    entryId: number,
    payload: {
      brand_id?: number | null;
      process_id?: number | null;
      status?: RosterStatus;
      is_manual_override?: boolean;
      notes?: string | null;
    },
  ) => apiClient.patch<RosterEditImpactResponse>(`/api/roster/entries/${entryId}`, payload),

  createEntry: (payload: {
    roster_month: string;
    work_date: string;
    employee_id: number;
    brand_id?: number | null;
    process_id?: number | null;
    status: RosterStatus;
    is_manual_override?: boolean;
    notes?: string | null;
  }) => apiClient.post<RosterEditImpactResponse>('/api/roster/entries', payload),

  deleteEntry: (entryId: number) =>
    apiClient.del<RosterEditImpactResponse>(`/api/roster/entries/${entryId}`),

  simulateChange: (payload: SimulateChangeRequest) =>
    apiClient.post<SimulateChangeResponse>('/api/roster/simulate-change', payload),

  getBackups: (workDate: string, brandId: number, processId: number) =>
    apiClient.get<BackupCandidate[]>(
      `/api/roster/backups?work_date=${encodeURIComponent(workDate)}&brand_id=${brandId}&process_id=${processId}`,
    ),

  getExportUrl: (month: string) =>
    buildApiUrl(`/api/roster/export?month=${encodeURIComponent(month)}`),
};
