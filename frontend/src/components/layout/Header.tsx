import React from 'react';
import {
  Menu,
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
    <header className="h-[52px] bg-nexus-surface border-b border-nexus-border flex items-center justify-between px-4 sm:px-6 sticky top-0 z-20 gap-3 shrink-0">
      <div className="flex items-center gap-2.5 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="p-1.5 rounded-md text-nexus-muted hover:bg-nexus-elevated hover:text-nexus-text lg:hidden transition-colors duration-150"
          aria-label="Open navigation menu"
        >
          <Menu className="h-4 w-4" strokeWidth={1.75} />
        </button>

        <div className="flex items-center gap-1.5 min-w-0 text-[13px]">
          <span className="hidden sm:inline text-nexus-muted truncate">{activeGroup.charAt(0) + activeGroup.slice(1).toLowerCase()}</span>
          <ChevronRight className="hidden sm:inline h-3.5 w-3.5 text-nexus-muted shrink-0" strokeWidth={1.75} aria-hidden="true" />
          <h1 className="font-semibold text-nexus-text tracking-tight truncate">
            {activeTabTitle}
          </h1>
          <span
            className="hidden xl:inline-flex items-center gap-1.5 ml-2 px-1.5 py-0.5 rounded bg-nexus-elevated border border-nexus-border text-[10px] font-mono text-nexus-muted"
            title={backendOnline ? 'Backend API reachable' : 'Backend API unreachable'}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                backendOnline ? 'bg-[var(--status-positive)]' : 'bg-[var(--status-critical)]'
              }`}
              aria-hidden="true"
            />
            {backendOnline ? (health?.demo_mode ? 'DEMO' : 'LIVE') : 'OFFLINE'}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2 shrink-0">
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
            className="hidden md:inline-flex items-center gap-2 px-2.5 py-1 rounded-md bg-nexus-surface hover:bg-nexus-elevated border border-nexus-border text-xs text-nexus-muted hover:text-nexus-text transition-colors duration-150"
            aria-label="Open quick workspace search"
          >
            <Search className="h-3.5 w-3.5" strokeWidth={1.75} />
            <span>Search</span>
            <kbd className="px-1 py-0.2 text-[10px] font-mono rounded bg-nexus-elevated border border-nexus-border text-nexus-muted">
              Ctrl K
            </kbd>
          </button>
        )}

        <button
          type="button"
          onClick={toggleTheme}
          className="p-1.5 rounded-md hover:bg-nexus-elevated border border-transparent hover:border-nexus-border text-nexus-muted hover:text-nexus-text transition-colors duration-150"
          aria-label={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}
          title={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}
        >
          {theme === 'light' ? (
            <Moon className="h-4 w-4" strokeWidth={1.75} />
          ) : (
            <Sun className="h-4 w-4" strokeWidth={1.75} />
          )}
        </button>

        <div className="h-4 w-px bg-nexus-border hidden sm:block" aria-hidden="true" />

        {user ? (
          <div className="flex items-center gap-1.5">
            <span className="hidden md:inline-flex items-center gap-1.5 px-2 py-1 rounded-md bg-nexus-elevated border border-nexus-border text-xs text-nexus-text">
              <UserCheck className="h-3.5 w-3.5 text-nexus-muted" strokeWidth={1.75} />
              <span className="max-w-[140px] truncate">{user.email}</span>
              <span className="font-mono text-[10px] text-nexus-muted">{user.role}</span>
            </span>
            <button
              type="button"
              onClick={onLogout}
              className="px-2.5 py-1 rounded-md bg-nexus-surface hover:bg-nexus-elevated border border-nexus-border text-xs text-nexus-text inline-flex items-center gap-1.5 transition-colors duration-150"
            >
              <LogOut className="h-3.5 w-3.5" strokeWidth={1.75} />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={onOpenAuth}
            className="px-2.5 py-1 rounded-md bg-nexus-btnPrimary hover:bg-nexus-btnPrimaryHover text-nexus-btnPrimaryText text-xs font-medium inline-flex items-center gap-1.5 transition-colors duration-150"
          >
            <LogIn className="h-3.5 w-3.5" strokeWidth={1.75} />
            <span>Sign In</span>
          </button>
        )}
      </div>
    </header>
  );
};
