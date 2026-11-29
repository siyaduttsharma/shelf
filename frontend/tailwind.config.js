/** Sanzo Wada #218 — Plum & Celadon */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#E5EAE0", // celadon-sage
        linen: "#FAF9F5", // card surface
        hairline: "#BDC8B9", // sage hairline
        plum: { DEFAULT: "#361D2E", soft: "#5A3A4F" },
        rust: "#C8552E",
        forest: "#3D5A42",
        ochre: "#C88D34",
      },
      fontFamily: {
        serif: ['"Newsreader"', "Georgia", "serif"],
        sans: ['"Inter"', "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      keyframes: {
        rise: { "0%": { opacity: "0", transform: "translateY(6px)" }, "100%": { opacity: "1", transform: "none" } },
      },
      animation: { rise: "rise 420ms ease-out both" },
    },
  },
  plugins: [],
};
