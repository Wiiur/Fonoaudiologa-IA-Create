/** @type {import('tailwindcss').Config} */
/*
 * Vox UI foundation (Phase 2A) — portal system "B" promoted to the whole app.
 *
 * Brand tokens (exact names): ink, pine, pine-dark, coral, ochre, mist,
 * sage, line, ink-soft. Coral is reserved for ONE primary CTA per view;
 * ochre is focus/graphic accent only (never body text — contrast).
 *
 * Legacy palette remaps so not-yet-edited pages re-skin without edits:
 *   stone            -> green-grey anchored on ink/mist
 *   indigo, sky, blue-> info blue-grey anchored on #2E5E8C
 *   emerald          -> pine scale
 *   rose, red        -> danger scale anchored on #A63A2E
 *   amber            -> ochre/warning scale (dark steps for text)
 *   gray/slate/zinc/neutral -> stone scale; teal/green -> pine scale
 * Arbitrary hex in pages (e.g. #D46F54) is NOT affected — later phases
 * replace those per page.
 */

const stone = {
  50: "#F7FAF8",
  100: "#EEF3F0", // mist
  200: "#D8E0DA", // line
  300: "#B9C8BE",
  400: "#64766B",
  500: "#46524D", // ink-soft
  600: "#37443E",
  700: "#2A3831",
  800: "#1E2F28",
  900: "#173F35", // ink
  950: "#0F2B24",
};

const info = {
  50: "#EFF4F8",
  100: "#DCE8F1",
  200: "#B9D0E2",
  300: "#8FB0CC",
  400: "#5F8AB0",
  500: "#3E6E99",
  600: "#2E5E8C",
  700: "#274E74",
  800: "#1F3F5D",
  900: "#183147",
  950: "#102233",
};

const pineScale = {
  50: "#EAF4F1",
  100: "#DCE8E1", // sage
  200: "#AED3C6",
  300: "#7AB5A4",
  400: "#45937F",
  500: "#1E7F6A",
  600: "#0E6B5C", // pine
  700: "#0A5549", // pine-dark
  800: "#084237",
  900: "#06332B",
  950: "#04241E",
};

const danger = {
  50: "#FAF0EE",
  100: "#F3DAD5",
  200: "#E5B3AA",
  300: "#D18377",
  400: "#BE5A4B",
  500: "#B44A3A",
  600: "#A63A2E",
  700: "#8A2F24",
  800: "#6E261D",
  900: "#541D16",
  950: "#3B130E",
};

const warning = {
  50: "#FCF3E2",
  100: "#F8E3BC",
  200: "#F2CC8A",
  300: "#E9A13B", // ochre (graphic/focus only)
  400: "#DD9226",
  500: "#C67F1B",
  600: "#A66A14",
  700: "#85550F",
  800: "#68420C",
  900: "#4D3109",
  950: "#352106",
};

module.exports = {
  darkMode: ["class"],
  content: ["./src/**/*.{js,jsx,ts,tsx}", "./public/index.html"],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          '"Atkinson Hyperlegible"',
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          '"Segoe UI"',
          "sans-serif",
        ],
        heading: [
          '"Bricolage Grotesque"',
          '"Atkinson Hyperlegible"',
          "ui-sans-serif",
          "system-ui",
          "sans-serif",
        ],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      // Radius system: controls 8px, cards 12px, dialogs/sheets 16px.
      // xl/2xl/3xl are capped so legacy rounded-2xl/3xl cards calm down.
      borderRadius: {
        sm: "6px",
        DEFAULT: "8px",
        md: "8px",
        lg: "12px",
        xl: "12px",
        "2xl": "16px",
        "3xl": "16px",
      },
      // Border OR shadow, never both: resting surfaces use borders;
      // shadows are near-flat and reserved for floating layers.
      boxShadow: {
        sm: "0 1px 2px rgb(23 63 53 / 0.04)",
        DEFAULT: "0 1px 2px rgb(23 63 53 / 0.05)",
        md: "0 4px 16px rgb(23 63 53 / 0.08)",
        lg: "0 16px 40px rgb(23 63 53 / 0.16)",
        xl: "0 16px 40px rgb(23 63 53 / 0.16)",
        "2xl": "0 24px 48px rgb(23 63 53 / 0.20)",
      },
      colors: {
        // Brand tokens (exact names)
        ink: "#173F35",
        pine: "#0E6B5C",
        "pine-dark": "#0A5549",
        coral: "#C7512F",
        ochre: "#E9A13B",
        mist: "#EEF3F0",
        sage: "#DCE8E1",
        line: "#D8E0DA",
        "ink-soft": "#46524D",

        // Legacy palette remaps (re-skin unedited pages)
        stone,
        gray: stone,
        slate: stone,
        zinc: stone,
        neutral: stone,
        indigo: info,
        sky: info,
        blue: info,
        emerald: pineScale,
        teal: pineScale,
        green: pineScale,
        rose: danger,
        red: danger,
        amber: warning,

        // shadcn semantic tokens (values in src/index.css)
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        card: {
          DEFAULT: "hsl(var(--card))",
          foreground: "hsl(var(--card-foreground))",
        },
        popover: {
          DEFAULT: "hsl(var(--popover))",
          foreground: "hsl(var(--popover-foreground))",
        },
        primary: {
          DEFAULT: "hsl(var(--primary))",
          foreground: "hsl(var(--primary-foreground))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary))",
          foreground: "hsl(var(--secondary-foreground))",
        },
        muted: {
          DEFAULT: "hsl(var(--muted))",
          foreground: "hsl(var(--muted-foreground))",
        },
        accent: {
          DEFAULT: "hsl(var(--accent))",
          foreground: "hsl(var(--accent-foreground))",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive))",
          foreground: "hsl(var(--destructive-foreground))",
        },
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        chart: {
          1: "hsl(var(--chart-1))",
          2: "hsl(var(--chart-2))",
          3: "hsl(var(--chart-3))",
          4: "hsl(var(--chart-4))",
          5: "hsl(var(--chart-5))",
        },
      },
      keyframes: {
        "accordion-down": {
          from: { height: "0" },
          to: { height: "var(--radix-accordion-content-height)" },
        },
        "accordion-up": {
          from: { height: "var(--radix-accordion-content-height)" },
          to: { height: "0" },
        },
      },
      animation: {
        "accordion-down": "accordion-down 0.2s ease-out",
        "accordion-up": "accordion-up 0.2s ease-out",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};
