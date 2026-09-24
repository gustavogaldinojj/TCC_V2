/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        forest: {
          50: "#f0fdf4",
          100: "#dcfce7",
          500: "#22c55e",
          600: "#16a34a",
          700: "#15803d",
          900: "#14532d",
        },
        sky: {
          600: "#0284c7",
          700: "#0369a1",
        },
        earth: {
          800: "#3f2f1e",
        },
      },
    },
  },
  plugins: [],
};
