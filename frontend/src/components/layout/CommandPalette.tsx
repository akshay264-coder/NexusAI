import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Search,
  ArrowRight,
  Sun,
  Moon,
  LogIn,
  X,
  Sparkles,
  Cpu,
  Cloud,
  Upload,
  GitCompare,
  Download,
  History,
} from 'lucide-react';
import { LLMMode, NavTab, SynthesisRunSummary } from '../../types';
import { api } from '../../services/api';
import { NAV_ITEMS } from './Sidebar';
import { useTheme } from '../../context/ThemeContext';

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  onNavigate: (tab: NavTab) => void;
  onOpenAuth: () => void;
  canSwitchLLM?: boolean;
  onSwitchLLMMode?: (mode: LLMMode) => void;
  onOpenRun?: (runId: string) => void;
  onExportLatest?: (format: 'pdf' | 'md' | 'csv') => void;
}

interface PaletteAction {
  id: string;
  group: string;
  label: string;
  subtitle: string;
  icon: React.ComponentType<{ className?: string; strokeWidth?: string | number }>;
  disabled?: boolean;
  run: () => void;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  open,
  onClose,
  onNavigate,
  onOpenAuth,
  canSwitchLLM = false,
  onSwitchLLMMode,
  onOpenRun,
  onExportLatest,
}) => {
  const [query, setQuery] = useState('');
  const [activeIndex, setActiveIndex] = useState(0);
  const [recentRuns, setRecentRuns] = useState<SynthesisRunSummary[]>([]);
  const dlgRef = useRef<HTMLDialogElement | null>(null);
  const { theme, toggleTheme } = useTheme();

  useEffect(() => {
    const dlg = dlgRef.current;
    if (!dlg) return;
    if (open) {
      setQuery('');
      setActiveIndex(0);
      if (!dlg.open) {
        if (typeof dlg.showModal === 'function') dlg.showModal();
        else dlg.setAttribute('open', '');
      }
      if (typeof api.fetchSynthesisRuns === 'function') {
        api
          .fetchSynthesisRuns(undefined, 5)
          .then((runs) => setRecentRuns(Array.isArray(runs) ? runs : []))
          .catch(() => setRecentRuns([]));
      }
    } else if (dlg.open || dlg.hasAttribute('open')) {
      if (typeof dlg.close === 'function') dlg.close();
      else dlg.removeAttribute('open');
    }
  }, [open]);

  const actions = useMemo<PaletteAction[]>(() => {
    const q = query.trim().toLowerCase();

    const navActions: PaletteAction[] = NAV_ITEMS.map((item) => ({
      id: `nav-${item.id}`,
      group: 'Workspaces',
      label: item.label,
      subtitle: `${item.group} · ${item.description}`,
      icon: item.icon,
      run: () => {
        onNavigate(item.id);
        onClose();
      },
    }));

    const llmActions: PaletteAction[] = onSwitchLLMMode
      ? [
          {
            id: 'llm-demo',
            group: 'LLM Mode',
            label: 'Switch to Demo Mode',
            subtitle: canSwitchLLM ? 'Deterministic grounded synthesis (no API key)' : 'Sign in as ADMIN/ANALYST to switch',
            icon: Sparkles,
            disabled: !canSwitchLLM,
            run: () => {
              onSwitchLLMMode('demo');
              onClose();
            },
          },
          {
            id: 'llm-ollama',
            group: 'LLM Mode',
            label: 'Switch to Local (Ollama)',
            subtitle: canSwitchLLM ? 'Zero-cost local model inference' : 'Sign in as ADMIN/ANALYST to switch',
            icon: Cpu,
            disabled: !canSwitchLLM,
            run: () => {
              onSwitchLLMMode('ollama');
              onClose();
            },
          },
          {
            id: 'llm-cloud',
            group: 'LLM Mode',
            label: 'Switch to Free Cloud',
            subtitle: canSwitchLLM ? 'Gemini / Groq / OpenAI via configured key' : 'Sign in as ADMIN/ANALYST to switch',
            icon: Cloud,
            disabled: !canSwitchLLM,
            run: () => {
              onSwitchLLMMode('cloud');
              onClose();
            },
          },
        ]
      : [];

    const quickActions: PaletteAction[] = [
      {
        id: 'qa-upload',
        group: 'Quick Actions',
        label: 'Jump to Data Upload',
        subtitle: 'Preview and ingest CSV, JSON, or PDF files',
        icon: Upload,
        run: () => {
          onNavigate('data-sources');
          onClose();
        },
      },
      {
        id: 'qa-compare',
        group: 'Quick Actions',
        label: 'Compare Snapshots',
        subtitle: 'Open Scenario Lab snapshot comparison',
        icon: GitCompare,
        run: () => {
          onNavigate('scenarios');
          onClose();
        },
      },
      ...(onExportLatest
        ? (['pdf', 'md', 'csv'] as const).map((fmt) => ({
            id: `qa-export-${fmt}`,
            group: 'Quick Actions',
            label: `Export Latest Report (${fmt.toUpperCase()})`,
            subtitle: `Download executive risk brief as .${fmt}`,
            icon: Download,
            run: () => {
              onExportLatest(fmt);
              onClose();
            },
          }))
        : []),
    ];

    const runActions: PaletteAction[] = onOpenRun
      ? recentRuns.slice(0, 5).map((r) => ({
          id: `run-${r.id}`,
          group: 'Recent Synthesis Runs',
          label: r.title,
          subtitle: `${r.llm_mode} · ${r.model} · ${r.status}`,
          icon: History,
          run: () => {
            onOpenRun(r.id);
            onClose();
          },
        }))
      : [];

    const utilActions: PaletteAction[] = [
      {
        id: 'util-theme',
        group: 'Appearance & Account',
        label: theme === 'light' ? 'Switch to Dark Mode' : 'Switch to Light Mode',
        subtitle: 'Toggle workspace color theme',
        icon: theme === 'light' ? Moon : Sun,
        run: () => {
          toggleTheme();
          onClose();
        },
      },
      {
        id: 'util-auth',
        group: 'Appearance & Account',
        label: 'Open Authentication / Account Modal',
        subtitle: 'Sign in, register, or review bootstrap status',
        icon: LogIn,
        run: () => {
          onClose();
          onOpenAuth();
        },
      },
    ];

    const all = [...navActions, ...llmActions, ...quickActions, ...runActions, ...utilActions];
    if (!q) return all;
    return all.filter(
      (a) =>
        a.label.toLowerCase().includes(q) ||
        a.subtitle.toLowerCase().includes(q) ||
        a.group.toLowerCase().includes(q)
    );
  }, [query, theme, recentRuns, canSwitchLLM, toggleTheme, onNavigate, onOpenAuth, onSwitchLLMMode, onOpenRun, onExportLatest, onClose]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  if (!open) return null;

  const groupedOrder: string[] = [];
  const groupedMap = new Map<string, Array<{ action: PaletteAction; flatIndex: number }>>();
  actions.forEach((action, flatIndex) => {
    if (!groupedMap.has(action.group)) {
      groupedOrder.push(action.group);
      groupedMap.set(action.group, []);
    }
    groupedMap.get(action.group)!.push({ action, flatIndex });
  });

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setActiveIndex((i) => Math.min(actions.length - 1, i + 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActiveIndex((i) => Math.max(0, i - 1));
    } else if (e.key === 'Enter' && actions[activeIndex] && !actions[activeIndex].disabled) {
      e.preventDefault();
      actions[activeIndex].run();
    }
  };

  return (
    <dialog
      ref={dlgRef}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onKeyDown={handleKeyDown}
      style={{ boxShadow: 'var(--shadow-popover)' }}
      aria-labelledby="cmd-palette-title"
      className="rounded-lg bg-nexus-surface border border-nexus-border text-nexus-text w-full max-w-lg p-0 overflow-hidden"
    >
      <div className="flex items-center gap-2.5 px-3.5 py-2.5 border-b border-nexus-border">
        <Search className="h-4 w-4 text-nexus-muted shrink-0" strokeWidth={1.75} aria-hidden="true" />
        <input
          id="cmd-palette-title"
          type="search"
          autoFocus
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Jump to workspace, switch LLM mode, export, or open recent run..."
          className="w-full bg-transparent text-sm text-nexus-text placeholder:text-nexus-muted focus:outline-none"
        />
        <button
          type="button"
          onClick={onClose}
          className="p-1 rounded text-nexus-muted hover:text-nexus-text"
          aria-label="Close quick jump"
        >
          <X className="h-4 w-4" strokeWidth={1.75} />
        </button>
      </div>

      <div className="max-h-96 overflow-y-auto p-1.5 space-y-2">
        {actions.length === 0 ? (
          <div className="py-8 text-center text-xs text-nexus-muted">
            No matching workspaces or commands found.
          </div>
        ) : (
          groupedOrder.map((groupName) => (
            <div key={groupName} className="space-y-0.5">
              <div className="px-2.5 pt-1 pb-0.5 text-[10px] font-medium uppercase tracking-wider text-nexus-muted">
                {groupName}
              </div>
              {groupedMap.get(groupName)!.map(({ action, flatIndex }) => {
                const Icon = action.icon;
                const isSelected = flatIndex === activeIndex;
                return (
                  <button
                    key={action.id}
                    type="button"
                    disabled={action.disabled}
                    onMouseEnter={() => setActiveIndex(flatIndex)}
                    onClick={action.run}
                    className={`w-full flex items-center justify-between gap-3 px-2.5 py-2 rounded-md text-left transition-colors duration-150 disabled:opacity-50 ${
                      isSelected ? 'bg-nexus-elevated' : 'hover:bg-nexus-elevated/60'
                    }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <Icon className="h-4 w-4 text-nexus-muted shrink-0" strokeWidth={1.75} />
                      <div className="min-w-0">
                        <div className="text-[13px] font-medium text-nexus-text truncate">{action.label}</div>
                        <div className="text-[11px] text-nexus-muted truncate">{action.subtitle}</div>
                      </div>
                    </div>
                    <ArrowRight className="h-3.5 w-3.5 text-nexus-muted shrink-0" strokeWidth={1.75} />
                  </button>
                );
              })}
            </div>
          ))
        )}
      </div>
    </dialog>
  );
};
