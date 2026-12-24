import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        canvas: "var(--cm-bg-canvas)",
        surface: "var(--cm-bg-surface)",
        muted: "var(--cm-bg-muted)",
        card: "var(--cm-bg-card)",
        borderSubtle: "var(--cm-border-subtle)",
        ink: {
          primary: "var(--cm-text-primary)",
          secondary: "var(--cm-text-secondary)",
          muted: "var(--cm-text-muted)",
        },
        brand: {
          purple: "var(--cm-brand-purple)",
          pink: "var(--cm-brand-pink)",
          orange: "var(--cm-brand-orange)",
          blue: "var(--cm-brand-blue)",
        },
      },
      fontFamily: {
        sans: ["var(--font-geist)", "var(--font-inter)", "system-ui", "sans-serif"],
        body: ["var(--font-inter)", "system-ui", "sans-serif"],
      },
      backgroundImage: {
        "brand-gradient": "var(--cm-gradient-brand)",
      },
      boxShadow: {
        card: "0 1px 2px 0 rgba(15, 23, 42, 0.05), 0 1px 3px 0 rgba(15, 23, 42, 0.04)",
      },
    },
  },
  plugins: [],
};

export default config;
