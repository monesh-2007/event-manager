/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#231942',
        paper: '#EEF1F7',
        line: '#D6DBE8',
        muted: '#5E6482',
        spot: { DEFAULT: '#D92B67', soft: '#FCE4EC' },
        ok: { DEFAULT: '#176F5C', soft: '#DDF3EC' },
        warn: { DEFAULT: '#9A5B00', soft: '#FFF0D1' },
        bad: { DEFAULT: '#B02A2A', soft: '#FBE3E3' },
      },
      fontFamily: {
        display: ['"Bricolage Grotesque"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        body: ['"Instrument Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
