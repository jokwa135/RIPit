export const FORMAT_BASES = [
  { value: 'video:best', label: 'Best', isAudio: false },
  { value: 'video:2160p', label: '4K · 2160p', isAudio: false },
  { value: 'video:1440p', label: '1440p', isAudio: false },
  { value: 'video:1080p', label: '1080p', isAudio: false },
  { value: 'video:720p', label: '720p', isAudio: false },
  { value: 'video:480p', label: '480p', isAudio: false },
  { value: 'video:360p', label: '360p', isAudio: false },
  { value: 'audio:mp3', label: 'Audio · MP3', isAudio: true },
  { value: 'audio:m4a', label: 'Audio · M4A', isAudio: true },
  { value: 'audio:flac', label: 'Audio · FLAC', isAudio: true },
  { value: 'audio:opus', label: 'Audio · OPUS', isAudio: true },
  { value: 'audio:wav', label: 'Audio · WAV', isAudio: true },
  { value: 'audio:original', label: 'Audio · Original', isAudio: true },
]

export const CONTAINERS = ['mp4', 'mkv', 'webm']

const LEGACY = {
  best: 'video:best:mp4',
  '1080p': 'video:1080p:mp4',
  '720p': 'video:720p:mp4',
  '480p': 'video:480p:mp4',
  mp3: 'audio:mp3',
  m4a: 'audio:m4a',
}

export function splitFormat(raw) {
  const norm = LEGACY[raw] || raw || 'video:best:mp4'
  const parts = norm.split(':')
  if (parts[0] === 'audio' && parts[1]) {
    return { base: `audio:${parts[1]}`, container: 'mp4', isAudio: true }
  }
  if (parts[0] === 'video' && parts[1]) {
    return {
      base: `video:${parts[1]}`,
      container: CONTAINERS.includes(parts[2]) ? parts[2] : 'mp4',
      isAudio: false,
    }
  }
  return { base: 'video:best', container: 'mp4', isAudio: false }
}

export function combineFormat(base, container = 'mp4') {
  if (base.startsWith('audio:')) return base
  const c = CONTAINERS.includes(container) ? container : 'mp4'
  return `${base}:${c}`
}

export function formatLabel(raw) {
  const { base, container, isAudio } = splitFormat(raw)
  const found = FORMAT_BASES.find((f) => f.value === base)
  if (!found) return raw || 'Best'
  return isAudio ? found.label : `${found.label} · ${container.toUpperCase()}`
}

export function validUrl(value) {
  try {
    const trimmed = (value || '').trim()
    if (!trimmed || /\s/.test(trimmed)) return false
    const u = new URL(trimmed)
    return (u.protocol === 'http:' || u.protocol === 'https:') && Boolean(u.hostname)
  } catch {
    return false
  }
}

export function validTimecode(value) {
  const trimmed = (value || '').trim()
  if (!trimmed) return true
  return /^(?:\d{1,2}:)?\d{1,2}:\d{2}(?:\.\d+)?$|^\d+(?:\.\d+)?$/.test(trimmed)
}

export function parseBatch(raw) {
  const urls = []
  const invalid = []
  raw.split(/\r?\n/).forEach((line, i) => {
    const val = line.trim()
    if (!val) return
    if (validUrl(val)) urls.push(val)
    else invalid.push(i + 1)
  })
  return { urls, invalid }
}

export function formatDuration(seconds) {
  if (!seconds || Number.isNaN(seconds)) return ''
  const total = Math.floor(seconds)
  const s = total % 60
  const m = Math.floor((total / 60) % 60)
  const h = Math.floor(total / 3600)
  const pad = (n) => String(n).padStart(2, '0')
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`
}

export function formatSize(bytes) {
  if (!bytes || bytes <= 0) return ''
  let n = Number(bytes)
  for (const unit of ['B', 'KB', 'MB', 'GB', 'TB']) {
    if (Math.abs(n) < 1024 || unit === 'TB') {
      return unit === 'B' ? `${Math.round(n)} B` : `${n.toFixed(1)} ${unit}`
    }
    n /= 1024
  }
  return ''
}
