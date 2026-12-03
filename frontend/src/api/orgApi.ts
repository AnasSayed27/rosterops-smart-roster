import { apiClient } from './client';
import type {
  Assignment,
  Brand,
  BrandProcessRule,
  Employee,
  LeaveRequest,
  Pod,
  ProcessItem,
  PublicHoliday,
} from '../types/roster';

export interface OrgBundle {
  pods: Pod[];
  employees: Employee[];
  brands: Brand[];
  processes: ProcessItem[];
  rules: BrandProcessRule[];
  assignments: Assignment[];
  leaves: LeaveRequest[];
  holidays: PublicHoliday[];
}

export async function fetchOrgBundle(): Promise<OrgBundle> {
  const [pods, employees, brands, processes, rules, assignments, leaves, holidays] =
    await Promise.all([
      apiClient.get<Pod[]>('/api/pods'),
      apiClient.get<Employee[]>('/api/employees'),
      apiClient.get<Brand[]>('/api/brands'),
      apiClient.get<ProcessItem[]>('/api/processes'),
      apiClient.get<BrandProcessRule[]>('/api/rules'),
      apiClient.get<Assignment[]>('/api/assignments'),
      apiClient.get<LeaveRequest[]>('/api/leaves'),
      apiClient.get<PublicHoliday[]>('/api/holidays'),
    ]);

  return { pods, employees, brands, processes, rules, assignments, leaves, holidays };
}

export const orgApi = {
  createPod: (data: Partial<Pod>) => apiClient.post<Pod>('/api/pods', data),
  updatePod: (id: number, data: Partial<Pod>) => apiClient.patch<Pod>(`/api/pods/${id}`, data),
  deletePod: (id: number) => apiClient.del<void>(`/api/pods/${id}`),

  createEmployee: (data: Partial<Employee>) => apiClient.post<Employee>('/api/employees', data),
  updateEmployee: (id: number, data: Partial<Employee>) =>
    apiClient.patch<Employee>(`/api/employees/${id}`, data),
  deleteEmployee: (id: number) => apiClient.del<void>(`/api/employees/${id}`),

  createBrand: (data: Partial<Brand>) => apiClient.post<Brand>('/api/brands', data),
  updateBrand: (id: number, data: Partial<Brand>) =>
    apiClient.patch<Brand>(`/api/brands/${id}`, data),
  deleteBrand: (id: number) => apiClient.del<void>(`/api/brands/${id}`),

  createProcess: (data: Partial<ProcessItem>) =>
    apiClient.post<ProcessItem>('/api/processes', data),
  updateProcess: (id: number, data: Partial<ProcessItem>) =>
    apiClient.patch<ProcessItem>(`/api/processes/${id}`, data),
  deleteProcess: (id: number) => apiClient.del<void>(`/api/processes/${id}`),

  createRule: (data: Partial<BrandProcessRule>) =>
    apiClient.post<BrandProcessRule>('/api/rules', data),
  updateRule: (id: number, data: Partial<BrandProcessRule>) =>
    apiClient.patch<BrandProcessRule>(`/api/rules/${id}`, data),
  deleteRule: (id: number) => apiClient.del<void>(`/api/rules/${id}`),

  createAssignment: (data: Partial<Assignment>) =>
    apiClient.post<Assignment>('/api/assignments', data),
  updateAssignment: (id: number, data: Partial<Assignment>) =>
    apiClient.patch<Assignment>(`/api/assignments/${id}`, data),
  deleteAssignment: (id: number) => apiClient.del<void>(`/api/assignments/${id}`),

  createLeave: (data: Partial<LeaveRequest>) =>
    apiClient.post<LeaveRequest>('/api/leaves', data),
  updateLeave: (id: number, data: Partial<LeaveRequest>) =>
    apiClient.patch<LeaveRequest>(`/api/leaves/${id}`, data),
  deleteLeave: (id: number) => apiClient.del<void>(`/api/leaves/${id}`),

  createHoliday: (data: Partial<PublicHoliday>) =>
    apiClient.post<PublicHoliday>('/api/holidays', data),
  updateHoliday: (id: number, data: Partial<PublicHoliday>) =>
    apiClient.patch<PublicHoliday>(`/api/holidays/${id}`, data),
  deleteHoliday: (id: number) => apiClient.del<void>(`/api/holidays/${id}`),
};
