/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#EAF7FB',
          100: '#D8EFF6',
          200: '#B9E1ED',
          500: '#3D9CBE',
          600: '#1C6F8A',
          700: '#155D74',
          800: '#104A5D',
          900: '#0B3948',
        },
        delmat: {
          lime: '#A3C633',
          limeSoft: '#F2F9DD',
          cyan: '#3D9CBE',
          teal: '#1C6F8A',
        }
      }
    },
  },
  plugins: [],
}
