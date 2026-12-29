import React, { useEffect, useRef, useState } from 'react';
import {
  Menu,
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

function getInitials(user: AuthUser): string {
  const src = (user.full_name || user.email || 'U').trim();
  const parts = src.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  return src.slice(0, 2).toUpperCase();
}

export const Header: React.FC<HeaderProps> = ({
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
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!menuOpen) return;
    const onOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMenuOpen(false);
    };
    window.addEventListener('mousedown', onOutside);
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('mousedown', onOutside);
      window.removeEventListener('keydown', onKey);
    };
  }, [menuOpen]);

  return (
    <header className="h-14 bg-nexus-surface border-b border-nexus-border flex items-center justify-between px-4 sm:px-6 sticky top-0 z-20 gap-3 shrink-0">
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
          <span className="hidden sm:inline text-nexus-muted truncate">
            {activeGroup.charAt(0) + activeGroup.slice(1).toLowerCase()}
          </span>
          <ChevronRight
            className="hidden sm:inline h-3.5 w-3.5 text-nexus-muted/70 shrink-0"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          <h1 className="font-semibold text-nexus-text tracking-tight truncate">
            {activeTabTitle}
          </h1>
          {!backendOnline && (
            <span className="ml-1.5 text-[11px] font-medium text-[var(--status-critical)]">
              Offline
            </span>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2.5 shrink-0">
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
            className="hidden md:inline-flex items-center gap-2 px-2.5 py-1 rounded-md hover:bg-nexus-elevated text-xs text-nexus-muted hover:text-nexus-text transition-colors duration-150"
            aria-label="Open quick workspace search"
          >
            <Search className="h-3.5 w-3.5" strokeWidth={1.75} />
            <kbd className="text-[10px] font-mono text-nexus-muted">Ctrl K</kbd>
          </button>
        )}

        <button
          type="button"
          onClick={toggleTheme}
          className="p-1.5 rounded-md hover:bg-nexus-elevated text-nexus-muted hover:text-nexus-text transition-colors duration-150"
          aria-label={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}
          title={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}
        >
          {theme === 'light' ? (
            <Moon className="h-4 w-4" strokeWidth={1.75} />
          ) : (
            <Sun className="h-4 w-4" strokeWidth={1.75} />
          )}
        </button>

        {user ? (
          <div ref={menuRef} className="relative">
            <button
              type="button"
              onClick={() => setMenuOpen((o) => !o)}
              aria-haspopup="menu"
              aria-expanded={menuOpen}
              aria-label={`Account menu for ${user.email}`}
              title={`${user.email} (${user.role})`}
              className="h-8 w-8 rounded-full bg-nexus-btnPrimary text-nexus-btnPrimaryText text-xs font-semibold inline-flex items-center justify-center hover:bg-nexus-btnPrimaryHover transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring-focus)] focus-visible:ring-offset-1"
            >
              {getInitials(user)}
            </button>

            {menuOpen && (
              <div
                role="menu"
                style={{ boxShadow: 'var(--shadow-popover)' }}
                className="absolute right-0 mt-2 w-60 rounded-lg bg-nexus-surface border border-nexus-border py-2 z-50"
              >
                <div className="px-3.5 py-2 border-b border-nexus-border space-y-0.5">
                  <div className="text-xs font-medium text-nexus-text truncate">
                    {user.full_name}
                  </div>
                  <div className="text-[11px] text-nexus-muted truncate">
                    {user.email}
                  </div>
                  <div className="pt-1">
                    <span className="inline-block px-1.5 py-0.5 rounded bg-nexus-elevated font-mono text-[10px] font-medium text-nexus-text uppercase">
                      {user.role}
                    </span>
                  </div>
                </div>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenuOpen(false);
                    onLogout();
                  }}
                  className="w-full px-3.5 py-2 text-left text-xs text-nexus-text hover:bg-nexus-elevated inline-flex items-center gap-2 transition-colors duration-150"
                >
                  <LogOut className="h-3.5 w-3.5 text-nexus-muted" strokeWidth={1.75} />
                  <span>Sign out</span>
                </button>
              </div>
            )}
          </div>
        ) : (
          <button
            type="button"
            onClick={onOpenAuth}
            className="px-3 py-1.5 rounded-md bg-nexus-btnPrimary hover:bg-nexus-btnPrimaryHover text-nexus-btnPrimaryText text-xs font-medium inline-flex items-center gap-1.5 transition-colors duration-150"
          >
            <LogIn className="h-3.5 w-3.5" strokeWidth={1.75} />
            <span>Sign in</span>
          </button>
        )}
      </div>
    </header>
  );
};
