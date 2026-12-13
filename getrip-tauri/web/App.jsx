import { useCallback, useEffect, useRef, useState } from 'react'
import { Minus, Square, X } from 'lucide-react'
import { getWindow, invoke, listen } from './api'
import { applyShellTheme } from './theme'
import Sidebar from './components/Sidebar'
import DownloadsView from './components/DownloadsView'
import HistoryView from './components/HistoryView'
import SettingsView from './components/SettingsView'

const DEFAULT_CONFIG = {
  output_dir: '',
  default_format: 'video:best:mp4',
  filename_template: '%(title)s.%(ext)s',
  theme: 'dark',
  accent: 'mint',
  backdrop: 'forest',
  shell_color: '#27352e',
  shell_opacity: 94,
  reduced_motion: false,
  cookies_browser: 'none',
  cookies_file: '',
  impersonate_mode: 'auto',
  geo_bypass: true,
  remote_ejs: true,
  embed_metadata: true,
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
  github_repo_url: 'https://github.com/jokwa135/GetRip',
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

export default function App() {
  const [config, setConfig] = useState(DEFAULT_CONFIG)
  const [history, setHistory] = useState([])
  const [appVersion, setAppVersion] = useState('2.0.0')
  const [view, setView] = useState('downloads')
  const [queue, setQueue] = useState([])
  const [toast, setToast] = useState(null)
  const [modal, setModal] = useState(null)
  const [envDiag, setEnvDiag] = useState(null)
  const [checkingUpdate, setCheckingUpdate] = useState(false)
  const [updatingYtdlp, setUpdatingYtdlp] = useState(false)
  const [updateStatus, setUpdateStatus] = useState(null)
  const [accentHex, setAccentHex] = useState('#9de7c3')
  const [navFill, setNavFill] = useState('#edf3ed')
  const [resolvedHex, setResolvedHex] = useState('#27352e')
  const [tip, setTip] = useState(null)

  const urlInputRef = useRef(null)
  const queueRef = useRef(queue)
  const configRef = useRef(config)
  queueRef.current = queue
  configRef.current = config

  const showToast = useCallback((message, error = false) => {
    setToast({ message, error, ts: Date.now() })
  }, [])

  useEffect(() => {
    if (!toast) return
    const id = setTimeout(() => setToast(null), 3200)
    return () => clearTimeout(id)
  }, [toast])

  useEffect(() => {
    const applied = applyShellTheme(config)
    setAccentHex(applied.accentHex)
    setNavFill(applied.navFill)
    setResolvedHex(applied.resolvedHex)
    document.documentElement.classList.toggle('reduced-motion', Boolean(config.reduced_motion))
  }, [config.shell_color, config.shell_opacity, config.theme, config.accent, config.backdrop, config.reduced_motion])

  const refreshDiag = useCallback(async () => {
    try {
      const diag = await invoke('get_env_diagnostics')
      setEnvDiag(diag)
    } catch {
      // ignore in non-tauri preview
    }
  }, [])

  useEffect(() => {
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
  }, [refreshDiag])

  const pumpQueue = useCallback((nextQueue) => {
    const maxPar = configRef.current.max_concurrent || 3
    let activeBatch = nextQueue.filter(
      (j) => j.batch && ['downloading', 'processing', 'cancelling'].includes(j.status)
    ).length

    const updated = nextQueue.map((item) => {
      if (item.batch && item.status === 'queued' && activeBatch < maxPar) {
        activeBatch += 1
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
        return { ...item, status: 'downloading', statusText: 'Starting… · Speed — · ETA —' }
      }
      return item
    })
    return updated
  }, [])

  useEffect(() => {
    let mounted = true
    const unsubs = []

    const setup = async () => {
      unsubs.push(
        await listen('download-progress', (p) => {
          if (!mounted) return
          setQueue((prev) =>
            prev.map((item) => {
              if (item.id !== p.id || ['complete', 'failed', 'cancelled', 'cancelling'].includes(item.status)) {
                return item
              }
              const st = (p.status || '').toLowerCase()
              if (['merging', 'converting', 'processing', 'finished'].includes(st)) {
                return {
                  ...item,
                  status: 'processing',
                  percent: 100,
                  statusText: 'Processing · Finalizing media…',
                }
              }
              const pct = Math.max(0, Math.min(100, Number(p.percent) || 0))
              const prefix = item.itemLabel ? `${item.itemLabel} · ` : ''
              return {
                ...item,
                status: 'downloading',
                percent: pct,
                statusText: `${prefix}Downloading · ${pct.toFixed(0)}% · ${p.speed || 'Speed —'} · ETA ${p.eta || '—'}`,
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
              item.id === ev.id ? { ...item, itemLabel: `Item ${ev.index}/${ev.total}` } : item
            )
          )
        })
      )

      unsubs.push(
        await listen('download-complete', (ev) => {
          if (!mounted) return
          setHistory((prev) => [ev.entry, ...prev])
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
                      statusText: 'Complete',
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
                      statusText: `Failed · ${ev.summary || 'Open Details for full error'}`,
                      error: ev.details || ev.summary,
                    }
                  : item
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
  }, [pumpQueue])

  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'l') {
        e.preventDefault()
        setView('downloads')
        setTimeout(() => urlInputRef.current?.focus(), 40)
      } else if (e.key === 'Escape' && modal) {
        setModal(null)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [modal])

  const patchConfig = useCallback(
    async (patch) => {
      const optimistic = { ...configRef.current, ...patch }
      setConfig(optimistic)
      try {
        const saved = await invoke('save_config', { config: optimistic })
        setConfig({ ...DEFAULT_CONFIG, ...saved })
      } catch (err) {
        showToast(String(err), true)
      }
    },
    [showToast]
  )

  useEffect(() => {
    let activeEl = null
    let timer = 0

    const hide = () => {
      clearTimeout(timer)
      timer = 0
      activeEl = null
      setTip(null)
    }

    const onOver = (e) => {
      const el = e.target?.closest?.('[data-tip]')
      if (!el) {
        if (activeEl) hide()
        return
      }
      if (el === activeEl) return
      const text = el.getAttribute('data-tip')
      if (!text) return
      clearTimeout(timer)
      activeEl = el
      timer = setTimeout(() => {
        const r = el.getBoundingClientRect()
        const x = Math.max(12, Math.min(window.innerWidth - 280, r.left))
        const above = r.top > 72
        const y = above ? r.top - 8 : r.bottom + 8
        setTip({ text, x, y, above })
      }, 260)
    }

    const onOut = (e) => {
      if (!activeEl) return
      const next = e.relatedTarget?.closest?.('[data-tip]')
      if (next === activeEl) return
      hide()
    }

    document.addEventListener('pointerover', onOver)
    document.addEventListener('pointerout', onOut)
    document.addEventListener('pointerdown', hide, true)
    document.addEventListener('scroll', hide, true)
    return () => {
      clearTimeout(timer)
      document.removeEventListener('pointerover', onOver)
      document.removeEventListener('pointerout', onOut)
      document.removeEventListener('pointerdown', hide, true)
      document.removeEventListener('scroll', hide, true)
    }
  }, [])

  function handleNavigate(next) {
    if (next !== view) {
      setView(next)
    }
  }

  function enqueueSingle({ url, format, title, site, options }) {
    const id = crypto.randomUUID()
    const item = {
      id,
      url,
      format,
      title,
      site,
      outputDir: config.output_dir,
      template: config.filename_template,
      options,
      batch: false,
      status: 'downloading',
      percent: 0,
      statusText: 'Starting… · Speed — · ETA —',
      filepath: null,
      error: '',
    }
    setQueue((prev) => [item, ...prev])
    invoke('start_download', {
      id,
      url,
      format,
      outputDir: item.outputDir,
      template: item.template,
      title,
      site,
      options,
    }).catch((err) => {
      setQueue((prev) =>
        prev.map((q) =>
          q.id === id ? { ...q, status: 'failed', statusText: `Failed · ${err}`, error: String(err) } : q
        )
      )
    })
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
      batch: true,
      status: 'queued',
      percent: 0,
      statusText: 'Queued',
      filepath: null,
      error: '',
    }))
    setQueue((prev) => pumpQueue([...items, ...prev]))
    showToast(`Added ${urls.length} link${urls.length === 1 ? '' : 's'} to the queue`)
  }

  async function handleCancel(item) {
    if (item.status === 'queued') {
      setQueue((prev) =>
        pumpQueue(
          prev.map((q) => (q.id === item.id ? { ...q, status: 'cancelled', statusText: 'Cancelled' } : q))
        )
      )
      return
    }
    setQueue((prev) =>
      prev.map((q) =>
        q.id === item.id
          ? { ...q, status: 'cancelling', statusText: 'Cancelling · Stopping worker…' }
          : q
      )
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

  async function handlePickFolder() {
    const picked = await invoke('pick_folder', { initial: config.output_dir || null })
    if (picked) {
      await patchConfig({ output_dir: picked })
      showToast('Download folder saved; queued jobs keep their destination')
    }
  }

  async function handlePickCookies() {
    const picked = await invoke('pick_cookies_file', { initial: config.cookies_file || null })
    if (picked) {
      await patchConfig({ cookies_file: picked })
      showToast('Cookies file saved for future previews and downloads')
    }
  }

  async function handleOpenPath(path) {
    if (!path) {
      setModal({
        kind: 'details',
        title: 'File not found',
        body: 'The file may have been moved or removed. This history record has been kept.',
      })
      return
    }
    try {
      await invoke('open_path', { path })
    } catch (err) {
      setModal({ kind: 'details', title: 'Could not open file', body: String(err) })
    }
  }

  async function handleRevealFolder(path) {
    if (!path) {
      setModal({
        kind: 'details',
        title: 'File not found',
        body: 'The file may have been moved or removed. This history record has been kept.',
      })
      return
    }
    try {
      await invoke('reveal_in_folder', { path })
    } catch (err) {
      setModal({ kind: 'details', title: 'Could not open folder', body: String(err) })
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
          ? `Update available: ${res.latest} (current ${res.current})`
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
    setUpdateStatus({ error: false, text: 'Updating yt-dlp…' })
    try {
      const res = await invoke('run_ytdlp_update', { channel: config.ytdlp_channel || 'stable' })
      if (res.ok) {
        setUpdateStatus({ error: false, text: `Updated to ${res.version}` })
        showToast(`yt-dlp updated to ${res.version}`)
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
        kind: 'details',
        title: 'Downloads in progress',
        body: 'Cancel active downloads and wait for them to stop before closing GetRip.',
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

      <div className="workspace">
        <Sidebar
          view={view}
          onNavigate={handleNavigate}
          activeCount={activeJobs}
          onToggleTheme={() =>
            patchConfig({ theme: config.theme === 'dark' ? 'light' : 'dark' })
          }
          onOpenGitHub={() =>
            invoke('open_external_url', {
              url: config.github_repo_url || DEFAULT_CONFIG.github_repo_url,
            }).catch((err) => showToast(String(err), true))
          }
          reducedMotion={Boolean(config.reduced_motion)}
          navFill={navFill}
        />

        <main className="stage">
          {view === 'downloads' && (
            <DownloadsView
              config={config}
              queue={queue}
              urlInputRef={urlInputRef}
              accentHex={accentHex}
              onPickFolder={handlePickFolder}
              onOpenFolder={() => handleOpenPath(config.output_dir)}
              onEnqueueSingle={enqueueSingle}
              onEnqueueBatch={enqueueBatch}
              onCancelItem={handleCancel}
              onRemoveItem={(id) => setQueue((prev) => prev.filter((q) => q.id !== id))}
              onRetryItem={handleRetry}
              onClearCompleted={() =>
                setQueue((prev) => prev.filter((q) => q.status !== 'complete'))
              }
              onOpenDetails={(title, body) => setModal({ kind: 'details', title, body })}
              onOpenFile={handleOpenPath}
              onToast={showToast}
            />
          )}

          {view === 'history' && (
            <HistoryView
              history={history}
              onOpenFile={handleOpenPath}
              onRevealFolder={handleRevealFolder}
              onRemoveItem={async (idx) => {
                const updated = await invoke('remove_history_item', { index: idx })
                setHistory(updated)
              }}
              onClearAll={() =>
                setModal({
                  kind: 'confirm',
                  title: 'Clear history?',
                  body: 'Remove all history records? Downloaded files will not be deleted.',
                  onConfirm: async () => {
                    const updated = await invoke('clear_history')
                    setHistory(updated)
                    setModal(null)
                  },
                })
              }
            />
          )}

          {view === 'settings' && (
            <SettingsView
              config={config}
              appVersion={appVersion}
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
        </main>
      </div>

      {modal && (
        <div
          className="modal-backdrop"
          onClick={(e) => e.target === e.currentTarget && setModal(null)}
        >
          <div className="modal-card" role="dialog" aria-modal="true" aria-label={modal.title}>
            <h3>{modal.title}</h3>
            <pre className="modal-pre">{modal.body}</pre>
            <div className="modal-actions">
              {modal.kind === 'details' && (
                <button
                  type="button"
                  className="util-btn sm"
                  onClick={() => {
                    navigator.clipboard?.writeText(modal.body)
                    showToast('Copied details to clipboard')
                  }}
                >
                  Copy details
                </button>
              )}
              {modal.kind === 'confirm' && (
                <button type="button" className="util-btn sm danger" onClick={modal.onConfirm}>
                  Clear all
                </button>
              )}
              <button type="button" className="util-btn sm" onClick={() => setModal(null)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {toast && (
        <div className={`toast ${toast.error ? 'err' : ''}`} role="status">
          {toast.message}
        </div>
      )}

      {tip && (
        <div
          id="tooltip"
          role="tooltip"
          style={{
            left: tip.x,
            top: tip.y,
            transform: tip.above ? 'translateY(-100%)' : 'none',
          }}
        >
          {tip.text}
        </div>
      )}
    </div>
  )
}
