import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Search, ArrowRight, Sun, Moon, LogIn, X } from 'lucide-react';
import { NavTab } from '../../types';
import { NAV_ITEMS } from './Sidebar';
import { useTheme } from '../../context/ThemeContext';

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  onNavigate: (tab: NavTab) => void;
  onOpenAuth: () => void;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  open,
  onClose,
  onNavigate,
  onOpenAuth,
}) => {
  const [query, setQuery] = useState('');
  const dlgRef = useRef<HTMLDialogElement | null>(null);
  const { theme, toggleTheme } = useTheme();

  useEffect(() => {
    const dlg = dlgRef.current;
    if (!dlg) return;
    if (open) {
      setQuery('');
      if (!dlg.open) {
        if (typeof dlg.showModal === 'function') dlg.showModal();
        else dlg.setAttribute('open', '');
      }
    } else if (dlg.open || dlg.hasAttribute('open')) {
      if (typeof dlg.close === 'function') dlg.close();
      else dlg.removeAttribute('open');
    }
  }, [open]);

  const actions = useMemo(() => {
    const q = query.trim().toLowerCase();
    const navActions = NAV_ITEMS.map((item) => ({
      id: `nav-${item.id}`,
      label: item.label,
      subtitle: `${item.group} • ${item.description}`,
      icon: item.icon,
      run: () => {
        onNavigate(item.id);
        onClose();
      },
    }));

    const utilActions = [
      {
        id: 'util-theme',
        label: theme === 'light' ? 'Switch to Dark Mode' : 'Switch to Light Mode',
        subtitle: 'Appearance & contrast setting',
        icon: theme === 'light' ? Moon : Sun,
        run: () => {
          toggleTheme();
          onClose();
        },
      },
      {
        id: 'util-auth',
        label: 'Open Authentication / Account Modal',
        subtitle: 'Sign in, register, or review bootstrap status',
        icon: LogIn,
        run: () => {
          onClose();
          onOpenAuth();
        },
      },
    ];

    const all = [...navActions, ...utilActions];
    if (!q) return all;
    return all.filter(
      (a) => a.label.toLowerCase().includes(q) || a.subtitle.toLowerCase().includes(q)
    );
  }, [query, theme, toggleTheme, onNavigate, onOpenAuth, onClose]);

  if (!open) return null;

  return (
    <dialog
      ref={dlgRef}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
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
          placeholder="Jump to workspace, scenario lab, knowledge graph, or theme..."
          className="w-full bg-transparent text-sm text-nexus-text placeholder:text-nexus-muted focus:outline-none"
        />
        <button
          type="button"
          onClick={onClose}
          className="p-1 rounded text-nexus-muted hover:text-nexus-text"
          aria-label="Close quick jump"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="max-h-80 overflow-y-auto p-1.5 space-y-0.5">
        {actions.length === 0 ? (
          <div className="py-8 text-center text-xs text-nexus-muted">
            No matching workspaces or commands found.
          </div>
        ) : (
          actions.map((act) => {
            const Icon = act.icon;
            return (
              <button
                key={act.id}
                type="button"
                onClick={act.run}
                className="w-full flex items-center justify-between gap-3 px-2.5 py-2 rounded-md text-left hover:bg-nexus-elevated transition-colors duration-150"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <Icon className="h-4 w-4 text-nexus-muted shrink-0" strokeWidth={1.75} />
                  <div className="min-w-0">
                    <div className="text-[13px] font-medium text-nexus-text truncate">{act.label}</div>
                    <div className="text-[11px] text-nexus-muted truncate">{act.subtitle}</div>
                  </div>
                </div>
                <ArrowRight className="h-3.5 w-3.5 text-nexus-muted shrink-0" strokeWidth={1.75} />
              </button>
            );
          })
        )}
      </div>
    </dialog>
  );
};
