import { useEffect, useRef, useState } from 'react'
import { FolderOpen, ClipboardPaste, AlertTriangle } from 'lucide-react'
import { CardBeam, LiquidIndicator, MetalButton, OrbSpinner } from '../Effects'
import {
  CONTAINERS,
  FORMAT_BASES,
  combineFormat,
  formatDuration,
  parseBatch,
  splitFormat,
  validUrl,
} from '../formats'
import { invoke, readClipboard } from '../api'

export default function DownloadsView({
  config,
  queue,
  urlInputRef,
  accentHex,
  onPickFolder,
  onOpenFolder,
  onEnqueueSingle,
  onEnqueueBatch,
  onCancelItem,
  onRemoveItem,
  onRetryItem,
  onClearCompleted,
  onOpenDetails,
  onOpenFile,
  onToast,
}) {
  const [batchOpen, setBatchOpen] = useState(false)
  const [urlText, setUrlText] = useState('')
  const [fetching, setFetching] = useState(false)
  const [preview, setPreview] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [errorInfo, setErrorInfo] = useState(null)

  const initialFmt = splitFormat(config.default_format)
  const [formatBase, setFormatBase] = useState(initialFmt.base)
  const [container, setContainer] = useState(initialFmt.container)

  const [optPlaylist, setOptPlaylist] = useState(Boolean(config.allow_playlist))
  const [playlistItems, setPlaylistItems] = useState('')
  const [optSubs, setOptSubs] = useState(Boolean(config.embed_subs))
  const [optEmbed, setOptEmbed] = useState(Boolean(config.embed_metadata))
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
    setOptChapters(Boolean(config.embed_chapters))
    setOptSponsorblock(Boolean(config.sponsorblock_remove))
  }, [
    config.allow_playlist,
    config.embed_subs,
    config.embed_metadata,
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
        onToast('Clipboard is empty.', true)
        return
      }
      setUrlText(text)
      setErrorInfo(null)
    } catch {
      onToast('Could not read text from the clipboard.', true)
    }
  }

  async function handlePreview(overrideUrl) {
    const target = (overrideUrl ?? urlText).trim()
    if (!validUrl(target)) {
      setErrorInfo({ summary: 'Enter a valid http or https media URL.', details: '' })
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
      const msg = String(err || 'Failed fetching details.')
      const [first] = msg.split('\n')
      setErrorInfo({ summary: first || 'Failed fetching details.', details: msg })
    } finally {
      if (rid === reqIdRef.current) setFetching(false)
    }
  }

  function handleSingleDownload() {
    const target = urlText.trim()
    if (!validUrl(target)) {
      setErrorInfo({ summary: 'Enter a valid http or https media URL.', details: '' })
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
        chapters: optChapters,
        sponsorblock: optSponsorblock,
        impersonate: Boolean(matched?.impersonate_recommended),
      },
    })
  }

  function handleBatchAdd() {
    if (batchCheck.invalid.length > 0 || batchCheck.urls.length === 0) {
      setErrorInfo({
        summary:
          batchCheck.invalid.length > 0
            ? 'Fix the marked lines before adding this batch.'
            : 'Paste at least one valid media URL.',
        details: '',
      })
      return
    }
    setErrorInfo(null)
    onEnqueueBatch(batchCheck.urls, selectedFormat, {
      playlist: optPlaylist,
      subs: optSubs,
      embed: optEmbed,
      chapters: optChapters,
      sponsorblock: optSponsorblock,
    })
    setBatchRaw('')
  }

  return (
    <section className="view" aria-label="Downloads">
      <header className="view-head">
        <h1>Downloads</h1>
      </header>

      <div className="mode-tabs liquid-wrap" ref={tabsRef} role="tablist" aria-label="Input mode">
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
          Single link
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

      <div className="card composer">
        <CardBeam
          kind="send"
          active={fetching}
          paused={reduced}
          color={accentHex}
        />

        {!batchOpen ? (
          <div>
            <label className="field-label" htmlFor="media-url-input">
              Media URL
            </label>
            <div className="url-row">
              <input
                ref={urlInputRef}
                id="media-url-input"
                type="url"
                className="glass-input"
                style={{ flex: 1 }}
                placeholder="https://…"
                value={urlText}
                onChange={(e) => {
                  setUrlText(e.target.value)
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
                    <span>Loading…</span>
                  </>
                ) : (
                  <span>Preview</span>
                )}
              </MetalButton>
            </div>

            {preview && previewUrl === urlText.trim() && (
              <div className="preview-box">
                <div className="preview-thumb">
                  {preview.thumbnail ? (
                    <img src={preview.thumbnail} alt="" />
                  ) : (
                    <span>Preview</span>
                  )}
                </div>
                <div className="preview-info">
                  <div className="preview-title" title={preview.title}>
                    {preview.title}
                  </div>
                  <div className="preview-meta">
                    {preview.uploader} · {formatDuration(preview.duration)}
                    {preview.max_height ? ` · Up to ${preview.max_height}p` : ''}
                    {preview.is_playlist
                      ? ` · Playlist (${preview.playlist_count ?? '?'} items)`
                      : ''}
                  </div>
                  <div className="chip-row">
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
                        className="glass-input playlist-range"
                        placeholder="e.g. 1-5"
                        value={playlistItems}
                        onChange={(e) => setPlaylistItems(e.target.value)}
                        title="Optional playlist item range (e.g. 1-5,8)"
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
                </div>
              </div>
            )}

            <div className="actions-row">
              <div className="format-group">
                <label className="field-label" htmlFor="single-format" style={{ margin: 0 }}>
                  Format
                </label>
                <select
                  id="single-format"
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
            <label
              className="field-label"
              htmlFor="batch-urls"
              data-tip={`One URL per line. Up to ${config.max_concurrent} run at once.`}
            >
              Links
            </label>
            <textarea
              id="batch-urls"
              className="glass-textarea"
              placeholder="https://youtube.com/watch?v=…&#10;https://vimeo.com/…"
              value={batchRaw}
              onChange={(e) => {
                setBatchRaw(e.target.value)
                if (errorInfo) setErrorInfo(null)
              }}
            />
            <div
              style={{
                marginTop: 6,
                fontSize: 12,
                color: batchCheck.invalid.length ? 'var(--danger)' : 'var(--text-3)',
              }}
            >
              {batchCheck.urls.length} valid links
              {batchCheck.invalid.length > 0
                ? ` · Fix line(s): ${batchCheck.invalid.join(', ')}`
                : ''}
            </div>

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
              </div>
              <div className="spacer" />
              <MetalButton
                variant="chromatic"
                paused={reduced}
                onClick={handleBatchAdd}
              >
                <span>Add to queue</span>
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
                onClick={() => onOpenDetails('Preview details', errorInfo.details)}
              >
                Details
              </button>
            )}
          </div>
        )}
      </div>

      <div className="dest-bar">
        <span className="dest-label">Save to</span>
        <input
          type="text"
          className="glass-input"
          readOnly
          value={config.output_dir || ''}
          aria-label="Download folder"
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
          Clear completed
        </button>
      </div>

      <div className="scroll-list">
        {queue.length === 0 ? (
          <div className="card empty-state">
            <strong>No downloads yet</strong>
            <span>Paste a link above to get started.</span>
          </div>
        ) : (
          queue.map((item) => {
            const isActive = item.status === 'downloading' || item.status === 'processing'
            const isDone = item.status === 'complete'
            const isFail = item.status === 'failed'
            const terminal = ['complete', 'failed', 'cancelled'].includes(item.status)
            return (
              <div key={item.id} className="card queue-card">
                <CardBeam kind="send" active={isActive} paused={reduced} color={accentHex} />
                <div className="queue-top">
                  <div className="queue-meta">
                    <div className="queue-title" title={item.title}>
                      {item.title}
                    </div>
                    <div className={`queue-status ${isDone ? 'ok' : isFail ? 'err' : ''}`}>
                      {(item.status === 'processing' || (isActive && item.percent === 0)) && !reduced && (
                        <OrbSpinner state="working" paused={reduced} color={accentHex} />
                      )}
                      <span>{item.statusText}</span>
                    </div>
                  </div>
                  <div className="queue-btns">
                    {isDone && item.filepath && (
                      <button
                        type="button"
                        className="util-btn sm"
                        onClick={() => onOpenFile(item.filepath)}
                      >
                        Open
                      </button>
                    )}
                    {isFail && (
                      <>
                        <button
                          type="button"
                          className="util-btn sm"
                          onClick={() => onOpenDetails('Download details', item.error || item.title)}
                        >
                          Details
                        </button>
                        <button
                          type="button"
                          className="util-btn sm"
                          onClick={() => onRetryItem(item)}
                        >
                          Retry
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
                    className={`progress-fill ${isDone ? 'complete' : isFail ? 'failed' : isActive ? 'shimmer' : ''}`}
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
