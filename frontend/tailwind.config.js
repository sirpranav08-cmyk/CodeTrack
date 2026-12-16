/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#17172B',
          900: '#1B2545',
          800: '#222F57',
          700: '#244D85',
          500: '#3677C8',
        },
      },
    },
  },
  plugins: [],
}
