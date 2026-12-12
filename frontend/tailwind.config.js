/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        obsidian: {
          950: "#070709",
          900: "#0c0d11",
          850: "#12131a",
          800: "#181a22",
          700: "#272935",
        },
        crimson: {
          50: "#fef2f2",
          100: "#fee2e2",
          500: "#ef4444",
          600: "#dc2626",
          700: "#b91c1c",
          800: "#991b1b",
          900: "#7f1d1d",
        },
        steel: {
          50: "#f8fafc",
          100: "#f4f4f5",
          200: "#e4e4e7",
          300: "#d4d4d8",
          400: "#a1a1aa",
          500: "#71717a",
          600: "#52525b",
        },
        navy: {
          900: "#0c0d11",
          800: "#181a22",
        },
      },
      boxShadow: {
        card: "0 1px 3px 0 rgb(9 9 11 / 0.05), 0 1px 2px -1px rgb(9 9 11 / 0.04)",
        elevated: "0 12px 32px -8px rgb(9 9 11 / 0.14)",
        crimsonGlow: "0 8px 24px -6px rgb(220 38 38 / 0.35)",
      },
    },
  },
  plugins: [],
};
