import React, { useState } from 'react';
import { Cpu, Cloud, FlaskConical, RefreshCw, CheckCircle2, AlertTriangle, XCircle } from 'lucide-react';
import { CloudProviderId, LLMConfigSnapshot, LLMConfigUpdatePayload, LLMMode } from '../../types';
import { Button, Input, Select, StatusBadge } from '../common/UI';

const MODE_OPTIONS: Array<{ id: LLMMode; label: string; short: string; icon: React.ComponentType<{ className?: string; strokeWidth?: string | number }> }> = [
  { id: 'demo', label: 'Demo Mode', short: 'Demo', icon: FlaskConical },
  { id: 'ollama', label: 'Local (Ollama)', short: 'Ollama', icon: Cpu },
  { id: 'cloud', label: 'Cloud API', short: 'Cloud', icon: Cloud },
];

function statusDotClass(status?: string): string {
  if (status === 'healthy' || status === 'configured') return 'bg-[var(--status-positive)]';
  if (status === 'missing_key' || status === 'degraded' || status === 'unreachable') return 'bg-[var(--status-warning)]';
  return 'bg-[var(--status-critical)]';
}

interface CompactLLMModeSwitcherProps {
  config: LLMConfigSnapshot | null;
  saving?: boolean;
  canEdit?: boolean;
  onChangeMode: (mode: LLMMode) => void;
  onOpenSettings?: () => void;
}

export const CompactLLMModeSwitcher: React.FC<CompactLLMModeSwitcherProps> = ({
  config,
  saving = false,
  canEdit = true,
  onChangeMode,
  onOpenSettings,
}) => {
  const activeMode: LLMMode = config?.mode || 'demo';

  return (
    <div
      className="hidden lg:inline-flex items-center rounded-md bg-nexus-elevated border border-nexus-border p-0.5 gap-0.5"
      role="group"
      aria-label="LLM runtime mode switcher"
      title={config?.details || 'Select LLM runtime mode'}
    >
      {MODE_OPTIONS.map((opt) => {
        const Icon = opt.icon;
        const active = activeMode === opt.id;
        const dotColor =
          opt.id === 'demo'
            ? statusDotClass(config?.providers.demo.status || 'healthy')
            : opt.id === 'ollama'
            ? statusDotClass(config?.providers.ollama.status)
            : statusDotClass(config?.providers.cloud.status);

        return (
          <button
            key={opt.id}
            type="button"
            disabled={saving || !canEdit}
            onClick={() => {
              if (!active) onChangeMode(opt.id);
              else if (onOpenSettings) onOpenSettings();
            }}
            className={`px-2 py-1 rounded text-[11px] font-medium inline-flex items-center gap-1.5 transition-colors duration-150 disabled:opacity-55 ${
              active
                ? 'bg-nexus-surface text-nexus-text border border-nexus-border'
                : 'text-nexus-muted hover:text-nexus-text border border-transparent'
            }`}
            aria-pressed={active}
            title={
              !canEdit
                ? 'Sign in as ADMIN or ANALYST to switch LLM mode'
                : opt.id === 'ollama'
                ? config?.providers.ollama.details || 'Local Ollama'
                : opt.id === 'cloud'
                ? config?.providers.cloud.any_configured
                  ? `Active cloud: ${config.cloud_provider} (${config.cloud_model})`
                  : 'No cloud API key configured'
                : 'Deterministic Demo Mode'
            }
          >
            <span className={`h-1.5 w-1.5 rounded-full shrink-0 ${dotColor}`} aria-hidden="true" />
            <Icon className="h-3 w-3 shrink-0" strokeWidth={1.75} />
            <span>{opt.short}</span>
          </button>
        );
      })}
    </div>
  );
};

interface FullLLMConfigPanelProps {
  config: LLMConfigSnapshot;
  saving: boolean;
  canEdit: boolean;
  onRefresh: () => void;
  onUpdate: (payload: LLMConfigUpdatePayload) => Promise<void>;
}

export const FullLLMConfigPanel: React.FC<FullLLMConfigPanelProps> = ({
  config,
  saving,
  canEdit,
  onRefresh,
  onUpdate,
}) => {
  const [customOllamaModel, setCustomOllamaModel] = useState(config.ollama_model);
  const [customOllamaUrl, setCustomOllamaUrl] = useState(config.ollama_base_url);
  const [customCloudModel, setCustomCloudModel] = useState(config.cloud_model);

  const ollamaModels = Array.from(
    new Set([
      ...(config.providers.ollama.models || []),
      ...(config.providers.ollama.recommended_models || []),
      config.ollama_model,
    ])
  );
  const cloudMeta = config.providers.cloud.providers[config.cloud_provider];
  const cloudModels = Array.from(new Set([...(cloudMeta?.models || []), config.cloud_model]));

  return (
    <div className="space-y-5 text-xs">
      {/* Mode selector row */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        {MODE_OPTIONS.map((opt) => {
          const Icon = opt.icon;
          const active = config.mode === opt.id;
          const status =
            opt.id === 'demo'
              ? config.providers.demo.status
              : opt.id === 'ollama'
              ? config.providers.ollama.status
              : config.providers.cloud.status;

          const statusLabel =
            status === 'healthy'
              ? 'Connected'
              : status === 'configured'
              ? 'Key Configured'
              : status === 'unreachable'
              ? 'Unreachable'
              : 'Missing Key';

          return (
            <button
              key={opt.id}
              type="button"
              disabled={saving || !canEdit}
              onClick={() => onUpdate({ mode: opt.id })}
              className={`p-3 rounded-md border text-left transition-colors duration-150 disabled:opacity-55 ${
                active
                  ? 'bg-nexus-elevated border-nexus-borderStrong ring-1 ring-[var(--ring-focus)]/15'
                  : 'bg-nexus-surface border-nexus-border hover:bg-nexus-elevated/60 hover:border-nexus-borderStrong'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 font-medium text-nexus-text">
                  <Icon className="h-4 w-4 text-nexus-muted" strokeWidth={1.75} />
                  {opt.label}
                </span>
                {status === 'healthy' || status === 'configured' ? (
                  <CheckCircle2 className="h-3.5 w-3.5 text-[var(--status-positive)] shrink-0" strokeWidth={1.75} />
                ) : status === 'unreachable' ? (
                  <XCircle className="h-3.5 w-3.5 text-[var(--status-critical)] shrink-0" strokeWidth={1.75} />
                ) : (
                  <AlertTriangle className="h-3.5 w-3.5 text-[var(--status-warning)] shrink-0" strokeWidth={1.75} />
                )}
              </div>
              <div className="mt-1.5 flex items-center justify-between text-[11px] text-nexus-muted">
                <span>{statusLabel}</span>
                {active && (
                  <span className="font-mono text-nexus-text uppercase text-[10px] font-medium">Active</span>
                )}
              </div>
            </button>
          );
        })}
      </div>

      {/* Active summary row (hairline separated, no nested card box) */}
      <div className="py-3.5 border-y border-nexus-border flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-0.5 min-w-0">
          <div className="text-nexus-text font-medium">
            Effective Runtime:{' '}
            <span className="font-mono text-nexus-text">
              {config.effective_provider} / {config.effective_model}
            </span>
          </div>
          <div className="text-nexus-muted text-[11px]">{config.details}</div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <StatusBadge
            hideIcon
            status={
              config.status === 'healthy'
                ? 'HEALTHY'
                : config.status === 'configured'
                ? 'CONFIGURED'
                : config.status === 'unreachable'
                ? 'UNREACHABLE'
                : 'MISSING KEY'
            }
          />
          <Button variant="secondary" size="sm" onClick={onRefresh} disabled={saving}>
            <RefreshCw className="h-3 w-3" strokeWidth={1.75} /> Probe
          </Button>
        </div>
      </div>

      {/* Ollama Config section */}
      <div className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <span className="font-semibold text-nexus-text inline-flex items-center gap-1.5">
            <Cpu className="h-3.5 w-3.5 text-nexus-muted" strokeWidth={1.75} /> Local Ollama Settings
          </span>
          <span className="font-mono text-[10px] text-nexus-muted tabular-nums">
            {config.providers.ollama.models.length > 0
              ? `${config.providers.ollama.models.length} installed`
              : config.providers.ollama.reachable
              ? '0 pulled'
              : 'Offline'}
          </span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 items-end">
          <div>
            <label htmlFor="ollama-url" className="block text-[11px] text-nexus-muted mb-1">
              Ollama Base URL
            </label>
            <Input
              id="ollama-url"
              value={customOllamaUrl}
              onChange={(e) => setCustomOllamaUrl(e.target.value)}
              placeholder="http://localhost:11434"
              disabled={!canEdit}
            />
          </div>
          <div>
            <label htmlFor="ollama-model-select" className="block text-[11px] text-nexus-muted mb-1">
              Model
            </label>
            <Select
              id="ollama-model-select"
              value={customOllamaModel}
              onChange={(e) => setCustomOllamaModel(e.target.value)}
              disabled={!canEdit}
            >
              {ollamaModels.map((m) => (
                <option key={m} value={m}>
                  {m} {config.providers.ollama.models.includes(m) ? '(installed)' : '(recommended)'}
                </option>
              ))}
            </Select>
          </div>
          <Button
            variant="secondary"
            size="sm"
            disabled={saving || !canEdit}
            onClick={() =>
              onUpdate({
                ollama_base_url: customOllamaUrl,
                ollama_model: customOllamaModel,
              })
            }
          >
            Save Ollama Config
          </Button>
        </div>
      </div>

      {/* Cloud Config section */}
      <div className="pt-4 border-t border-nexus-border space-y-3">
        <div className="font-semibold text-nexus-text inline-flex items-center gap-1.5">
          <Cloud className="h-3.5 w-3.5 text-nexus-muted" strokeWidth={1.75} /> Cloud Provider Configuration
        </div>
        <div className="flex flex-wrap gap-1.5">
          {Object.values(config.providers.cloud.providers).map((cp) => (
            <span
              key={cp.provider}
              className={`px-2 py-0.5 rounded border text-[10px] font-mono inline-flex items-center gap-1 ${
                cp.configured
                  ? 'bg-[var(--status-positive-bg)] border-[var(--status-positive-border)] text-[var(--status-positive)]'
                  : 'bg-nexus-elevated border-nexus-border text-nexus-muted'
              }`}
            >
              {cp.label}: {cp.configured ? 'Key Set' : `Missing ${cp.env_var}`}
            </span>
          ))}
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 items-end">
          <div>
            <label htmlFor="cloud-provider-select" className="block text-[11px] text-nexus-muted mb-1">
              Cloud Provider
            </label>
            <Select
              id="cloud-provider-select"
              value={config.cloud_provider}
              disabled={saving || !canEdit}
              onChange={(e) => {
                const next = e.target.value as CloudProviderId;
                const nextDefault = config.providers.cloud.providers[next]?.default_model || '';
                setCustomCloudModel(nextDefault);
                onUpdate({ cloud_provider: next, cloud_model: nextDefault });
              }}
            >
              {Object.values(config.providers.cloud.providers).map((cp) => (
                <option key={cp.provider} value={cp.provider}>
                  {cp.label} {cp.configured ? '(configured)' : '(key missing)'}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label htmlFor="cloud-model-select" className="block text-[11px] text-nexus-muted mb-1">
              Cloud Model
            </label>
            <Select
              id="cloud-model-select"
              value={customCloudModel}
              onChange={(e) => setCustomCloudModel(e.target.value)}
              disabled={!canEdit}
            >
              {cloudModels.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </Select>
          </div>
          <Button
            variant="secondary"
            size="sm"
            disabled={saving || !canEdit}
            onClick={() => onUpdate({ cloud_model: customCloudModel })}
          >
            Save Cloud Model
          </Button>
        </div>
      </div>

      {/* Fallback Toggle */}
      <label className="pt-4 border-t border-nexus-border flex items-center justify-between gap-4 cursor-pointer">
        <div>
          <div className="font-medium text-nexus-text">Allow Automatic Fallback to Demo Mode</div>
          <div className="text-[11px] text-nexus-muted mt-0.5">
            When disabled (recommended for live verification), unreachable Ollama or missing cloud keys return explicit errors instead of falling back.
          </div>
        </div>
        <input
          type="checkbox"
          checked={config.allow_fallback}
          disabled={saving || !canEdit}
          onChange={(e) => onUpdate({ allow_fallback: e.target.checked })}
          className="h-4 w-4 rounded border-nexus-border shrink-0"
        />
      </label>

      {!canEdit && (
        <div className="text-[11px] text-[var(--status-warning)]">
          Sign in as <strong>ADMIN</strong> or <strong>ANALYST</strong> to change runtime LLM mode or model preferences.
        </div>
      )}
    </div>
  );
};
