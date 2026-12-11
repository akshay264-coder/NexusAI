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
        gridStroke: '#1E293B',
        axisTick: '#94A3B8',
        tooltipBg: '#0F172A',
        tooltipBorder: '#334155',
        tooltipText: '#F8FAFC',
        primary: '#3B82F6',
        secondary: '#0EA5E9',
        positive: '#14B8A6',
        warning: '#F59E0B',
        critical: '#F87171',
        purple: '#A78BFA',
        graphBg: '#0B1220',
        graphDot: '#1E293B',
      }
    : {
        gridStroke: '#E2E8F0',
        axisTick: '#475569',
        tooltipBg: '#FFFFFF',
        tooltipBorder: '#CBD5E1',
        tooltipText: '#17243A',
        primary: '#2563EB',
        secondary: '#0284C7',
        positive: '#0D9488',
        warning: '#D97706',
        critical: '#DC5252',
        purple: '#7C3AED',
        graphBg: '#F8FAFC',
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
