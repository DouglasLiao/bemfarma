import type { Config } from 'tailwindcss'

/**
 * BemFarma — Tailwind v3 config.
 * Strategy: hexadecimal color ramps support Tailwind features, including
 * opacity modifiers. Theme-dependent surface and semantic tokens
 * reference var(--...), so `bg-surface`, `text-text`, and related classes
 * respond to dark mode without `dark:` variants (CSS updates the variable).
 *
 * Tailwind v4: this file can be replaced by importing tokens.css and declaring
 * an `@theme inline { --color-magenta-60: var(--magenta-60); ... }` block.
 */
export default {
  content: ['./src/**/*.{ts,tsx,mdx}'],
  darkMode: ['selector', '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        magenta: {
          5: '#fff2f5', 10: '#ffddea', 20: '#ffb4cf', 30: '#ff87b2', 40: '#fd4496',
          50: '#d72d79', 60: '#ab2165', 70: '#731f44', 80: '#4f172e', 90: '#35101f'
        },
        blue: { 50: '#e9f1fd', 400: '#4f8df0', 500: '#2570de', 600: '#1c5abf' },
        amber: { 300: '#f8cd6b', 400: '#f3b73c', 500: '#e59b12', 600: '#b97a08' },
        neutral: {
          0: '#ffffff', 50: '#f5f8f8', 100: '#ebf0f1', 200: '#dce4e6', 300: '#c4d0d2',
          400: '#92a2a5', 500: '#6a7a7d', 600: '#4d5c5f', 700: '#364447', 800: '#212d2f', 900: '#0f1a1c'
        },
        // Medication package label classification
        tarja: { livre: '#0c7e53', generico: '#f2c200', vermelha: '#c0392b', preta: '#1c1c1c' },
        // Semantic colors
        success: '#0fa463', warning: '#c9800b', danger: '#d14343', info: '#2570de',
        // Theme-aware surfaces (opacity modifiers are not supported)
        bg: 'var(--bg)',
        surface: 'var(--surface)',
        'surface-2': 'var(--surface-2)',
        text: 'var(--text)',
        'text-muted': 'var(--text-muted)',
        border: 'var(--border)',
        'brand-ink': 'var(--brand-ink)',
        'on-brand': 'var(--on-brand)'
      },
      fontFamily: {
        display: ['"Plus Jakarta Sans"', 'system-ui', 'sans-serif'],
        body: ['"Mulish"', 'system-ui', '-apple-system', '"Segoe UI"', 'Roboto', 'sans-serif']
      },
      fontSize: {
        display: ['2.5rem', { lineHeight: '1.15' }],
        h1: ['1.875rem', { lineHeight: '1.15' }],
        h2: ['1.5rem', { lineHeight: '1.2' }],
        h3: ['1.188rem', { lineHeight: '1.3' }]
      },
      borderRadius: { sm: '8px', md: '12px', lg: '18px', pill: '999px' },
      boxShadow: {
        card: '0 1px 2px rgba(15,26,28,.04), 0 6px 20px rgba(53,16,31,.07)',
        pop: '0 10px 34px rgba(53,16,31,.16)'
      },
      minHeight: { tap: '44px' },
      minWidth: { tap: '44px' }
    }
  },
  plugins: []
} satisfies Config
