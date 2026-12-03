import type { CalendarType, RosterStatus } from '../types/roster';

export interface MonthDay {
  dateStr: string;
  dayNum: number;
  weekdayIdx: number;
  weekdayShort: string;
  isSunday: boolean;
}

const WEEKDAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export function getMonthDays(month: string): MonthDay[] {
  const [yearStr, monthStr] = month.split('-');
  const year = Number(yearStr);
  const monthNum = Number(monthStr);
  if (!year || !monthNum || monthNum < 1 || monthNum > 12) {
    return [];
  }
  const totalDays = new Date(year, monthNum, 0).getDate();
  const days: MonthDay[] = [];
  for (let d = 1; d <= totalDays; d += 1) {
    const dt = new Date(year, monthNum - 1, d);
    const jsDay = dt.getDay();
    const weekdayIdx = jsDay === 0 ? 6 : jsDay - 1;
    const padDay = String(d).padStart(2, '0');
    const padMonth = String(monthNum).padStart(2, '0');
    days.push({
      dateStr: `${year}-${padMonth}-${padDay}`,
      dayNum: d,
      weekdayIdx,
      weekdayShort: WEEKDAY_NAMES[weekdayIdx],
      isSunday: weekdayIdx === 6,
    });
  }
  return days;
}

export function formatWeekdayList(days: number[]): string {
  if (!days.length) return 'None';
  return days.map((idx) => WEEKDAY_NAMES[idx] ?? String(idx)).join(', ');
}

export function formatCalendarType(cal: CalendarType): string {
  switch (cal) {
    case '365_DAYS':
      return '365 Days';
    case 'EXCEPT_PUBLIC_HOLIDAYS':
      return 'Excl. Public Holidays';
    case 'NO_SUNDAYS_OR_HOLIDAYS':
      return 'Excl. Sun & Holidays';
    case 'CUSTOM_DAYS':
      return 'Custom Days';
  }
}

export function statusShortCode(status: RosterStatus): string {
  switch (status) {
    case 'WORKING':
      return 'WRK';
    case 'WEEKLY_OFF':
      return 'OFF';
    case 'PUBLIC_HOLIDAY':
      return 'HOL';
    case 'PLANNED_LEAVE':
      return 'LV';
    case 'COMP_OFF':
      return 'CO';
  }
}

export function statusLabel(status: RosterStatus): string {
  switch (status) {
    case 'WORKING':
      return 'Working';
    case 'WEEKLY_OFF':
      return 'Weekly Off';
    case 'PUBLIC_HOLIDAY':
      return 'Public Holiday';
    case 'PLANNED_LEAVE':
      return 'Planned Leave';
    case 'COMP_OFF':
      return 'Comp-Off';
  }
}
