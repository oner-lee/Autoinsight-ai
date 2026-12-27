/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        navy: { 50: '#f0f5fa', 100: '#dce7f2', 200: '#b9cfe4', 500: '#2c5f8a', 600: '#1e4a70', 700: '#16395a', 800: '#0f2540', 900: '#0a1a30' },
        ok: '#16a34a',
        warn: '#ea580c',
        risk: '#dc2626'
      }
    }
  },
  plugins: []
}