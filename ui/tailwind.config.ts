import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        strata: {
          bg: "#0f1419",
          panel: "#1a2332",
          border: "#2d3a4f",
          accent: "#3b82f6",
          success: "#22c55e",
          warn: "#eab308",
          danger: "#ef4444",
        },
      },
    },
  },
  plugins: [],
};

export default config;
