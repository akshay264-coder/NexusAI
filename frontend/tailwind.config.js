/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        nexus: {
          bg: "#0B0F17",
          card: "#111827",
          cardHover: "#162032",
          border: "#1F2937",
          accent: "#2563EB",
          accentHover: "#1D4ED8",
          electric: "#38BDF8",
          textPrimary: "#F8FAFC",
          textSecondary: "#94A3B8",
          success: "#10B981",
          warning: "#F59E0B",
          danger: "#EF4444",
        }
      }
    },
  },
  plugins: [],
}
