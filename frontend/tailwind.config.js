/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        wp: {
          bg: "#F5F6F4",
          card: "#FFFFFF",
          text: "#030403",
          secondary: "#575B53",
          muted: "#AFC0C2",
          green: "#5BD62A",
          greenSoft: "#46DE67",
          border: "#E7EAE6",
        },
      },
      fontFamily: {
        sans: ["'Plus Jakarta Sans'", "'Inter'", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
