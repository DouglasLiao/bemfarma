/**
 * BemFarma — Design Tokens (TypeScript)
 * Typed object for programmatic use. The visual source of truth is tokens.css;
 * surface roles (bg, surface, text...) respond to the theme through CSS, so
 * they are exposed as var(--...) instead of freezing light-theme values.
 */

export const palette = {
  magenta: {
    5: '#fff2f5', 10: '#ffddea', 20: '#ffb4cf', 30: '#ff87b2', 40: '#fd4496',
    50: '#d72d79', 60: '#ab2165', 70: '#731f44', 80: '#4f172e', 90: '#35101f'
  },
  blue: { 50: '#e9f1fd', 400: '#4f8df0', 500: '#2570de', 600: '#1c5abf' },
  amber: { 300: '#f8cd6b', 400: '#f3b73c', 500: '#e59b12', 600: '#b97a08' },
  neutral: {
    0: '#ffffff', 50: '#f5f8f8', 100: '#ebf0f1', 200: '#dce4e6', 300: '#c4d0d2',
    400: '#92a2a5', 500: '#6a7a7d', 600: '#4d5c5f', 700: '#364447', 800: '#212d2f', 900: '#0f1a1c'
  }
} as const

export const semantic = {
  success: '#0fa463', successBg: '#e6f6ee',
  warning: '#c9800b', warningBg: '#fbf0da',
  danger:  '#d14343', dangerBg:  '#fbe7e7',
  info:    '#2570de', infoBg:    '#e9f1fd'
} as const

/** Medication package label classification. */
export const tarja = {
  livre:    '#0c7e53', // over-the-counter (OTC)
  generico: '#f2c200', // ANVISA generic yellow band
  vermelha: '#c0392b', // prescription required
  preta:    '#1c1c1c', // specially controlled medication
  livreBg:  '#dbf3e6'
} as const

/** Surface roles — theme-aware through CSS variables. */
export const surface = {
  bg: 'var(--bg)',
  surface: 'var(--surface)',
  surface2: 'var(--surface-2)',
  text: 'var(--text)',
  textMuted: 'var(--text-muted)',
  border: 'var(--border)',
  brandInk: 'var(--brand-ink)',
  onBrand: 'var(--on-brand)'
} as const

export const font = {
  display: '"Plus Jakarta Sans", system-ui, sans-serif',
  body: '"Mulish", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
  size: { display: '2.5rem', h1: '1.875rem', h2: '1.5rem', h3: '1.188rem', body: '1rem', sm: '0.875rem', xs: '0.75rem' }
} as const

export const space = { 1: '4px', 2: '8px', 3: '12px', 4: '16px', 5: '24px', 6: '32px', 7: '48px', 8: '64px' } as const
export const radius = { sm: '8px', md: '12px', lg: '18px', pill: '999px' } as const
export const tapTarget = '44px'
export const shadow = {
  card: '0 1px 2px rgba(15,26,28,.04), 0 6px 20px rgba(53,16,31,.07)',
  pop: '0 10px 34px rgba(53,16,31,.16)'
} as const

export const tokens = { palette, semantic, tarja, surface, font, space, radius, tapTarget, shadow } as const
export default tokens
