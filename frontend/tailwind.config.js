/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      colors: {
        nexus: {
          canvas: "var(--bg-canvas)",
          surface: "var(--bg-surface)",
          elevated: "var(--bg-elevated)",
          hover: "var(--bg-hover)",
          border: "var(--border-subtle)",
          borderStrong: "var(--border-strong)",
          text: "var(--text-primary)",
          muted: "var(--text-secondary)",
          accent: "var(--accent-primary)",
          accentHover: "var(--accent-hover)",
          btnPrimary: "var(--btn-primary-bg)",
          btnPrimaryHover: "var(--btn-primary-hover)",
          btnPrimaryText: "var(--btn-primary-text)",
          positive: "var(--status-positive)",
          warning: "var(--status-warning)",
          critical: "var(--status-critical)",
        },
      },
      transitionDuration: {
        DEFAULT: '150ms',
      },
    },
  },
  plugins: [],
};
