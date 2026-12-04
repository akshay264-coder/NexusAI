import React from 'react';
import { Menu, Database, CheckCircle2, AlertCircle } from 'lucide-react';
import { HealthStatus } from '../../types';

interface HeaderProps {
  health: HealthStatus | null;
  backendOnline: boolean;
  activeTabTitle: string;
  onOpenMobileMenu: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  health,
  backendOnline,
  activeTabTitle,
  onOpenMobileMenu,
}) => {
  return (
    <header className="h-16 bg-[#0B0F17]/95 backdrop-blur-md border-b border-[#1F2937] flex items-center justify-between px-4 sm:px-8 sticky top-0 z-20">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="p-2 rounded-lg text-slate-300 hover:bg-[#111827] lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div className="min-w-0">
          <h1 className="text-base sm:text-lg font-semibold text-white tracking-tight truncate">
            {activeTabTitle}
          </h1>
          <p className="text-xs text-slate-400 truncate">
            Apex Global Technologies &bull; Financial &amp; Supply Chain Risk Intelligence
          </p>
        </div>
      </div>

      <div className="flex items-center gap-3 shrink-0">
        <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#111827] border border-[#1F2937] text-xs">
          <Database className="h-3.5 w-3.5 text-sky-400" />
          <span className="text-slate-300">API:</span>
          {backendOnline ? (
            <span className="text-emerald-400 flex items-center gap-1 font-medium">
              <CheckCircle2 className="h-3 w-3" />
              {health?.demo_mode ? 'Connected (Demo)' : 'Connected (Live)'}
            </span>
          ) : (
            <span className="text-rose-400 flex items-center gap-1 font-medium">
              <AlertCircle className="h-3 w-3" />
              Unavailable
            </span>
          )}
        </div>
      </div>
    </header>
  );
};
