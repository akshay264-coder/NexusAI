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
        gridStroke: '#27272A',
        axisTick: '#71717A',
        tooltipBg: '#111113',
        tooltipBorder: '#27272A',
        tooltipText: '#F4F4F5',
        primary: '#E4E4E7',
        secondary: '#71717A',
        positive: '#10B981',
        warning: '#D97706',
        critical: '#EF4444',
        purple: '#52525B',
        graphBg: '#0A0A0B',
        graphDot: '#27272A',
      }
    : {
        gridStroke: '#E4E4E7',
        axisTick: '#71717A',
        tooltipBg: '#FFFFFF',
        tooltipBorder: '#E4E4E7',
        tooltipText: '#18181B',
        primary: '#18181B',
        secondary: '#71717A',
        positive: '#059669',
        warning: '#B45309',
        critical: '#DC2626',
        purple: '#A1A1AA',
        graphBg: '#FAFAFA',
        graphDot: '#D4D4D8',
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
