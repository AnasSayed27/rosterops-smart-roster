import { useCallback, useEffect, useState } from 'react';
import { fetchOrgBundle, type OrgBundle } from '../api/orgApi';
import { rosterApi } from '../api/rosterApi';
import type { RosterQueryResponse } from '../types/roster';

const EMPTY_ORG: OrgBundle = {
  pods: [],
  employees: [],
  brands: [],
  processes: [],
  rules: [],
  assignments: [],
  leaves: [],
  holidays: [],
};

export function useRosterData(month: string) {
  const [org, setOrg] = useState<OrgBundle>(EMPTY_ORG);
  const [roster, setRoster] = useState<RosterQueryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [banner, setBanner] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null);

  const loadAll = useCallback(async (targetMonth: string, autoInit = false) => {
    setLoading(true);
    try {
      const [orgData, rosterData] = await Promise.all([
        fetchOrgBundle(),
        rosterApi.getRoster({ month: targetMonth }),
      ]);
      if (autoInit && rosterData.entries.length === 0 && orgData.employees.length > 0) {
        await rosterApi.generateRoster(targetMonth, false);
        const regenerated = await rosterApi.getRoster({ month: targetMonth });
        setOrg(orgData);
        setRoster(regenerated);
      } else {
        setOrg(orgData);
        setRoster(rosterData);
      }
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof Error ? err.message : 'Unable to load roster data.',
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll(month, true);
  }, [month, loadAll]);

  const handleGenerate = async (preserveManualOverrides = false) => {
    setGenerating(true);
    setBanner(null);
    try {
      const res = await rosterApi.generateRoster(month, true, preserveManualOverrides);
      await loadAll(month, false);
      const modeLabel = preserveManualOverrides ? 'Re-synced (manual overrides preserved)' : 'Generated';
      setBanner({
        kind: 'ok',
        text: `${modeLabel}: ${res.summary.working_entries} brand shifts for ${month}. Coverage: ${res.summary.coverage_rate.toFixed(1)}% (${res.summary.mandatory_conflicts} mandatory blockers, ${res.summary.preference_conflicts} preference overrides).`,
      });
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof Error ? err.message : 'Roster generation failed.',
      });
    } finally {
      setGenerating(false);
    }
  };

  return {
    org,
    roster,
    loading,
    generating,
    banner,
    setBanner,
    loadAll,
    handleGenerate,
  };
}
