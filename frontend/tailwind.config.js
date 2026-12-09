/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#F4F4F6',
        paper: '#08080A',
        line: 'rgba(255, 255, 255, 0.10)',
        muted: '#A1A1AA',
        spot: { DEFAULT: '#E6FF33', soft: 'rgba(230, 255, 51, 0.12)' },
        ok: { DEFAULT: '#34D399', soft: 'rgba(52, 211, 153, 0.12)' },
        warn: { DEFAULT: '#FACC15', soft: 'rgba(250, 204, 21, 0.12)' },
        bad: { DEFAULT: '#FB7185', soft: 'rgba(251, 113, 133, 0.12)' },
      },
      fontFamily: {
        display: ['"Plus Jakarta Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        body: ['"Plus Jakarta Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
