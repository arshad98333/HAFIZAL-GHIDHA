/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        gcc: {
          navy: "#163D50",
          teal: "#176451",
          sand: "#F4F5F1",
          gold: "#C4A35A",
          crimson: "#8B1E3F",
        },
      },
      fontFamily: {
        sans: ['"Source Sans 3 Variable"', '"Noto Sans Arabic Variable"', "system-ui", "sans-serif"],
        display: ['"Source Sans 3 Variable"', '"Noto Sans Arabic Variable"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
