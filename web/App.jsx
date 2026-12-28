import { useCallback, useEffect, useRef, useState } from 'react'
import { Minus, Square, X } from 'lucide-react'
import { getWindow, invoke, listen, readClipboard } from './api'
import { applyShellTheme } from './theme'
import { formatSize, validUrl } from './formats'
import Sidebar from './components/Sidebar'
import DownloadsView from './components/DownloadsView'
import HistoryView from './components/HistoryView'
import SettingsView from './components/SettingsView'
import AboutView from './components/AboutView'

const DEFAULT_CONFIG = {
  output_dir: '',
  default_format: 'video:best:mp4',
  filename_template: '%(title)s.%(ext)s',
  theme: 'dark',
  accent: 'crimson',
  backdrop: 'carbon',
  shell_color: '#121212',
  shell_opacity: 96,
  reduced_motion: false,
  auto_detect_clipboard: false,
  isleit_enabled: true,
  cookies_browser: 'none',
  cookies_file: '',
  impersonate_mode: 'auto',
  geo_bypass: true,
  remote_ejs: true,
  embed_metadata: true,
  embed_thumbnail: true,
  embed_subs: false,
  sub_langs: 'en.*,-live_chat',
  embed_chapters: true,
  allow_playlist: false,
  sponsorblock_remove: false,
  max_concurrent: 3,
  concurrent_fragments: 4,
  retries: 10,
  rate_limit: '',
  proxy: '',
  extra_args: '',
  ytdlp_channel: 'stable',
  github_repo_url: 'https://github.com/jokwa135/RIPit',
}

const RESIZE_EDGES = [
  'North',
  'South',
  'East',
  'West',
  'NorthEast',
  'NorthWest',
  'SouthEast',
  'SouthWest',
]

function getPreviewFixture() {
  if (typeof window === 'undefined' || window.__TAURI__) return null
  const params = new URLSearchParams(window.location.search)
  if (!params.get('preview')) return null
  const view = params.get('view') || 'downloads'
  const tab = params.get('tab') || 'general'
  const mode = params.get('theme') === 'light' ? 'light' : 'dark'
  const demoThumb =
    'data:image/svg+xml;utf8,' +
    encodeURIComponent(
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 232 132">' +
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">' +
        '<stop offset="0%" stop-color="#1e1e1e"/><stop offset="60%" stop-color="#2a1919"/><stop offset="100%" stop-color="#121212"/>' +
        '</linearGradient></defs>' +
        '<rect width="232" height="132" fill="url(#g)"/>' +
        '<circle cx="116" cy="66" r="22" fill="#E05A5A" fill-opacity="0.92"/>' +
        '<polygon points="110,56 128,66 110,76" fill="#ffffff"/>' +
        '<rect x="176" y="102" width="44" height="18" rx="4" fill="#000000" fill-opacity="0.72"/>' +
        '<text x="198" y="115" text-anchor="middle" fill="#f4f4f4" font-family="sans-serif" font-size="10">10:34</text>' +
        '</svg>'
    )
  return {
    view,
    tab,
    config: {
      ...DEFAULT_CONFIG,
      theme: mode,
      backdrop: mode === 'light' ? 'studio' : 'carbon',
      shell_color: mode === 'light' ? '#f4f4f4' : '#121212',
      output_dir: 'D:\\Media\\RIPit',
      reduced_motion: false,
    },
    urlText: 'https://www.youtube.com/watch?v=aqz-KE-bpKQ',
    preview: {
      title: 'Big Buck Bunny 60fps 4K - Official Blender Open Movie',
      uploader: 'Blender Foundation',
      duration: 634,
      thumbnail: demoThumb,
      webpage_url: 'https://www.youtube.com/watch?v=aqz-KE-bpKQ',
      extractor: 'youtube',
      is_playlist: false,
      max_height: 2160,
      vcodecs: ['AV1', 'H.264'],
      acodecs: ['Opus', 'AAC'],
      filesize_approx: 342_000_000,
    },
    queue: [
      {
        id: 'demo-1',
        url: 'https://www.youtube.com/watch?v=aqz-KE-bpKQ',
        format: 'video:2160p:mp4',
        title: 'Big Buck Bunny 60fps 4K - Official Blender Open Movie',
        status: 'downloading',
        percent: 68,
        statusText: '68% · 18.4 MiB/s · 00:07 · 232.5 / 342.0 MB',
        filepath: null,
      },
      {
        id: 'demo-2',
        url: 'https://vimeo.com/76979871',
        format: 'audio:flac',
        title: 'Studio Session - Live Acoustic Mastering Tape',
        status: 'complete',
        percent: 100,
        statusText: 'Complete · 84.6 MB',
        filepath: 'D:\\Media\\RIPit\\Studio Session.flac',
      },
      {
        id: 'demo-3',
        url: 'https://www.youtube.com/watch?v=LXb3EKWsInQ',
        format: 'video:1080p:mp4',
        title: 'Costa Rica in 4K 60fps HDR',
        status: 'queued',
        percent: 0,
        statusText: 'Queued',
        filepath: null,
      },
    ],
    history: [
      {
        title: 'Studio Session - Live Acoustic Mastering Tape',
        url: 'https://vimeo.com/76979871',
        format: 'audio:flac',
        filepath: 'D:\\Media\\RIPit\\Studio Session.flac',
        filesize: 88_709_000,
        date: '2026-12-28T10:42:00',
        site: 'vimeo',
      },
      {
        title: 'Rust Async Runtime Deep Dive - Systems Conf Keynote',
        url: 'https://www.youtube.com/watch?v=demo1',
        format: 'video:1080p:mp4',
        filepath: 'D:\\Media\\RIPit\\Rust Async Runtime Deep Dive.mp4',
        filesize: 412_500_000,
        date: '2026-12-27T19:15:00',
        site: 'youtube',
      },
      {
        title: 'Lo-Fi Synthwave Radio - Full Album Mix',
        url: 'https://soundcloud.com/demo/synthwave',
        format: 'audio:mp3',
        filepath: 'D:\\Media\\RIPit\\Lo-Fi Synthwave Radio.mp3',
        filesize: 118_300_000,
        date: '2026-12-26T14:08:00',
        site: 'soundcloud',
      },
    ],
    envDiag: {
      ytdlp_exists: true,
      ytdlp_version: '2026.12.20',
      ffmpeg_exists: true,
      ffmpeg_version: '8.1.2',
      ffprobe_exists: true,
      ffprobe_version: '8.1.2',
      deno_exists: true,
      deno_version: '2.2.4',
    },
    isleitReady: true,
  }
}

export default function App() {
  const fixture = useRef(getPreviewFixture()).current

  const [config, setConfig] = useState(fixture ? fixture.config : DEFAULT_CONFIG)
  const [history, setHistory] = useState(fixture ? fixture.history : [])
  const [appVersion, setAppVersion] = useState('3.0.0')
  const [view, setView] = useState(fixture ? fixture.view : 'downloads')
  const [urlText, setUrlText] = useState(fixture ? fixture.urlText : '')
  const [queue, setQueue] = useState(fixture ? fixture.queue : [])
  const [toast, setToast] = useState(null)
  const [modal, setModal] = useState(null)
  const [envDiag, setEnvDiag] = useState(fixture ? fixture.envDiag : null)
  const [isleitReady, setIsleitReady] = useState(fixture ? fixture.isleitReady : false)
  const [checkingUpdate, setCheckingUpdate] = useState(false)
  const [updatingYtdlp, setUpdatingYtdlp] = useState(false)
  const [updateStatus, setUpdateStatus] = useState(null)
  const [accentHex, setAccentHex] = useState('#E05A5A')
  const [navFill, setNavFill] = useState('#262626')
  const [resolvedHex, setResolvedHex] = useState('#121212')
  const [isLight, setIsLight] = useState(false)

  const urlInputRef = useRef(null)
  const dialogRef = useRef(null)
  const lastAutoClipRef = useRef('')
  const queueRef = useRef(queue)
  const configRef = useRef(config)
  queueRef.current = queue
  configRef.current = config

  const showToast = useCallback((message, error = false) => {
    setToast({ message, error, ts: Date.now() })
  }, [])

  useEffect(() => {
    if (!toast) return
    const id = setTimeout(() => setToast(null), 3000)
    return () => clearTimeout(id)
  }, [toast])

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (modal && !dialog.open) {
      dialog.showModal()
    } else if (!modal && dialog.open) {
      dialog.close()
    }
  }, [modal])

  useEffect(() => {
    const applied = applyShellTheme(config)
    setAccentHex(applied.accentHex)
    setNavFill(applied.navFill)
    setResolvedHex(applied.resolvedHex)
    setIsLight(applied.isLight)
    document.documentElement.classList.toggle('reduced-motion', Boolean(config.reduced_motion))
  }, [
    config.shell_color,
    config.shell_opacity,
    config.theme,
    config.accent,
    config.backdrop,
    config.reduced_motion,
  ])

  const refreshDiag = useCallback(async () => {
    try {
      const [diag, isleit] = await Promise.all([
        invoke('get_env_diagnostics'),
        invoke('isleit_available').catch(() => false),
      ])
      setEnvDiag(diag)
      setIsleitReady(Boolean(isleit))
    } catch {
      // ignore outside Tauri
    }
  }, [])

  useEffect(() => {
    if (fixture) return
    ;(async () => {
      try {
        const [cfg, hist, ver] = await Promise.all([
          invoke('get_config'),
          invoke('get_history'),
          invoke('get_app_version'),
        ])
        setConfig({ ...DEFAULT_CONFIG, ...cfg })
        setHistory(hist || [])
        if (ver) setAppVersion(ver)
      } catch {
        applyShellTheme(DEFAULT_CONFIG)
      }
      refreshDiag()
    })()
  }, [fixture, refreshDiag])

  // Optional auto-detect clipboard URL on window focus
  useEffect(() => {
    if (!config.auto_detect_clipboard || fixture) return
    const checkClip = async () => {
      try {
        const text = await readClipboard()
        if (text && validUrl(text) && text !== lastAutoClipRef.current) {
          lastAutoClipRef.current = text
          setUrlText((prev) => (prev.trim() ? prev : text))
        }
      } catch {
        // clipboard permission unavailable
      }
    }
    window.addEventListener('focus', checkClip)
    return () => window.removeEventListener('focus', checkClip)
  }, [config.auto_detect_clipboard, fixture])

  const pumpQueue = useCallback((nextQueue) => {
    const maxPar = configRef.current.max_concurrent || 3
    let activeNow = nextQueue.filter((j) =>
      ['downloading', 'processing', 'cancelling'].includes(j.status)
    ).length

    return nextQueue.map((item) => {
      if (item.status === 'queued' && activeNow < maxPar) {
        activeNow += 1
        invoke('start_download', {
          id: item.id,
          url: item.url,
          format: item.format,
          outputDir: item.outputDir,
          template: item.template,
          title: item.title,
          site: item.site,
          options: item.options,
        }).catch((err) => {
          setQueue((prev) =>
            prev.map((q) =>
              q.id === item.id
                ? { ...q, status: 'failed', statusText: `Failed · ${err}`, error: String(err) }
                : q
            )
          )
        })
        return { ...item, status: 'downloading', statusText: 'Starting…' }
      }
      return item
    })
  }, [])

  useEffect(() => {
    if (fixture) return
    let mounted = true
    const unsubs = []

    const setup = async () => {
      unsubs.push(
        await listen('download-progress', (p) => {
          if (!mounted) return
          setQueue((prev) =>
            prev.map((item) => {
              if (
                item.id !== p.id ||
                ['complete', 'failed', 'cancelled', 'cancelling', 'paused'].includes(item.status)
              ) {
                return item
              }
              const st = (p.status || '').toLowerCase()
              if (['merging', 'converting', 'processing', 'finished'].includes(st)) {
                return {
                  ...item,
                  status: 'processing',
                  percent: 100,
                  statusText: 'Processing…',
                }
              }
              const pct = Math.max(0, Math.min(100, Number(p.percent) || 0))
              const sizeStr =
                p.downloaded_bytes && p.total_bytes
                  ? `${formatSize(p.downloaded_bytes)} / ${formatSize(p.total_bytes)}`
                  : p.total_bytes
                    ? formatSize(p.total_bytes)
                    : ''
              const parts = [
                item.itemLabel,
                `${pct.toFixed(0)}%`,
                p.speed,
                p.eta && p.eta !== 'Unknown' ? `ETA ${p.eta}` : '',
                sizeStr,
              ].filter(Boolean)
              return {
                ...item,
                status: 'downloading',
                percent: pct,
                statusText: parts.join(' · '),
              }
            })
          )
        })
      )

      unsubs.push(
        await listen('download-item', (ev) => {
          if (!mounted) return
          setQueue((prev) =>
            prev.map((item) =>
              item.id === ev.id ? { ...item, itemLabel: `${ev.index}/${ev.total}` } : item
            )
          )
        })
      )

      unsubs.push(
        await listen('download-complete', (ev) => {
          if (!mounted) return
          setHistory((prev) => [ev.entry, ...prev])
          const sizeStr = formatSize(ev.filesize)
          setQueue((prev) =>
            pumpQueue(
              prev.map((item) =>
                item.id === ev.id
                  ? {
                      ...item,
                      status: 'complete',
                      percent: 100,
                      title: ev.title || item.title,
                      filepath: ev.filepath,
                      statusText: sizeStr ? `Complete · ${sizeStr}` : 'Complete',
                    }
                  : item
              )
            )
          )
        })
      )

      unsubs.push(
        await listen('download-error', (ev) => {
          if (!mounted) return
          setQueue((prev) =>
            pumpQueue(
              prev.map((item) =>
                item.id === ev.id
                  ? {
                      ...item,
                      status: 'failed',
                      statusText: `Failed · ${ev.summary || 'Error'}`,
                      error: ev.details || ev.summary,
                    }
                  : item
              )
            )
          )
        })
      )

      unsubs.push(
        await listen('download-paused', (ev) => {
          if (!mounted) return
          setQueue((prev) =>
            pumpQueue(
              prev.map((item) =>
                item.id === ev.id ? { ...item, status: 'paused', statusText: 'Paused' } : item
              )
            )
          )
        })
      )

      unsubs.push(
        await listen('download-cancelled', (ev) => {
          if (!mounted) return
          setQueue((prev) =>
            pumpQueue(
              prev.map((item) =>
                item.id === ev.id ? { ...item, status: 'cancelled', statusText: 'Cancelled' } : item
              )
            )
          )
        })
      )
    }

    setup()
    return () => {
      mounted = false
      unsubs.forEach((fn) => fn?.())
    }
  }, [fixture, pumpQueue])

  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'l') {
        e.preventDefault()
        setView('downloads')
        setTimeout(() => urlInputRef.current?.focus(), 40)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const patchConfig = useCallback(
    async (patch) => {
      const optimistic = { ...configRef.current, ...patch }
      setConfig(optimistic)
      if (fixture) return
      try {
        const saved = await invoke('save_config', { config: optimistic })
        setConfig({ ...DEFAULT_CONFIG, ...saved })
      } catch (err) {
        showToast(String(err), true)
      }
    },
    [fixture, showToast]
  )

  function enqueueSingle({ url, format, title, site, options }) {
    const item = {
      id: crypto.randomUUID(),
      url,
      format,
      title,
      site,
      outputDir: config.output_dir,
      template: config.filename_template,
      options,
      status: 'queued',
      percent: 0,
      statusText: 'Queued',
      filepath: null,
      error: '',
    }
    setQueue((prev) => pumpQueue([item, ...prev]))
  }

  function enqueueBatch(urls, format, options) {
    const items = urls.map((url) => ({
      id: crypto.randomUUID(),
      url,
      format,
      title: url,
      site: '',
      outputDir: config.output_dir,
      template: config.filename_template,
      options,
      status: 'queued',
      percent: 0,
      statusText: 'Queued',
      filepath: null,
      error: '',
    }))
    setQueue((prev) => pumpQueue([...items, ...prev]))
    showToast(`Queued ${urls.length} link${urls.length === 1 ? '' : 's'}`)
  }

  async function handlePause(item) {
    setQueue((prev) =>
      prev.map((q) => (q.id === item.id ? { ...q, status: 'paused', statusText: 'Pausing…' } : q))
    )
    await invoke('pause_download', { id: item.id }).catch(() => {})
  }

  function handleResume(item) {
    setQueue((prev) =>
      pumpQueue(
        prev.map((q) => (q.id === item.id ? { ...q, status: 'queued', statusText: 'Queued' } : q))
      )
    )
  }

  async function handleCancel(item) {
    if (item.status === 'queued' || item.status === 'paused') {
      setQueue((prev) =>
        pumpQueue(
          prev.map((q) => (q.id === item.id ? { ...q, status: 'cancelled', statusText: 'Cancelled' } : q))
        )
      )
      return
    }
    setQueue((prev) =>
      prev.map((q) => (q.id === item.id ? { ...q, status: 'cancelling', statusText: 'Stopping…' } : q))
    )
    await invoke('cancel_download', { id: item.id }).catch(() => {})
  }

  function handleRetry(item) {
    setQueue((prev) => prev.filter((q) => q.id !== item.id))
    enqueueSingle({
      url: item.url,
      format: item.format,
      title: item.title,
      site: item.site,
      options: item.options || {},
    })
  }

  function handleRedownload(entry) {
    setView('downloads')
    enqueueSingle({
      url: entry.url,
      format: entry.format || config.default_format,
      title: entry.title || entry.url,
      site: entry.site || '',
      options: {},
    })
    showToast('Added to queue')
  }

  async function handleSendToIsleit(filepath) {
    if (!filepath) return
    try {
      await invoke('send_to_isleit_shelf', { paths: [filepath] })
      showToast('Sent to ISLEit Shelf')
    } catch (err) {
      showToast(String(err), true)
    }
  }

  async function handlePickFolder() {
    const picked = await invoke('pick_folder', { initial: config.output_dir || null })
    if (picked) {
      await patchConfig({ output_dir: picked })
      showToast('Folder updated')
    }
  }

  async function handlePickCookies() {
    const picked = await invoke('pick_cookies_file', { initial: config.cookies_file || null })
    if (picked) {
      await patchConfig({ cookies_file: picked })
      showToast('Cookie file saved')
    }
  }

  async function handleOpenPath(path) {
    if (!path) {
      showToast('File not found', true)
      return
    }
    try {
      await invoke('open_path', { path })
    } catch (err) {
      showToast(String(err), true)
    }
  }

  async function handleRevealFolder(path) {
    if (!path) {
      showToast('File not found', true)
      return
    }
    try {
      await invoke('reveal_in_folder', { path })
    } catch (err) {
      showToast(String(err), true)
    }
  }

  async function handleOpenUrl(url) {
    try {
      await invoke('open_external_url', { url })
    } catch (err) {
      showToast(String(err), true)
    }
  }

  async function handleCheckYtdlp() {
    setCheckingUpdate(true)
    setUpdateStatus(null)
    try {
      const res = await invoke('check_ytdlp_updates', { channel: config.ytdlp_channel || 'stable' })
      setUpdateStatus({
        error: false,
        text: res.update_available
          ? `Update available: ${res.latest}`
          : `Up to date (${res.current || res.latest})`,
      })
    } catch (err) {
      setUpdateStatus({ error: true, text: String(err) })
    } finally {
      setCheckingUpdate(false)
    }
  }

  async function handleUpdateYtdlp() {
    setUpdatingYtdlp(true)
    setUpdateStatus({ error: false, text: 'Updating…' })
    try {
      const res = await invoke('run_ytdlp_update', { channel: config.ytdlp_channel || 'stable' })
      if (res.ok) {
        setUpdateStatus({ error: false, text: `Updated · ${res.version}` })
        showToast(`yt-dlp ${res.version}`)
        refreshDiag()
      } else {
        setUpdateStatus({ error: true, text: res.message || 'Update failed' })
      }
    } catch (err) {
      setUpdateStatus({ error: true, text: String(err) })
    } finally {
      setUpdatingYtdlp(false)
    }
  }

  async function handleCloseWindow() {
    const running = queueRef.current.some((j) =>
      ['downloading', 'processing', 'cancelling', 'queued'].includes(j.status)
    )
    if (running) {
      setModal({
        kind: 'confirm',
        title: 'Active Downloads',
        body: 'Stop active downloads and quit RIPit?',
        confirmLabel: 'Quit',
        onConfirm: async () => {
          setModal(null)
          await invoke('cancel_all_downloads').catch(() => {})
          const win = getWindow()
          if (win) await win.close()
        },
      })
      return
    }
    const win = getWindow()
    if (win) await win.close()
  }

  const activeJobs = queue.filter((j) =>
    ['downloading', 'processing', 'cancelling', 'queued'].includes(j.status)
  ).length

  return (
    <div className="app">
      {RESIZE_EDGES.map((edge) => (
        <div
          key={edge}
          className={`resize-edge resize-${edge.toLowerCase()}`}
          onPointerDown={(e) => {
            if (e.button !== 0) return
            e.preventDefault()
            getWindow()?.startResizeDragging(edge).catch(() => {})
          }}
        />
      ))}

      <Sidebar
        view={view}
        onNavigate={(next) => next !== view && setView(next)}
        activeCount={activeJobs}
        isLight={isLight}
        onToggleTheme={() =>
          patchConfig({
            theme: isLight ? 'dark' : 'light',
            backdrop: isLight ? 'carbon' : 'studio',
            shell_color: isLight ? '#121212' : '#f4f4f4',
          })
        }
        reducedMotion={Boolean(config.reduced_motion)}
        navFill={navFill}
      />

      <div className="main-col">
        <header className="titlebar" data-tauri-drag-region="">
          <div className="win-btns">
            <button
              type="button"
              className="win-btn"
              aria-label="Minimize"
              onClick={() => getWindow()?.minimize()}
            >
              <Minus size={13} strokeWidth={2} />
            </button>
            <button
              type="button"
              className="win-btn"
              aria-label="Maximize"
              onClick={() => getWindow()?.toggleMaximize()}
            >
              <Square size={11} strokeWidth={2} />
            </button>
            <button
              type="button"
              className="win-btn close"
              aria-label="Close"
              onClick={handleCloseWindow}
            >
              <X size={13} strokeWidth={2} />
            </button>
          </div>
        </header>

        <main className="stage">
          {view === 'downloads' && (
            <DownloadsView
              config={config}
              queue={queue}
              urlText={urlText}
              onUrlTextChange={setUrlText}
              initialPreview={fixture?.preview || null}
              urlInputRef={urlInputRef}
              accentHex={accentHex}
              isleitReady={isleitReady}
              onPickFolder={handlePickFolder}
              onOpenFolder={() => handleOpenPath(config.output_dir)}
              onEnqueueSingle={enqueueSingle}
              onEnqueueBatch={enqueueBatch}
              onPauseItem={handlePause}
              onResumeItem={handleResume}
              onCancelItem={handleCancel}
              onRemoveItem={(id) => setQueue((prev) => prev.filter((q) => q.id !== id))}
              onRetryItem={handleRetry}
              onClearCompleted={() =>
                setQueue((prev) => prev.filter((q) => q.status !== 'complete'))
              }
              onOpenDetails={(title, body) => setModal({ kind: 'details', title, body })}
              onOpenFile={handleOpenPath}
              onRevealFolder={handleRevealFolder}
              onSendToIsleit={handleSendToIsleit}
              onToast={showToast}
            />
          )}

          {view === 'history' && (
            <HistoryView
              history={history}
              isleitReady={isleitReady}
              onOpenFile={handleOpenPath}
              onRevealFolder={handleRevealFolder}
              onRedownload={handleRedownload}
              onSendToIsleit={handleSendToIsleit}
              onRemoveItem={async (idx) => {
                if (fixture) {
                  setHistory((prev) => prev.filter((_, i) => i !== idx))
                  return
                }
                const updated = await invoke('remove_history_item', { index: idx })
                setHistory(updated)
              }}
              onClearAll={() =>
                setModal({
                  kind: 'confirm',
                  title: 'Clear History',
                  body: 'Remove all history entries? Downloaded files remain untouched.',
                  confirmLabel: 'Clear',
                  onConfirm: async () => {
                    if (!fixture) {
                      const updated = await invoke('clear_history')
                      setHistory(updated)
                    } else {
                      setHistory([])
                    }
                    setModal(null)
                  },
                })
              }
            />
          )}

          {view === 'settings' && (
            <SettingsView
              config={config}
              initialTab={fixture?.tab || 'general'}
              envDiag={envDiag}
              checkingUpdate={checkingUpdate}
              updatingYtdlp={updatingYtdlp}
              updateStatus={updateStatus}
              accentHex={accentHex}
              resolvedHex={resolvedHex}
              onPatchConfig={patchConfig}
              onPickFolder={handlePickFolder}
              onPickCookiesFile={handlePickCookies}
              onCheckYtdlp={handleCheckYtdlp}
              onUpdateYtdlp={handleUpdateYtdlp}
              onRefreshDiag={refreshDiag}
            />
          )}

          {view === 'about' && (
            <AboutView appVersion={appVersion} onOpenUrl={handleOpenUrl} />
          )}
        </main>
      </div>

      <dialog
        ref={dialogRef}
        className="modal-dialog"
        aria-labelledby="modal-title"
        onCancel={(e) => {
          e.preventDefault()
          setModal(null)
        }}
        onClick={(e) => {
          if (e.target === dialogRef.current) setModal(null)
        }}
      >
        {modal && (
          <div className="modal-card">
            <h2 id="modal-title">{modal.title}</h2>
            <pre className="modal-pre">{modal.body}</pre>
            <div className="modal-actions">
              {modal.kind === 'details' && (
                <button
                  type="button"
                  className="util-btn sm"
                  onClick={() => {
                    navigator.clipboard?.writeText(modal.body)
                    showToast('Copied')
                  }}
                >
                  Copy
                </button>
              )}
              {modal.kind === 'confirm' && (
                <button type="button" className="util-btn sm danger" onClick={modal.onConfirm}>
                  {modal.confirmLabel || 'Confirm'}
                </button>
              )}
              <button type="button" className="util-btn sm" autoFocus onClick={() => setModal(null)}>
                Close
              </button>
            </div>
          </div>
        )}
      </dialog>

      {toast && (
        <div className={`toast ${toast.error ? 'err' : ''}`} role="status">
          {toast.message}
        </div>
      )}
    </div>
  )
}
