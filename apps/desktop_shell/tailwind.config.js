/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        nova: {
          bg: "#0B0F14",
          surface: "#111827",
          soft: "#161B22",
          border: "rgba(255,255,255,0.08)",
          cyan: "#22D3EE",
          violet: "#8B5CF6",
          text: "#E5E7EB",
          muted: "#9CA3AF",
          danger: "#EF4444",
          warning: "#F59E0B",
          success: "#22C55E",
        },
      },
      boxShadow: {
        "nova-glow": "0 0 48px rgba(34, 211, 238, 0.14), 0 0 80px rgba(139, 92, 246, 0.10)",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "sans-serif"],
      },
    },
  },
  plugins: [],
};
