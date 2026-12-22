import React, { useEffect, useState } from 'react';
import { RefreshCw, Shield, Sun, Moon, UserCheck } from 'lucide-react';
import { api } from '../services/api';
import { HealthStatus, LLMConfigSnapshot, LLMConfigUpdatePayload } from '../types';
import { AuthUser } from '../components/auth/AuthModal';
import { Button, Card, ErrorBanner, LoadingState, StatusBadge, useToast } from '../components/common/UI';
import { FullLLMConfigPanel } from '../components/llm/LLMModeSwitcher';
import { useTheme } from '../context/ThemeContext';

interface SettingsPageProps {
  user?: AuthUser | null;
  llmConfig?: LLMConfigSnapshot | null;
  llmSaving?: boolean;
  onRefreshLLMConfig?: () => Promise<void>;
  onUpdateLLMConfig?: (payload: LLMConfigUpdatePayload) => Promise<void>;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({
  user = null,
  llmConfig = null,
  llmSaving = false,
  onRefreshLLMConfig,
  onUpdateLLMConfig,
}) => {
  const { theme, setTheme } = useTheme();
  const { pushToast } = useToast();
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [localLlmConfig, setLocalLlmConfig] = useState<LLMConfigSnapshot | null>(llmConfig);
  const [localSaving, setLocalSaving] = useState(false);
  const [llmError, setLlmError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLocalLlmConfig(llmConfig);
  }, [llmConfig]);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const h = await api.fetchHealth();
      setHealth(h);
      if (typeof api.fetchLLMConfig === 'function') {
        const cfg = await api.fetchLLMConfig(true).catch(() => null);
        if (cfg) setLocalLlmConfig(cfg);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach backend health endpoint.');
    } finally {
      setLoading(false);
    }
  };

  const handleLlmRefresh = async () => {
    setLlmError(null);
    try {
      if (onRefreshLLMConfig) {
        await onRefreshLLMConfig();
      } else if (typeof api.fetchLLMConfig === 'function') {
        const cfg = await api.fetchLLMConfig(true);
        setLocalLlmConfig(cfg);
      }
      pushToast('Refreshed LLM provider probe status.', 'info');
    } catch (err) {
      setLlmError(err instanceof Error ? err.message : 'Failed to probe LLM providers.');
    }
  };

  const handleLlmUpdate = async (payload: LLMConfigUpdatePayload) => {
    setLlmError(null);
    setLocalSaving(true);
    try {
      if (onUpdateLLMConfig) {
        await onUpdateLLMConfig(payload);
      } else if (typeof api.updateLLMConfig === 'function') {
        const next = await api.updateLLMConfig(payload);
        setLocalLlmConfig(next);
        const h = await api.fetchHealth().catch(() => null);
        if (h) setHealth(h);
      }
      pushToast('Updated runtime LLM configuration.', 'success');
    } catch (err) {
      setLlmError(err instanceof Error ? err.message : 'Failed to update LLM runtime mode.');
    } finally {
      setLocalSaving(false);
    }
  };

  const canEditLlm = Boolean(user && (user.role === 'ADMIN' || user.role === 'ANALYST'));

  useEffect(() => {
    load();
  }, []);

  if (loading) return <LoadingState message="Checking system health & runtime diagnostics..." />;
  if (error || !health) return <ErrorBanner message={error || 'Backend unavailable.'} onRetry={load} />;

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      {/* Appearance */}
      <Card
        title="Interface Theme & Accessibility"
        subtitle="Theme preference persists automatically via localStorage and respects OS reduced-motion preferences."
      >
        <div className="flex flex-wrap items-center justify-between gap-4 text-xs">
          <div>
            <div className="font-semibold text-nexus-text">Color Scheme</div>
            <div className="text-nexus-muted mt-0.5">
              Active theme: <strong className="uppercase">{theme}</strong>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant={theme === 'light' ? 'primary' : 'secondary'}
              size="sm"
              onClick={() => setTheme('light')}
            >
              <Sun className="h-3.5 w-3.5" /> Light Theme
            </Button>
            <Button
              variant={theme === 'dark' ? 'primary' : 'secondary'}
              size="sm"
              onClick={() => setTheme('dark')}
            >
              <Moon className="h-3.5 w-3.5" /> Dark Theme
            </Button>
          </div>
        </div>
      </Card>

      {/* Active Session & RBAC */}
      <Card
        title="Authenticated Identity & Role-Based Permissions"
        subtitle="Access rights are enforced server-side across all API routers."
      >
        {user ? (
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border">
                <div className="text-nexus-muted">User</div>
                <div className="font-semibold text-nexus-text mt-0.5 flex items-center gap-1.5">
                  <UserCheck className="h-3.5 w-3.5 text-nexus-accent" />
                  {user.full_name}
                </div>
              </div>
              <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border">
                <div className="text-nexus-muted">Email</div>
                <div className="font-mono text-nexus-text mt-0.5 truncate">{user.email}</div>
              </div>
              <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border">
                <div className="text-nexus-muted">Assigned RBAC Role</div>
                <div className="mt-1">
                  <StatusBadge status={user.role} />
                </div>
              </div>
            </div>

            {user.permissions?.length > 0 && (
              <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border">
                <div className="text-nexus-muted font-semibold mb-1.5 flex items-center gap-1.5">
                  <Shield className="h-3.5 w-3.5 text-nexus-accent" /> Granted Permissions
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {user.permissions.map((perm) => (
                    <span
                      key={perm}
                      className="px-2 py-0.5 rounded bg-nexus-surface border border-nexus-border font-mono text-[10px] text-nexus-text"
                    >
                      {perm}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="text-xs text-nexus-muted">
            Not currently authenticated. Use the <strong>Sign In</strong> button in the header or sidebar to authenticate.
          </div>
        )}
      </Card>

      {/* Live LLM Runtime Switcher */}
      {localLlmConfig && (
        <Card
          title="LLM Runtime Mode & Provider Switching"
          subtitle="Switch cleanly between Demo Mode, local Ollama, and Cloud APIs (Gemini, OpenAI, Groq, Anthropic) without restarting."
        >
          {llmError && (
            <div className="mb-3">
              <ErrorBanner message={llmError} />
            </div>
          )}
          <FullLLMConfigPanel
            config={localLlmConfig}
            saving={llmSaving || localSaving}
            canEdit={canEditLlm}
            onRefresh={handleLlmRefresh}
            onUpdate={handleLlmUpdate}
          />
        </Card>
      )}

      {/* Runtime Telemetry */}
      <Card
        title="Platform Runtime Configuration"
        subtitle="Live diagnostic telemetry from /api/v1/health"
        action={
          <Button variant="secondary" size="sm" onClick={load}>
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </Button>
        }
      >
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border">
            <div className="text-nexus-muted">Project &amp; Version</div>
            <div className="text-sm font-semibold text-nexus-text mt-1">
              {health.project} v{health.version}
            </div>
          </div>
          <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border">
            <div className="text-nexus-muted">Environment</div>
            <div className="text-sm font-semibold text-nexus-text mt-1 capitalize">{health.environment}</div>
          </div>
          <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border">
            <div className="text-nexus-muted">Execution Mode</div>
            <div className="mt-1">
              <StatusBadge status={health.demo_mode ? 'DEMO MODE ACTIVE' : 'LIVE PROVIDER'} />
            </div>
          </div>
        </div>
      </Card>

      {/* Subsystem Health */}
      <Card title="Subsystem & Provider Health Diagnostics">
        <div className="space-y-3 text-xs">
          {Object.entries(health.services).map(([name, svc]) => (
            <div
              key={name}
              className="p-3.5 rounded-lg bg-nexus-elevated border border-nexus-border flex flex-wrap items-center justify-between gap-2"
            >
              <div>
                <div className="font-semibold text-nexus-text capitalize">{name.replace('_', ' ')}</div>
                <div className="text-nexus-muted mt-0.5">{svc?.details || 'Operational'}</div>
              </div>
              <StatusBadge status={svc?.status === 'healthy' ? 'HEALTHY' : svc?.status || 'UNKNOWN'} />
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};
