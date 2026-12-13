export const PRESETS = [
  { key: 'forest', name: 'Forest', color: '#27352e', accent: '#9de7c3', lightAccent: '#13543e', mode: 'dark' },
  { key: 'graphite', name: 'Graphite Cyan', color: '#191d24', accent: '#4cc2ff', lightAccent: '#1f88c9', mode: 'dark' },
  { key: 'plum_ink', name: 'Plum Ink', color: '#1f1728', accent: '#ff4d8d', lightAccent: '#d8367a', mode: 'dark' },
  { key: 'true_black', name: 'True Black', color: '#131318', accent: '#5e6ad2', lightAccent: '#4350b4', mode: 'dark' },
  { key: 'warm_charcoal', name: 'Warm Charcoal', color: '#1f1b24', accent: '#ff9a3c', lightAccent: '#c56a12', mode: 'dark' },
  { key: 'slate', name: 'Slate Indigo', color: '#171d2b', accent: '#22c55e', lightAccent: '#16a34a', mode: 'dark' },
]

export const ACCENT_CHOICES = [
  { key: 'mint', name: 'Mint', dark: '#9de7c3', light: '#13543e' },
  { key: 'cyan', name: 'Electric Cyan', dark: '#4cc2ff', light: '#1f88c9' },
  { key: 'green', name: 'Signal Green', dark: '#22c55e', light: '#16a34a' },
  { key: 'amber', name: 'Molten Amber', dark: '#ff9a3c', light: '#c56a12' },
  { key: 'indigo', name: 'Iris Indigo', dark: '#7480e6', light: '#4350b4' },
  { key: 'magenta', name: 'Hot Magenta', dark: '#ff4d8d', light: '#d8367a' },
]

export function clamp(n, min, max) {
  return Math.max(min, Math.min(max, n))
}

export function parseHex(hex) {
  const clean = /^#[\da-f]{6}$/i.test(hex || '') ? hex : '#27352e'
  return [1, 3, 5].map((i) => parseInt(clean.slice(i, i + 2), 16))
}

export function rgbToHSV(hex) {
  const [r, g, b] = parseHex(hex).map((n) => n / 255)
  const max = Math.max(r, g, b)
  const min = Math.min(r, g, b)
  const delta = max - min
  let h = 150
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
  let baseHex = /^#[\da-f]{6}$/i.test(shell_color || '') ? shell_color : (preset?.color || '#27352e')
  const mode = theme === 'light' ? 'light' : 'dark'

  let color = parseHex(baseHex)
  if (mode === 'light' && luminance(color) < 0.22) {
    // Lift dark shell tint cleanly into light glass while preserving hue.
    const { h, s } = rgbToHSV(baseHex)
    baseHex = hsvToHex(h, Math.min(s, 0.14), 0.94)
    color = parseHex(baseHex)
  } else if (mode === 'dark' && luminance(color) > 0.35) {
    const { h, s } = rgbToHSV(baseHex)
    baseHex = hsvToHex(h, Math.max(s, 0.2), 0.2)
    color = parseHex(baseHex)
  }

  const lum = luminance(color)
  const isLight = lum > 0.25
  const ink = isLight ? '18, 22, 20' : '247, 249, 248'
  const mix = (target, amount) => color.map((n) => Math.round(n + (target - n) * amount)).join(', ')

  const accentObj = ACCENT_CHOICES.find((a) => a.key === accent) || ACCENT_CHOICES[0]
  const accentHex = isLight ? accentObj.light : accentObj.dark
  const opacity = clamp(Number(shell_opacity ?? 94), 55, 100)
  const effectiveAlpha = (isLight ? Math.max(opacity, 99) : opacity) / 100
  const navFill = isLight ? '#161c19' : '#edf3ed'

  root.setProperty('--shell-rgb', color.join(', '))
  root.setProperty('--shell-alpha', String(effectiveAlpha))
  root.setProperty('--bg', baseHex)
  root.setProperty('--surface', `rgb(${mix(isLight ? 0 : 255, 0.04)})`)
  root.setProperty('--surface-1', `rgb(${mix(isLight ? 0 : 255, 0.05)})`)
  root.setProperty('--surface-2', `rgb(${mix(isLight ? 0 : 255, 0.09)})`)
  root.setProperty('--surface-3', `rgb(${mix(isLight ? 0 : 255, 0.15)})`)
  root.setProperty('--sidebar-bg', `rgba(${mix(isLight ? 0 : 0, isLight ? 0.04 : 0.28)}, 0.45)`)
  root.setProperty('--text', `rgb(${ink})`)
  root.setProperty('--text-2', `rgba(${ink}, 0.82)`)
  root.setProperty('--text-3', `rgba(${ink}, 0.64)`)
  root.setProperty('--hair', `rgba(${ink}, 0.08)`)
  root.setProperty('--hair-2', `rgba(${ink}, 0.16)`)
  root.setProperty('--control-line', `rgba(${ink}, 0.24)`)
  root.setProperty('--accent', accentHex)
  root.setProperty('--tint', `color-mix(in srgb, ${accentHex} 14%, transparent)`)
  root.setProperty('--ring', `color-mix(in srgb, ${accentHex} 52%, transparent)`)
  root.setProperty('--command-ink', isLight ? '#ffffff' : '#0f1612')
  root.setProperty('--gold', isLight ? '#25382f' : '#e2e9df')
  root.setProperty('--gold-soft', `rgba(${ink}, 0.14)`)
  root.setProperty('--gold-line', `rgba(${ink}, 0.36)`)
  root.setProperty('--danger', isLight ? '#b42318' : '#ff7b72')
  root.setProperty('--danger-soft', isLight ? 'rgba(180,35,24,0.1)' : 'rgba(255,123,114,0.14)')
  root.setProperty('--success', isLight ? '#128056' : '#4cd08a')
  root.setProperty('--success-soft', isLight ? 'rgba(18,128,86,0.12)' : 'rgba(76,208,138,0.14)')
  document.documentElement.style.colorScheme = isLight ? 'light' : 'dark'
  document.documentElement.dataset.themeMode = isLight ? 'light' : 'dark'
  return { resolvedHex: baseHex, isLight, accentHex, navFill }
}
