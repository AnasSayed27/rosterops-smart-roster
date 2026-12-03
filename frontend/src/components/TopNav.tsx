import {
  AlertTriangle,
  Building2,
  CalendarClock,
  Download,
  FlaskConical,
  Layers,
  RefreshCw,
  Settings2,
  ShieldCheck,
  UserCheck,
  Users,
} from 'lucide-react';
import { rosterApi } from '../api/rosterApi';
import type { MainTab, RosterSummary } from '../types/roster';

interface TopNavProps {
  month: string;
  onMonthChange: (month: string) => void;
  activeTab: MainTab;
  onTabChange: (tab: MainTab) => void;
  summary: RosterSummary | null;
  generating: boolean;
  onGenerate: (preserveManualOverrides?: boolean) => void;
  onOpenConflicts: () => void;
}

const TABS: { id: MainTab; label: string; icon: typeof Building2 }[] = [
  { id: 'company', label: 'Company matrix', icon: Building2 },
  { id: 'pod', label: 'Pod-wise', icon: Users },
  { id: 'brand', label: 'Brand-wise', icon: Layers },
  { id: 'process', label: 'Process-wise', icon: CalendarClock },
  { id: 'employee', label: 'Employee-wise', icon: UserCheck },
  { id: 'simulator', label: 'What-if simulator', icon: FlaskConical },
  { id: 'admin', label: 'Configuration', icon: Settings2 },
];

export function TopNav({
  month,
  onMonthChange,
  activeTab,
  onTabChange,
  summary,
  generating,
  onGenerate,
  onOpenConflicts,
}: TopNavProps) {
  const conflictCount = summary?.conflict_count ?? 0;
  const mandatoryCount = summary?.mandatory_conflicts ?? 0;

  return (
    <header className="topbar">
      <div className="topbar-row">
        <div className="brand-lockup">
          <h1 className="brand-title">RosterOps</h1>
          <p className="brand-subtitle">Multi-pod scheduling and coverage console</p>
        </div>

        <div className="topbar-actions">
          <label className="month-field" htmlFor="roster-month-picker">
            Month
            <input
              id="roster-month-picker"
              type="month"
              className="month-input num"
              value={month}
              onChange={(e) => onMonthChange(e.target.value)}
            />
          </label>

          <button
            type="button"
            className="btn btn-primary"
            onClick={() => onGenerate(false)}
            disabled={generating}
          >
            <RefreshCw size={15} aria-hidden="true" />
            {generating ? 'Generating...' : 'Auto-generate roster'}
          </button>

          <button
            type="button"
            className="btn"
            onClick={() => onGenerate(true)}
            disabled={generating}
            title="Regenerate unfilled slots while keeping manual schedule overrides"
          >
            <ShieldCheck size={15} aria-hidden="true" />
            Re-sync (keep overrides)
          </button>

          <a
            className="btn"
            href={rosterApi.getExportUrl(month)}
            download={`roster_${month}.csv`}
          >
            <Download size={15} aria-hidden="true" />
            Export CSV
          </a>

          <button
            type="button"
            className={`btn ${mandatoryCount > 0 ? 'btn-danger-solid' : ''}`}
            onClick={onOpenConflicts}
          >
            <AlertTriangle size={15} aria-hidden="true" />
            Conflicts (<span className="num">{conflictCount}</span>)
          </button>
        </div>
      </div>

      <nav className="nav-tabs" aria-label="Roster views">
        {TABS.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              className="nav-tab"
              aria-current={isActive ? 'page' : undefined}
              onClick={() => onTabChange(tab.id)}
            >
              <Icon size={15} aria-hidden="true" />
              {tab.label}
            </button>
          );
        })}
      </nav>
    </header>
  );
}
