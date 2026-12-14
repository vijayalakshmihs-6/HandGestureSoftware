/** Colours come from CSS variables in src/styles/tokens.css — edit the palette (light + dark) there. */
const c = (n) => `rgb(var(--c-${n}) / <alpha-value>)`;
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: c('bg'), surface: c('surface'), 'surface-2': c('surface-2'), line: c('line'),
        ink: c('ink'), muted: c('muted'), subtle: c('subtle'),
        accent: c('accent'), 'accent-ink': c('accent-ink'), 'accent-soft': c('accent-soft'),
        hud: c('hud'), series: c('series'), success: c('success'), warning: c('warning'), danger: c('danger'),
      },
      fontFamily: { sans: ['"IBM Plex Sans"', 'system-ui', 'sans-serif'] },
      borderRadius: { card: '12px' },
    },
  },
  plugins: [],
};
