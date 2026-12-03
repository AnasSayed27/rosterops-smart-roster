export type AdminEntityKind =
  | 'pods'
  | 'employees'
  | 'brands'
  | 'processes'
  | 'rules'
  | 'assignments'
  | 'leaves'
  | 'holidays';

export interface AdminTabMeta {
  id: AdminEntityKind;
  label: string;
}

export const ADMIN_TABS: AdminTabMeta[] = [
  { id: 'employees', label: 'Employees' },
  { id: 'pods', label: 'Pods' },
  { id: 'brands', label: 'Brands' },
  { id: 'processes', label: 'Processes' },
  { id: 'rules', label: 'Working Rules' },
  { id: 'assignments', label: 'Assignments' },
  { id: 'leaves', label: 'Leaves & Comp-Offs' },
  { id: 'holidays', label: 'Public Holidays' },
];

export type FormDraft = Record<string, string | number | boolean | number[]>;

export function parseCsvWeekdays(value: string): number[] {
  return value
    .split(',')
    .map((part) => part.trim())
    .filter((part) => part !== '')
    .map(Number)
    .filter((num) => !Number.isNaN(num) && num >= 0 && num <= 6);
}
