import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';

export type ThemeMode = 'light' | 'dark';

export interface ChartTheme {
  gridStroke: string;
  axisTick: string;
  tooltipBg: string;
  tooltipBorder: string;
  tooltipText: string;
  primary: string;
  secondary: string;
  positive: string;
  warning: string;
  critical: string;
  purple: string;
  graphBg: string;
  graphDot: string;
}

interface ThemeContextValue {
  theme: ThemeMode;
  setTheme: (mode: ThemeMode) => void;
  toggleTheme: () => void;
  chartTheme: ChartTheme;
}

const STORAGE_KEY = 'nexusai_theme';

const buildChartTheme = (mode: ThemeMode): ChartTheme =>
  mode === 'dark'
    ? {
        gridStroke: '#243247',
        axisTick: '#64748B',
        tooltipBg: '#111926',
        tooltipBorder: '#243247',
        tooltipText: '#F1F5F9',
        primary: '#60A5FA',
        secondary: '#64748B',
        positive: '#10B981',
        warning: '#F59E0B',
        critical: '#EF4444',
        purple: '#475569',
        graphBg: '#0B111A',
        graphDot: '#243247',
      }
    : {
        gridStroke: '#E2E8F0',
        axisTick: '#64748B',
        tooltipBg: '#FFFFFF',
        tooltipBorder: '#E2E8F0',
        tooltipText: '#0F172A',
        primary: '#0F4C81',
        secondary: '#64748B',
        positive: '#059669',
        warning: '#B45309',
        critical: '#DC2626',
        purple: '#94A3B8',
        graphBg: '#F6F7F9',
        graphDot: '#CBD5E1',
      };

const ThemeContext = createContext<ThemeContextValue>({
  theme: 'light',
  setTheme: () => {},
  toggleTheme: () => {},
  chartTheme: buildChartTheme('light'),
});

function readStoredTheme(): ThemeMode {
  try {
    const val = localStorage.getItem(STORAGE_KEY);
    return val === 'dark' ? 'dark' : 'light';
  } catch {
    return 'light';
  }
}

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [theme, setThemeState] = useState<ThemeMode>(readStoredTheme);

  const applyTheme = (mode: ThemeMode) => {
    if (typeof document !== 'undefined') {
      document.documentElement.dataset.theme = mode;
      document.documentElement.classList.toggle('dark', mode === 'dark');
      const meta = document.querySelector('meta[name="color-scheme"]');
      if (meta) meta.setAttribute('content', mode);
    }
    try {
      localStorage.setItem(STORAGE_KEY, mode);
    } catch {
      // ignore storage errors
    }
  };

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  useEffect(() => {
    const onStorage = (ev: StorageEvent) => {
      if (ev.key === STORAGE_KEY) {
        setThemeState(ev.newValue === 'dark' ? 'dark' : 'light');
      }
    };
    window.addEventListener('storage', onStorage);
    return () => window.removeEventListener('storage', onStorage);
  }, []);

  const value = useMemo<ThemeContextValue>(
    () => ({
      theme,
      setTheme: (mode) => setThemeState(mode),
      toggleTheme: () => setThemeState((prev) => (prev === 'light' ? 'dark' : 'light')),
      chartTheme: buildChartTheme(theme),
    }),
    [theme]
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
};

export function useTheme(): ThemeContextValue {
  return useContext(ThemeContext);
}
