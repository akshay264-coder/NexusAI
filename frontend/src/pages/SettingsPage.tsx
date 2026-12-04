import React, { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { api } from '../services/api';
import { HealthStatus } from '../types';
import { Card, ErrorBanner, LoadingState, StatusBadge } from '../components/common/UI';

export const SettingsPage: React.FC = () => {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const h = await api.fetchHealth();
      setHealth(h);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach backend health endpoint.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) return <LoadingState message="Checking system health..." />;
  if (error || !health) return <ErrorBanner message={error || 'Backend unavailable.'} onRetry={load} />;

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <Card
        title="Platform Runtime Configuration"
        subtitle="Read-only telemetry from /api/v1/health"
        action={
          <button
            type="button"
            onClick={load}
            className="px-3 py-1.5 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-xs text-slate-200 inline-flex items-center gap-1.5"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        }
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div className="p-3 rounded-lg bg-[#0B0F17] border border-[#1F2937]">
            <div className="text-slate-400">Project &amp; Version</div>
            <div className="text-sm font-semibold text-white mt-1">
              {health.project} v{health.version}
            </div>
          </div>
          <div className="p-3 rounded-lg bg-[#0B0F17] border border-[#1F2937]">
            <div className="text-slate-400">Execution Mode</div>
            <div className="mt-1">
              <StatusBadge status={health.demo_mode ? 'DEMO MODE ACTIVE' : 'LIVE PROVIDER'} />
            </div>
          </div>
        </div>
      </Card>

      <Card title="Subsystem Health">
        <div className="space-y-3 text-xs">
          {Object.entries(health.services).map(([name, svc]) => (
            <div
              key={name}
              className="p-3 rounded-lg bg-[#0B0F17] border border-[#1F2937] flex items-center justify-between"
            >
              <div>
                <div className="font-semibold text-white capitalize">{name.replace('_', ' ')}</div>
                <div className="text-slate-400">{svc?.details || 'Operational'}</div>
              </div>
              <StatusBadge status={svc?.status === 'healthy' ? 'HEALTHY' : svc?.status || 'UNKNOWN'} />
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};
