import React from 'react';
import {
  Menu,
  Database,
  CheckCircle2,
  AlertCircle,
  UserCheck,
  LogOut,
  LogIn,
  Search,
  Sun,
  Moon,
  ChevronRight,
} from 'lucide-react';
import { HealthStatus, LLMConfigSnapshot, LLMMode } from '../../types';
import { AuthUser } from '../auth/AuthModal';
import { useTheme } from '../../context/ThemeContext';
import { CompactLLMModeSwitcher } from '../llm/LLMModeSwitcher';

interface HeaderProps {
  health: HealthStatus | null;
  backendOnline: boolean;
  activeTabTitle: string;
  activeGroup?: string;
  activeDescription?: string;
  onOpenMobileMenu: () => void;
  onOpenCommandPalette?: () => void;
  user: AuthUser | null;
  onOpenAuth: () => void;
  onLogout: () => void;
  llmConfig?: LLMConfigSnapshot | null;
  llmSaving?: boolean;
  canSwitchLLM?: boolean;
  onSwitchLLMMode?: (mode: LLMMode) => void;
  onOpenSettings?: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  health,
  backendOnline,
  activeTabTitle,
  activeGroup = 'WORKSPACES',
  activeDescription,
  onOpenMobileMenu,
  onOpenCommandPalette,
  user,
  onOpenAuth,
  onLogout,
  llmConfig = null,
  llmSaving = false,
  canSwitchLLM = false,
  onSwitchLLMMode,
  onOpenSettings,
}) => {
  const { theme, toggleTheme } = useTheme();

  return (
    <header className="h-16 bg-nexus-surface/95 backdrop-blur-sm border-b border-nexus-border flex items-center justify-between px-4 sm:px-6 lg:px-8 sticky top-0 z-20 gap-3">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="p-2 rounded-lg text-nexus-muted hover:bg-nexus-hover hover:text-nexus-text lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>

        <div className="min-w-0">
          <div className="hidden sm:flex items-center gap-1 text-[11px] text-nexus-muted">
            <span>NexusAI</span>
            <ChevronRight className="h-3 w-3" aria-hidden="true" />
            <span className="font-mono uppercase tracking-wider text-[10px]">{activeGroup}</span>
            <ChevronRight className="h-3 w-3" aria-hidden="true" />
            <span className="text-nexus-text font-medium truncate">{activeTabTitle}</span>
          </div>
          <div className="flex items-baseline gap-2.5 min-w-0">
            <h1 className="text-base sm:text-lg font-semibold text-nexus-text tracking-tight shrink-0">
              {activeTabTitle}
            </h1>
            {activeDescription && (
              <span className="hidden 2xl:inline text-xs text-nexus-muted truncate">
                &mdash; {activeDescription}
              </span>
            )}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-2.5 shrink-0">
        {onSwitchLLMMode && llmConfig && (
          <CompactLLMModeSwitcher
            config={llmConfig}
            saving={llmSaving}
            canEdit={canSwitchLLM}
            onChangeMode={onSwitchLLMMode}
            onOpenSettings={onOpenSettings}
          />
        )}

        {onOpenCommandPalette && (
          <button
            type="button"
            onClick={onOpenCommandPalette}
            className="hidden md:inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-nexus-elevated hover:bg-nexus-hover border border-nexus-border text-xs text-nexus-muted hover:text-nexus-text transition-colors"
            aria-label="Open quick workspace search"
          >
            <Search className="h-3.5 w-3.5" />
            <span>Quick Jump</span>
            <kbd className="px-1.5 py-0.5 text-[10px] font-mono rounded bg-nexus-surface border border-nexus-border">
              Ctrl K
            </kbd>
          </button>
        )}

        <button
          type="button"
          onClick={toggleTheme}
          className="p-2 rounded-lg bg-nexus-elevated hover:bg-nexus-hover border border-nexus-border text-nexus-muted hover:text-nexus-text transition-colors"
          aria-label={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}
          title={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}
        >
          {theme === 'light' ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4 text-[var(--status-warning)]" />}
        </button>

        <div className="hidden xl:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-nexus-elevated border border-nexus-border text-xs">
          <Database className="h-3.5 w-3.5 text-nexus-accent" aria-hidden="true" />
          <span className="text-nexus-muted">API:</span>
          {backendOnline ? (
            <span className="text-[var(--status-positive)] flex items-center gap-1 font-medium">
              <CheckCircle2 className="h-3.5 w-3.5" />
              {health?.demo_mode ? 'Connected (Demo)' : 'Connected (Live)'}
            </span>
          ) : (
            <span className="text-[var(--status-critical)] flex items-center gap-1 font-medium">
              <AlertCircle className="h-3.5 w-3.5" />
              Unavailable
            </span>
          )}
        </div>

        {user ? (
          <div className="flex items-center gap-2">
            <span className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[var(--accent-soft)] border border-[var(--accent-soft-border)] text-xs text-nexus-accent font-medium">
              <UserCheck className="h-3.5 w-3.5" />
              <span className="max-w-[140px] truncate">{user.email}</span>
              <span className="font-mono text-[10px] opacity-80">({user.role})</span>
            </span>
            <button
              type="button"
              onClick={onLogout}
              className="px-2.5 py-1.5 rounded-lg bg-nexus-elevated hover:bg-nexus-hover border border-nexus-border text-xs text-nexus-text inline-flex items-center gap-1.5 transition-colors"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={onOpenAuth}
            className="px-3 py-1.5 rounded-lg bg-nexus-accent hover:bg-nexus-accentHover text-white text-xs font-medium inline-flex items-center gap-1.5 transition-colors shadow-sm"
          >
            <LogIn className="h-3.5 w-3.5" />
            <span>Sign In</span>
          </button>
        )}
      </div>
    </header>
  );
};
