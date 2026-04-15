import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx}", "./components/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0f172a",
        paper: "#f8fafc",
        sand: "#e2d8c7",
        ember: "#c2410c",
        slate: "#334155",
      },
      boxShadow: {
        panel: "0 24px 70px rgba(15, 23, 42, 0.12)",
      },
    },
  },
  plugins: [],
};

export default config;

