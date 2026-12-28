import { useEffect, useRef, useState } from 'react'
import {
  FolderOpen,
  ClipboardPaste,
  AlertTriangle,
  Scissors,
  Pause,
  Play,
  RotateCcw,
  Share2,
} from 'lucide-react'
import { CardBeam, LiquidIndicator, MetalButton, OrbSpinner } from '../Effects'
import {
  CONTAINERS,
  FORMAT_BASES,
  combineFormat,
  formatDuration,
  formatSize,
  parseBatch,
  splitFormat,
  validTimecode,
  validUrl,
} from '../formats'
import { invoke, readClipboard } from '../api'

export default function DownloadsView({
  config,
  queue,
  urlText,
  onUrlTextChange,
  initialPreview,
  urlInputRef,
  accentHex,
  isleitReady,
  onPickFolder,
  onOpenFolder,
  onEnqueueSingle,
  onEnqueueBatch,
  onPauseItem,
  onResumeItem,
  onCancelItem,
  onRemoveItem,
  onRetryItem,
  onClearCompleted,
  onOpenDetails,
  onOpenFile,
  onRevealFolder,
  onSendToIsleit,
  onToast,
}) {
  const [batchOpen, setBatchOpen] = useState(false)
  const [fetching, setFetching] = useState(false)
  const [preview, setPreview] = useState(initialPreview || null)
  const [previewUrl, setPreviewUrl] = useState(initialPreview ? urlText : '')
  const [errorInfo, setErrorInfo] = useState(null)

  const initialFmt = splitFormat(config.default_format)
  const [formatBase, setFormatBase] = useState(initialFmt.base)
  const [container, setContainer] = useState(initialFmt.container)

  const [optPlaylist, setOptPlaylist] = useState(Boolean(config.allow_playlist))
  const [playlistItems, setPlaylistItems] = useState('')
  const [optTrim, setOptTrim] = useState(false)
  const [trimStart, setTrimStart] = useState('')
  const [trimEnd, setTrimEnd] = useState('')
  const [optSubs, setOptSubs] = useState(Boolean(config.embed_subs))
  const [optEmbed, setOptEmbed] = useState(Boolean(config.embed_metadata))
  const [optThumb, setOptThumb] = useState(Boolean(config.embed_thumbnail))
  const [optChapters, setOptChapters] = useState(Boolean(config.embed_chapters))
  const [optSponsorblock, setOptSponsorblock] = useState(Boolean(config.sponsorblock_remove))

  const [batchRaw, setBatchRaw] = useState('')
  const tabsRef = useRef(null)
  const reqIdRef = useRef(0)

  useEffect(() => {
    const parsed = splitFormat(config.default_format)
    setFormatBase(parsed.base)
    setContainer(parsed.container)
  }, [config.default_format])

  useEffect(() => {
    setOptPlaylist(Boolean(config.allow_playlist))
    setOptSubs(Boolean(config.embed_subs))
    setOptEmbed(Boolean(config.embed_metadata))
    setOptThumb(Boolean(config.embed_thumbnail))
    setOptChapters(Boolean(config.embed_chapters))
    setOptSponsorblock(Boolean(config.sponsorblock_remove))
  }, [
    config.allow_playlist,
    config.embed_subs,
    config.embed_metadata,
    config.embed_thumbnail,
    config.embed_chapters,
    config.sponsorblock_remove,
  ])

  const reduced = Boolean(config.reduced_motion)
  const isAudio = formatBase.startsWith('audio:')
  const selectedFormat = combineFormat(formatBase, container)
  const batchCheck = parseBatch(batchRaw)

  const activeCount = queue.filter((j) =>
    ['downloading', 'processing', 'cancelling'].includes(j.status)
  ).length
  const waitingCount = queue.filter((j) => j.status === 'queued').length

  async function handlePaste() {
    try {
      const text = await readClipboard()
      if (!text) {
        onToast('Clipboard empty', true)
        return
      }
      if (text.includes('\n')) {
        setBatchOpen(true)
        setBatchRaw(text)
      } else {
        onUrlTextChange(text)
      }
      setErrorInfo(null)
    } catch {
      onToast('Clipboard unavailable', true)
    }
  }

  async function handlePreview(overrideUrl) {
    const target = (overrideUrl ?? urlText).trim()
    if (!validUrl(target)) {
      setErrorInfo({ summary: 'Invalid URL', details: '' })
      return
    }
    const rid = ++reqIdRef.current
    setFetching(true)
    setErrorInfo(null)
    setPreview(null)
    try {
      const info = await invoke('fetch_media_metadata', {
        url: target,
        playlist: optPlaylist,
      })
      if (rid !== reqIdRef.current) return
      setPreview(info)
      setPreviewUrl(target)
      if (info.is_playlist) {
        setOptPlaylist(true)
      }
    } catch (err) {
      if (rid !== reqIdRef.current) return
      const msg = String(err || 'Preview failed')
      const [first] = msg.split('\n')
      setErrorInfo({ summary: first || 'Preview failed', details: msg })
    } finally {
      if (rid === reqIdRef.current) setFetching(false)
    }
  }

  function handleSingleDownload() {
    const target = urlText.trim()
    if (!validUrl(target)) {
      setErrorInfo({ summary: 'Invalid URL', details: '' })
      return
    }
    if (optTrim && (!validTimecode(trimStart) || !validTimecode(trimEnd))) {
      setErrorInfo({ summary: 'Invalid timecode (MM:SS)', details: '' })
      return
    }
    const matched = preview && previewUrl === target ? preview : null
    onEnqueueSingle({
      url: matched?.webpage_url || target,
      format: selectedFormat,
      title: matched?.title || target,
      site: matched?.extractor || '',
      options: {
        playlist: optPlaylist,
        playlist_items: optPlaylist && playlistItems.trim() ? playlistItems.trim() : null,
        subs: optSubs,
        embed: optEmbed,
        thumbnail: optThumb,
        chapters: optChapters,
        sponsorblock: optSponsorblock,
        impersonate: Boolean(matched?.impersonate_recommended),
        trim_start: optTrim && trimStart.trim() ? trimStart.trim() : null,
        trim_end: optTrim && trimEnd.trim() ? trimEnd.trim() : null,
      },
    })
  }

  function handleBatchAdd() {
    if (batchCheck.invalid.length > 0 || batchCheck.urls.length === 0) {
      setErrorInfo({
        summary:
          batchCheck.invalid.length > 0
            ? `Invalid lines: ${batchCheck.invalid.join(', ')}`
            : 'No valid URLs',
        details: '',
      })
      return
    }
    setErrorInfo(null)
    onEnqueueBatch(batchCheck.urls, selectedFormat, {
      playlist: optPlaylist,
      subs: optSubs,
      embed: optEmbed,
      thumbnail: optThumb,
      chapters: optChapters,
      sponsorblock: optSponsorblock,
    })
    setBatchRaw('')
  }

  const previewMetaParts = preview
    ? [
        preview.uploader,
        formatDuration(preview.duration),
        preview.max_height ? `${preview.max_height}p` : '',
        preview.vcodecs?.length ? preview.vcodecs.slice(0, 2).join('/') : '',
        formatSize(preview.filesize_approx),
        preview.is_playlist ? `${preview.playlist_count ?? '?'} items` : '',
      ].filter(Boolean)
    : []

  return (
    <section className="view" aria-label="Downloads">
      <header className="view-head">
        <h1>Downloads</h1>
        <div className="mode-tabs liquid-wrap" ref={tabsRef} role="tablist" aria-label="Mode" style={{ marginBottom: 0 }}>
          <LiquidIndicator
            containerRef={tabsRef}
            activeSelector='[aria-selected="true"]'
            activeKey={batchOpen}
            fillColor={accentHex}
            solid
            paused={reduced}
          />
          <button
            type="button"
            role="tab"
            className="mode-tab"
            aria-selected={!batchOpen}
            onClick={() => {
              setBatchOpen(false)
              setErrorInfo(null)
            }}
          >
            Single
          </button>
          <button
            type="button"
            role="tab"
            className="mode-tab"
            aria-selected={batchOpen}
            onClick={() => {
              setBatchOpen(true)
              setErrorInfo(null)
            }}
          >
            Batch
          </button>
        </div>
      </header>

      <div className="panel composer">
        <CardBeam kind="send" active={fetching} paused={reduced} color={accentHex} />

        {!batchOpen ? (
          <div>
            <div className="url-row">
              <input
                ref={urlInputRef}
                id="media-url-input"
                type="url"
                aria-label="Media URL"
                className="glass-input"
                style={{ flex: 1 }}
                placeholder="https://…"
                value={urlText}
                onChange={(e) => {
                  onUrlTextChange(e.target.value)
                  if (errorInfo) setErrorInfo(null)
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') handlePreview()
                }}
                spellCheck={false}
              />
              <button type="button" className="util-btn" onClick={handlePaste}>
                <ClipboardPaste size={14} aria-hidden="true" />
                <span>Paste</span>
              </button>
              <MetalButton
                variant="silver"
                active={fetching}
                paused={reduced}
                disabled={fetching}
                onClick={() => handlePreview()}
              >
                {fetching ? (
                  <>
                    <OrbSpinner state="connecting" paused={reduced} color={accentHex} />
                    <span>Probing</span>
                  </>
                ) : (
                  <span>Preview</span>
                )}
              </MetalButton>
            </div>

            {preview && previewUrl === urlText.trim() && (
              <div className="preview-box">
                <div className="preview-thumb">
                  {preview.thumbnail ? <img src={preview.thumbnail} alt="" /> : <span>Media</span>}
                </div>
                <div className="preview-info">
                  <div className="preview-title" title={preview.title}>
                    {preview.title}
                  </div>
                  <div className="preview-meta">{previewMetaParts.join(' · ')}</div>
                </div>
              </div>
            )}

            <div className="chip-row">
              <button
                type="button"
                className="chip-toggle"
                aria-pressed={optTrim}
                onClick={() => setOptTrim((v) => !v)}
              >
                <Scissors size={12} aria-hidden="true" />
                <span>Trim</span>
              </button>
              {optTrim && (
                <div className="trim-group">
                  <input
                    type="text"
                    aria-label="Start time"
                    className="glass-input inline-field"
                    placeholder="00:00"
                    value={trimStart}
                    onChange={(e) => setTrimStart(e.target.value)}
                  />
                  <span>–</span>
                  <input
                    type="text"
                    aria-label="End time"
                    className="glass-input inline-field"
                    placeholder="01:30"
                    value={trimEnd}
                    onChange={(e) => setTrimEnd(e.target.value)}
                  />
                </div>
              )}
              <button
                type="button"
                className="chip-toggle"
                aria-pressed={optPlaylist}
                onClick={() => setOptPlaylist((v) => !v)}
              >
                Playlist
              </button>
              {optPlaylist && (
                <input
                  type="text"
                  aria-label="Playlist items"
                  className="glass-input inline-field"
                  placeholder="1-5"
                  value={playlistItems}
                  onChange={(e) => setPlaylistItems(e.target.value)}
                />
              )}
              <button
                type="button"
                className="chip-toggle"
                aria-pressed={optSubs}
                onClick={() => setOptSubs((v) => !v)}
              >
                Subtitles
              </button>
              <button
                type="button"
                className="chip-toggle"
                aria-pressed={optThumb}
                onClick={() => setOptThumb((v) => !v)}
              >
                Thumbnail
              </button>
              <button
                type="button"
                className="chip-toggle"
                aria-pressed={optEmbed}
                onClick={() => setOptEmbed((v) => !v)}
              >
                Metadata
              </button>
              <button
                type="button"
                className="chip-toggle"
                aria-pressed={optChapters}
                onClick={() => setOptChapters((v) => !v)}
              >
                Chapters
              </button>
              <button
                type="button"
                className="chip-toggle"
                aria-pressed={optSponsorblock}
                onClick={() => setOptSponsorblock((v) => !v)}
              >
                SponsorBlock
              </button>
            </div>

            <div className="actions-row">
              <div className="format-group">
                <select
                  aria-label="Format"
                  className="glass-select"
                  value={formatBase}
                  onChange={(e) => setFormatBase(e.target.value)}
                >
                  {FORMAT_BASES.map((f) => (
                    <option key={f.value} value={f.value}>
                      {f.label}
                    </option>
                  ))}
                </select>
                {!isAudio && (
                  <select
                    aria-label="Container"
                    className="glass-select"
                    value={container}
                    onChange={(e) => setContainer(e.target.value)}
                  >
                    {CONTAINERS.map((c) => (
                      <option key={c} value={c}>
                        {c.toUpperCase()}
                      </option>
                    ))}
                  </select>
                )}
              </div>
              <div className="spacer" />
              <MetalButton
                variant="chromatic"
                paused={reduced}
                disabled={!validUrl(urlText)}
                onClick={handleSingleDownload}
              >
                <span>Download</span>
              </MetalButton>
            </div>
          </div>
        ) : (
          <div>
            <textarea
              id="batch-urls"
              aria-label="Batch URLs"
              className="glass-textarea"
              placeholder="https://…"
              value={batchRaw}
              onChange={(e) => {
                setBatchRaw(e.target.value)
                if (errorInfo) setErrorInfo(null)
              }}
            />
            <div className="actions-row">
              <div className="format-group">
                <select
                  aria-label="Batch format"
                  className="glass-select"
                  value={formatBase}
                  onChange={(e) => setFormatBase(e.target.value)}
                >
                  {FORMAT_BASES.map((f) => (
                    <option key={f.value} value={f.value}>
                      {f.label}
                    </option>
                  ))}
                </select>
                {!isAudio && (
                  <select
                    aria-label="Batch container"
                    className="glass-select"
                    value={container}
                    onChange={(e) => setContainer(e.target.value)}
                  >
                    {CONTAINERS.map((c) => (
                      <option key={c} value={c}>
                        {c.toUpperCase()}
                      </option>
                    ))}
                  </select>
                )}
                <span style={{ fontSize: 12, color: batchCheck.invalid.length ? 'var(--danger)' : 'var(--text-3)' }}>
                  {batchCheck.urls.length} valid
                </span>
              </div>
              <div className="spacer" />
              <MetalButton variant="chromatic" paused={reduced} onClick={handleBatchAdd}>
                <span>Queue All</span>
              </MetalButton>
            </div>
          </div>
        )}

        {errorInfo && (
          <div className="error-strip" role="alert">
            <AlertTriangle size={14} aria-hidden="true" />
            <span>{errorInfo.summary}</span>
            {errorInfo.details && (
              <button
                type="button"
                className="util-btn sm"
                onClick={() => onOpenDetails('Details', errorInfo.details)}
              >
                Details
              </button>
            )}
          </div>
        )}
      </div>

      <div className="dest-bar">
        <span className="dest-label">Folder</span>
        <input
          type="text"
          className="glass-input"
          readOnly
          value={config.output_dir || ''}
          aria-label="Output folder"
        />
        <button type="button" className="util-btn" onClick={onPickFolder}>
          Change
        </button>
        <button type="button" className="util-btn" onClick={onOpenFolder}>
          <FolderOpen size={14} aria-hidden="true" />
          <span>Open</span>
        </button>
      </div>

      <div className="queue-head">
        <h2>
          Queue · {activeCount} active · {waitingCount} waiting
        </h2>
        <button type="button" className="util-btn sm" onClick={onClearCompleted}>
          Clear Done
        </button>
      </div>

      <div className="scroll-list">
        {queue.length === 0 ? (
          <div className="empty-state">No downloads</div>
        ) : (
          queue.map((item) => {
            const isActive = item.status === 'downloading' || item.status === 'processing'
            const isPaused = item.status === 'paused'
            const isDone = item.status === 'complete'
            const isFail = item.status === 'failed'
            const terminal = ['complete', 'failed', 'cancelled'].includes(item.status)
            return (
              <div key={item.id} className="queue-row">
                <div className="queue-top">
                  <div className="queue-meta">
                    <div className="queue-title" title={item.title}>
                      {item.title}
                    </div>
                    <div
                      className={`queue-status ${isDone ? 'ok' : isFail ? 'err' : isPaused ? 'paused' : ''}`}
                    >
                      {(item.status === 'processing' || (isActive && item.percent === 0)) && !reduced && (
                        <OrbSpinner state="working" paused={reduced} color={accentHex} />
                      )}
                      <span>{item.statusText}</span>
                    </div>
                  </div>
                  <div className="queue-btns">
                    {isDone && item.filepath && (
                      <>
                        <button
                          type="button"
                          className="util-btn sm"
                          onClick={() => onOpenFile(item.filepath)}
                        >
                          Open
                        </button>
                        <button
                          type="button"
                          className="util-btn sm"
                          onClick={() => onRevealFolder(item.filepath)}
                        >
                          Folder
                        </button>
                        {isleitReady && (
                          <button
                            type="button"
                            className="util-btn sm accent"
                            onClick={() => onSendToIsleit(item.filepath)}
                          >
                            <Share2 size={12} aria-hidden="true" />
                            <span>Shelf</span>
                          </button>
                        )}
                      </>
                    )}
                    {isActive && (
                      <button
                        type="button"
                        className="util-btn sm"
                        onClick={() => onPauseItem(item)}
                      >
                        <Pause size={12} aria-hidden="true" />
                        <span>Pause</span>
                      </button>
                    )}
                    {isPaused && (
                      <button
                        type="button"
                        className="util-btn sm accent"
                        onClick={() => onResumeItem(item)}
                      >
                        <Play size={12} aria-hidden="true" />
                        <span>Resume</span>
                      </button>
                    )}
                    {isFail && (
                      <>
                        <button
                          type="button"
                          className="util-btn sm"
                          onClick={() => onOpenDetails('Error Details', item.error || item.title)}
                        >
                          Details
                        </button>
                        <button
                          type="button"
                          className="util-btn sm"
                          onClick={() => onRetryItem(item)}
                        >
                          <RotateCcw size={12} aria-hidden="true" />
                          <span>Retry</span>
                        </button>
                      </>
                    )}
                    {!terminal ? (
                      <button
                        type="button"
                        className="util-btn sm"
                        disabled={item.status === 'cancelling'}
                        onClick={() => onCancelItem(item)}
                      >
                        {item.status === 'cancelling' ? 'Stopping' : 'Cancel'}
                      </button>
                    ) : (
                      <button
                        type="button"
                        className="util-btn sm"
                        onClick={() => onRemoveItem(item.id)}
                      >
                        Remove
                      </button>
                    )}
                  </div>
                </div>
                <div className="progress-track">
                  <div
                    className={`progress-fill ${
                      isDone ? 'complete' : isFail ? 'failed' : isPaused ? 'paused' : isActive ? 'shimmer' : ''
                    }`}
                    style={{ width: `${Math.max(0, Math.min(100, isDone ? 100 : item.percent))}%` }}
                  />
                </div>
              </div>
            )
          })
        )}
      </div>
    </section>
  )
}
