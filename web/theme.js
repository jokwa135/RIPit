export const PRESETS = [
  { key: 'carbon', name: 'Carbon', color: '#121212', mode: 'dark' },
  { key: 'obsidian', name: 'Obsidian', color: '#0a0a0a', mode: 'dark' },
  { key: 'graphite', name: 'Graphite', color: '#1b1b1b', mode: 'dark' },
  { key: 'studio', name: 'Studio', color: '#f4f4f4', mode: 'light' },
]

export const ACCENT_CHOICES = [
  { key: 'crimson', name: 'Crimson', dark: '#E05A5A', light: '#C83E3E' },
  { key: 'emerald', name: 'Emerald', dark: '#4ADE80', light: '#15803D' },
  { key: 'amber', name: 'Amber', dark: '#F59E0B', light: '#B45309' },
  { key: 'cobalt', name: 'Cobalt', dark: '#5B8DEF', light: '#2563EB' },
  { key: 'silver', name: 'Silver', dark: '#E5E5E5', light: '#1F1F1F' },
]

export function clamp(n, min, max) {
  return Math.max(min, Math.min(max, n))
}

export function parseHex(hex) {
  const clean = /^#[\da-f]{6}$/i.test(hex || '') ? hex : '#121212'
  return [1, 3, 5].map((i) => parseInt(clean.slice(i, i + 2), 16))
}

export function rgbToHSV(hex) {
  const [r, g, b] = parseHex(hex).map((n) => n / 255)
  const max = Math.max(r, g, b)
  const min = Math.min(r, g, b)
  const delta = max - min
  let h = 0
  if (delta) {
    h = ((max === r ? (g - b) / delta : max === g ? (b - r) / delta + 2 : (r - g) / delta + 4) * 60 + 360) % 360
  }
  const s = max ? delta / max : 0
  return { h, s, v: max }
}

export function hsvToHex(h, s, v) {
  const f = (n) => {
    const k = (n + h / 60) % 6
    return Math.round(255 * v * (1 - s * Math.max(0, Math.min(k, 4 - k, 1))))
  }
  return '#' + [f(5), f(3), f(1)].map((n) => n.toString(16).padStart(2, '0')).join('')
}

function luminance(rgb) {
  const linear = rgb
    .map((n) => n / 255)
    .map((n) => (n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4))
  return linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722
}

export function applyShellTheme({ shell_color, shell_opacity, theme, accent, backdrop }) {
  const root = document.documentElement.style
  const preset = PRESETS.find((p) => p.key === backdrop)
  let baseHex = /^#[\da-f]{6}$/i.test(shell_color || '') ? shell_color : preset?.color || '#121212'
  const mode = theme === 'light' ? 'light' : 'dark'

  let color = parseHex(baseHex)
  if (mode === 'light' && luminance(color) < 0.3) {
    const { h, s } = rgbToHSV(baseHex)
    baseHex = hsvToHex(h, Math.min(s, 0.05), 0.96)
    color = parseHex(baseHex)
  } else if (mode === 'dark' && luminance(color) > 0.3) {
    const { h, s } = rgbToHSV(baseHex)
    baseHex = hsvToHex(h, Math.min(s, 0.08), 0.08)
    color = parseHex(baseHex)
  }

  const isLight = luminance(color) > 0.3
  const ink = isLight ? '18, 18, 18' : '244, 244, 244'
  const mix = (target, amount) => color.map((n) => Math.round(n + (target - n) * amount)).join(', ')

  const accentObj = ACCENT_CHOICES.find((a) => a.key === accent) || ACCENT_CHOICES[0]
  const accentHex = isLight ? accentObj.light : accentObj.dark
  const opacity = clamp(Number(shell_opacity ?? 96), 60, 100)
  const effectiveAlpha = (isLight ? Math.max(opacity, 98) : opacity) / 100
  const navFill = isLight ? '#e4e4e4' : '#262626'

  root.setProperty('--shell-rgb', color.join(', '))
  root.setProperty('--shell-alpha', String(effectiveAlpha))
  root.setProperty('--bg', baseHex)
  root.setProperty('--surface', `rgb(${mix(isLight ? 255 : 255, isLight ? 0.85 : 0.04)})`)
  root.setProperty('--surface-1', `rgb(${mix(isLight ? 255 : 255, isLight ? 0.9 : 0.055)})`)
  root.setProperty('--surface-2', `rgb(${mix(isLight ? 0 : 255, isLight ? 0.05 : 0.095)})`)
  root.setProperty('--surface-3', `rgb(${mix(isLight ? 0 : 255, isLight ? 0.1 : 0.15)})`)
  root.setProperty('--sidebar-bg', isLight ? '#ededed' : '#0b0b0b')
  root.setProperty('--text', `rgb(${ink})`)
  root.setProperty('--text-2', `rgba(${ink}, 0.78)`)
  root.setProperty('--text-3', `rgba(${ink}, 0.52)`)
  root.setProperty('--hair', `rgba(${ink}, 0.09)`)
  root.setProperty('--hair-2', `rgba(${ink}, 0.16)`)
  root.setProperty('--control-line', `rgba(${ink}, 0.22)`)
  root.setProperty('--accent', accentHex)
  root.setProperty('--tint', `color-mix(in srgb, ${accentHex} 14%, transparent)`)
  root.setProperty('--ring', `color-mix(in srgb, ${accentHex} 50%, transparent)`)
  root.setProperty('--command-ink', isLight ? '#ffffff' : '#0c0c0c')
  root.setProperty('--danger', isLight ? '#c81e1e' : '#f87171')
  root.setProperty('--danger-soft', isLight ? 'rgba(200, 30, 30, 0.10)' : 'rgba(248, 113, 113, 0.14)')
  root.setProperty('--success', isLight ? '#15803d' : '#4ade80')
  root.setProperty('--success-soft', isLight ? 'rgba(21, 128, 61, 0.10)' : 'rgba(74, 222, 128, 0.14)')
  root.setProperty('--amber', isLight ? '#b45309' : '#f59e0b')
  document.documentElement.style.colorScheme = isLight ? 'light' : 'dark'
  document.documentElement.dataset.themeMode = isLight ? 'light' : 'dark'
  return { resolvedHex: baseHex, isLight, accentHex, navFill }
}
