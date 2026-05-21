import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0b0f17",
        panel: "#111826",
        panel2: "#1a2233",
        edge: "#243149",
        ink: "#e6eefb",
        muted: "#7b8aa6",
        pt: "#1abc9c",
        es: "#e74c3c",
        accent: "#3aa0ff",
        ok: "#2ecc71",
        warn: "#f39c12",
        danger: "#ff5577",
      },
      fontFamily: {
        sans: [
          "Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto",
          "Helvetica Neue", "Arial", "sans-serif",
        ],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      boxShadow: {
        card: "0 1px 0 rgba(255,255,255,0.04) inset, 0 12px 30px -12px rgba(0,0,0,0.6)",
      },
    },
  },
  plugins: [],
} satisfies Config;
