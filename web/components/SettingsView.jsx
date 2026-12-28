import { useEffect, useRef, useState } from 'react'
import { LiquidIndicator, MetalButton, OrbSpinner } from '../Effects'
import { ACCENT_CHOICES, PRESETS, clamp, hsvToHex, rgbToHSV } from '../theme'
import { CONTAINERS, FORMAT_BASES, combineFormat, splitFormat } from '../formats'

const COOKIE_BROWSERS = [
  { value: 'none', label: 'None' },
  { value: 'chrome', label: 'Chrome' },
  { value: 'edge', label: 'Edge' },
  { value: 'firefox', label: 'Firefox' },
  { value: 'brave', label: 'Brave' },
  { value: 'opera', label: 'Opera' },
  { value: 'vivaldi', label: 'Vivaldi' },
]

const SETTINGS_TABS = [
  { id: 'general', label: 'General' },
  { id: 'appearance', label: 'Appearance' },
  { id: 'access', label: 'Access' },
  { id: 'engine', label: 'Engine' },
]

function SettingRow({ label, children }) {
  return (
    <div className="s-row">
      <span className="s-label">{label}</span>
      <div className="s-control">{children}</div>
    </div>
  )
}

function SwitchRow({ label, checked, onToggle }) {
  return (
    <SettingRow label={label}>
      <button
        type="button"
        className="switch"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        onClick={() => onToggle(!checked)}
      />
    </SettingRow>
  )
}

function SliderRow({ label, min, max, value, suffix = '', onChange }) {
  const pct = max === min ? 0 : ((value - min) / (max - min)) * 100
  return (
    <SettingRow label={label}>
      <div className="s-slider">
        <input
          type="range"
          min={min}
          max={max}
          value={value}
          style={{ '--p': `${pct}%` }}
          aria-label={label}
          onChange={(e) => onChange(Number(e.target.value))}
        />
        <output>
          {value}
          {suffix}
        </output>
      </div>
    </SettingRow>
  )
}

function SpectrumPicker({ color, opacity, onColorChange, onOpacityChange }) {
  const specRef = useRef(null)
  const hueRef = useRef(null)
  const [hsv, setHsv] = useState(() => rgbToHSV(color))
  const [hexDraft, setHexDraft] = useState(color)

  useEffect(() => {
    setHsv(rgbToHSV(color))
    setHexDraft(color)
  }, [color])

  useEffect(() => {
    const spec = specRef.current
    const hueBar = hueRef.current
    if (!spec || !hueBar) return

    const sw = spec.width
    const sh = spec.height
    const sctx = spec.getContext('2d')
    sctx.fillStyle = `hsl(${hsv.h}, 100%, 50%)`
    sctx.fillRect(0, 0, sw, sh)
    const white = sctx.createLinearGradient(0, 0, sw, 0)
    white.addColorStop(0, '#ffffff')
    white.addColorStop(1, 'rgba(255,255,255,0)')
    sctx.fillStyle = white
    sctx.fillRect(0, 0, sw, sh)
    const black = sctx.createLinearGradient(0, 0, 0, sh)
    black.addColorStop(0, 'rgba(0,0,0,0)')
    black.addColorStop(1, '#000000')
    sctx.fillStyle = black
    sctx.fillRect(0, 0, sw, sh)

    const mx = clamp(hsv.s * sw, 5, sw - 5)
    const my = clamp((1 - hsv.v) * sh, 5, sh - 5)
    sctx.beginPath()
    sctx.arc(mx, my, 5, 0, Math.PI * 2)
    sctx.strokeStyle = '#000000'
    sctx.lineWidth = 3
    sctx.stroke()
    sctx.strokeStyle = '#ffffff'
    sctx.lineWidth = 1.6
    sctx.stroke()

    const hw = hueBar.width
    const hh = hueBar.height
    const hctx = hueBar.getContext('2d')
    const hGrad = hctx.createLinearGradient(0, 0, hw, 0)
    for (let i = 0; i <= 6; i++) {
      hGrad.addColorStop(i / 6, `hsl(${i * 60}, 100%, 50%)`)
    }
    hctx.fillStyle = hGrad
    hctx.fillRect(0, 0, hw, hh)

    const hx = clamp((hsv.h / 360) * hw, 4, hw - 4)
    hctx.fillStyle = '#ffffff'
    hctx.strokeStyle = '#111111'
    hctx.lineWidth = 1.5
    hctx.beginPath()
    hctx.roundRect(hx - 3, 1, 6, hh - 2, 3)
    hctx.fill()
    hctx.stroke()
  }, [hsv])

  function applyNextHsv(next) {
    setHsv(next)
    const hex = hsvToHex(next.h, next.s, next.v)
    setHexDraft(hex)
    onColorChange(hex)
  }

  function bindPointer(mapper) {
    return {
      onPointerDown: (e) => {
        if (e.button !== 0) return
        e.preventDefault()
        const el = e.currentTarget
        el.setPointerCapture(e.pointerId)
        const r = el.getBoundingClientRect()
        mapper((e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height)
      },
      onPointerMove: (e) => {
        const el = e.currentTarget
        if (!el.hasPointerCapture(e.pointerId)) return
        const r = el.getBoundingClientRect()
        mapper((e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height)
      },
      onPointerUp: (e) => {
        const el = e.currentTarget
        if (el.hasPointerCapture(e.pointerId)) el.releasePointerCapture(e.pointerId)
      },
    }
  }

  return (
    <div className="spectrum-grid">
      <div>
        <canvas
          ref={specRef}
          className="spectrum-canvas"
          width={220}
          height={112}
          aria-label="Color spectrum"
          {...bindPointer((x, y) => {
            applyNextHsv({ ...hsv, s: clamp(x, 0, 1), v: 1 - clamp(y, 0, 1) })
          })}
        />
        <canvas
          ref={hueRef}
          className="hue-canvas"
          width={220}
          height={14}
          aria-label="Hue"
          {...bindPointer((x) => {
            applyNextHsv({ ...hsv, h: clamp(x, 0, 1) * 360 })
          })}
        />
      </div>

      <div className="spectrum-controls">
        <div className="s-row" style={{ minHeight: 34, padding: '2px 0', borderBottom: 0 }}>
          <span className="s-label">Hex</span>
          <input
            type="text"
            aria-label="Hex color"
            className="glass-input"
            style={{ width: 98, height: 30, fontFamily: 'ui-monospace, monospace', fontSize: 12 }}
            maxLength={7}
            value={hexDraft}
            onChange={(e) => {
              const v = e.target.value
              setHexDraft(v)
              if (/^#[\da-f]{6}$/i.test(v)) onColorChange(v.toLowerCase())
            }}
          />
        </div>

        <label className="slider-inline">
          <span>Brightness</span>
          <input
            type="range"
            min={4}
            max={98}
            value={Math.round(hsv.v * 100)}
            style={{ '--p': `${((hsv.v * 100 - 4) / 94) * 100}%` }}
            onChange={(e) => applyNextHsv({ ...hsv, v: Number(e.target.value) / 100 })}
          />
          <output>{Math.round(hsv.v * 100)}%</output>
        </label>

        <label className="slider-inline">
          <span>Opacity</span>
          <input
            type="range"
            min={60}
            max={100}
            value={opacity}
            style={{ '--p': `${((opacity - 60) / 40) * 100}%` }}
            onChange={(e) => onOpacityChange(Number(e.target.value))}
          />
          <output>{opacity}%</output>
        </label>
      </div>
    </div>
  )
}

export default function SettingsView({
  config,
  initialTab,
  envDiag,
  checkingUpdate,
  updatingYtdlp,
  updateStatus,
  accentHex,
  resolvedHex,
  onPatchConfig,
  onPickFolder,
  onPickCookiesFile,
  onCheckYtdlp,
  onUpdateYtdlp,
  onRefreshDiag,
}) {
  const [tab, setTab] = useState(initialTab || 'general')
  const tabsRef = useRef(null)

  const [dirDraft, setDirDraft] = useState(config.output_dir || '')
  const [tplDraft, setTplDraft] = useState(config.filename_template || '')
  const [proxyDraft, setProxyDraft] = useState(config.proxy || '')
  const [rateDraft, setRateDraft] = useState(config.rate_limit || '')
  const [subLangDraft, setSubLangDraft] = useState(config.sub_langs || 'en.*,-live_chat')
  const [extraDraft, setExtraDraft] = useState(config.extra_args || '')

  useEffect(() => {
    setDirDraft(config.output_dir || '')
  }, [config.output_dir])
  useEffect(() => {
    setTplDraft(config.filename_template || '')
  }, [config.filename_template])
  useEffect(() => {
    setProxyDraft(config.proxy || '')
  }, [config.proxy])
  useEffect(() => {
    setRateDraft(config.rate_limit || '')
  }, [config.rate_limit])
  useEffect(() => {
    setSubLangDraft(config.sub_langs || 'en.*,-live_chat')
  }, [config.sub_langs])
  useEffect(() => {
    setExtraDraft(config.extra_args || '')
  }, [config.extra_args])

  const parsedFmt = splitFormat(config.default_format)
  const reduced = Boolean(config.reduced_motion)

  return (
    <section className="view" aria-label="Settings">
      <header className="view-head">
        <h1>Settings</h1>
        <div className="mode-tabs liquid-wrap" ref={tabsRef} role="tablist" aria-label="Categories" style={{ marginBottom: 0 }}>
          <LiquidIndicator
            containerRef={tabsRef}
            activeSelector='[aria-selected="true"]'
            activeKey={tab}
            fillColor={accentHex}
            solid
            paused={reduced}
          />
          {SETTINGS_TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              className="mode-tab"
              aria-selected={tab === t.id}
              onClick={() => setTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>
      </header>

      <div className="settings-scroll">
        {tab === 'general' && (
          <>
            <div className="settings-group">
              <h2 className="group-label">Output</h2>
              <div className="rows-list">
                <SettingRow label="Output Folder">
                  <input
                    type="text"
                    className="glass-input w-240"
                    value={dirDraft}
                    onChange={(e) => setDirDraft(e.target.value)}
                    onBlur={() => dirDraft.trim() && onPatchConfig({ output_dir: dirDraft.trim() })}
                    onKeyDown={(e) =>
                      e.key === 'Enter' && dirDraft.trim() && onPatchConfig({ output_dir: dirDraft.trim() })
                    }
                    aria-label="Output folder"
                  />
                  <button type="button" className="util-btn sm" onClick={onPickFolder}>
                    Browse
                  </button>
                </SettingRow>

                <SettingRow label="Default Format">
                  <select
                    className="glass-select"
                    aria-label="Default format"
                    value={parsedFmt.base}
                    onChange={(e) =>
                      onPatchConfig({ default_format: combineFormat(e.target.value, parsedFmt.container) })
                    }
                  >
                    {FORMAT_BASES.map((f) => (
                      <option key={f.value} value={f.value}>
                        {f.label}
                      </option>
                    ))}
                  </select>
                  {!parsedFmt.isAudio && (
                    <select
                      className="glass-select"
                      aria-label="Default container"
                      style={{ minWidth: 92 }}
                      value={parsedFmt.container}
                      onChange={(e) =>
                        onPatchConfig({ default_format: combineFormat(parsedFmt.base, e.target.value) })
                      }
                    >
                      {CONTAINERS.map((c) => (
                        <option key={c} value={c}>
                          {c.toUpperCase()}
                        </option>
                      ))}
                    </select>
                  )}
                </SettingRow>

                <SettingRow label="Filename">
                  <input
                    type="text"
                    className="glass-input w-240"
                    value={tplDraft}
                    onChange={(e) => setTplDraft(e.target.value)}
                    onBlur={() => tplDraft.trim() && onPatchConfig({ filename_template: tplDraft.trim() })}
                    onKeyDown={(e) =>
                      e.key === 'Enter' &&
                      tplDraft.trim() &&
                      onPatchConfig({ filename_template: tplDraft.trim() })
                    }
                    aria-label="Filename template"
                  />
                </SettingRow>

                <SliderRow
                  label="Concurrent"
                  min={1}
                  max={6}
                  value={config.max_concurrent}
                  onChange={(v) => onPatchConfig({ max_concurrent: v })}
                />

                <SettingRow label="Speed Limit">
                  <input
                    type="text"
                    className="glass-input w-140"
                    placeholder="Unlimited"
                    value={rateDraft}
                    onChange={(e) => setRateDraft(e.target.value)}
                    onBlur={() => onPatchConfig({ rate_limit: rateDraft.trim() })}
                    aria-label="Speed limit"
                  />
                </SettingRow>

                <SwitchRow
                  label="Auto Clipboard"
                  checked={Boolean(config.auto_detect_clipboard)}
                  onToggle={(v) => onPatchConfig({ auto_detect_clipboard: v })}
                />

                <SwitchRow
                  label="ISLEit Sync"
                  checked={Boolean(config.isleit_enabled)}
                  onToggle={(v) => onPatchConfig({ isleit_enabled: v })}
                />
              </div>
            </div>

            <div className="settings-group">
              <h2 className="group-label">Media</h2>
              <div className="rows-list">
                <SwitchRow
                  label="Metadata"
                  checked={Boolean(config.embed_metadata)}
                  onToggle={(v) => onPatchConfig({ embed_metadata: v })}
                />
                <SwitchRow
                  label="Thumbnail"
                  checked={Boolean(config.embed_thumbnail)}
                  onToggle={(v) => onPatchConfig({ embed_thumbnail: v })}
                />
                <SwitchRow
                  label="Subtitles"
                  checked={Boolean(config.embed_subs)}
                  onToggle={(v) => onPatchConfig({ embed_subs: v })}
                />
                {config.embed_subs && (
                  <SettingRow label="Languages">
                    <input
                      type="text"
                      className="glass-input w-180"
                      value={subLangDraft}
                      onChange={(e) => setSubLangDraft(e.target.value)}
                      onBlur={() => subLangDraft.trim() && onPatchConfig({ sub_langs: subLangDraft.trim() })}
                      aria-label="Subtitle languages"
                    />
                  </SettingRow>
                )}
                <SwitchRow
                  label="Chapters"
                  checked={Boolean(config.embed_chapters)}
                  onToggle={(v) => onPatchConfig({ embed_chapters: v })}
                />
                <SwitchRow
                  label="Playlists"
                  checked={Boolean(config.allow_playlist)}
                  onToggle={(v) => onPatchConfig({ allow_playlist: v })}
                />
                <SwitchRow
                  label="SponsorBlock"
                  checked={Boolean(config.sponsorblock_remove)}
                  onToggle={(v) => onPatchConfig({ sponsorblock_remove: v })}
                />
              </div>
            </div>
          </>
        )}

        {tab === 'appearance' && (
          <>
            <div className="settings-group">
              <h2 className="group-label">Theme</h2>
              <div className="rows-list">
                <SettingRow label="Mode">
                  <select
                    className="glass-select"
                    aria-label="Mode"
                    value={config.theme === 'light' ? 'light' : 'dark'}
                    onChange={(e) => onPatchConfig({ theme: e.target.value })}
                  >
                    <option value="dark">Dark</option>
                    <option value="light">Light</option>
                  </select>
                </SettingRow>

                <SettingRow label="Accent">
                  <select
                    className="glass-select"
                    aria-label="Accent"
                    value={config.accent || 'crimson'}
                    onChange={(e) => onPatchConfig({ accent: e.target.value })}
                  >
                    {ACCENT_CHOICES.map((a) => (
                      <option key={a.key} value={a.key}>
                        {a.name}
                      </option>
                    ))}
                  </select>
                </SettingRow>

                <SwitchRow
                  label="Motion"
                  checked={!reduced}
                  onToggle={(v) => onPatchConfig({ reduced_motion: !v })}
                />
              </div>
            </div>

            <div className="settings-group">
              <h2 className="group-label">Surface</h2>
              <div className="spectrum-panel">
                <div className="preset-row">
                  {PRESETS.map((p) => (
                    <button
                      key={p.key}
                      type="button"
                      className="preset-pill"
                      aria-pressed={config.backdrop === p.key && config.shell_color === p.color}
                      onClick={() =>
                        onPatchConfig({
                          backdrop: p.key,
                          shell_color: p.color,
                          theme: p.mode,
                        })
                      }
                    >
                      <span className="preset-swatch" style={{ background: p.color }} />
                      <span>{p.name}</span>
                    </button>
                  ))}
                </div>

                <SpectrumPicker
                  color={config.shell_color || resolvedHex || '#121212'}
                  opacity={config.shell_opacity ?? 96}
                  onColorChange={(hex) => onPatchConfig({ shell_color: hex })}
                  onOpacityChange={(op) => onPatchConfig({ shell_opacity: op })}
                />
              </div>
            </div>
          </>
        )}

        {tab === 'access' && (
          <>
            <div className="settings-group">
              <h2 className="group-label">Cookies</h2>
              <div className="rows-list">
                <SettingRow label="Browser">
                  <select
                    className="glass-select"
                    aria-label="Browser cookies"
                    value={config.cookies_browser || 'none'}
                    onChange={(e) => onPatchConfig({ cookies_browser: e.target.value })}
                  >
                    {COOKIE_BROWSERS.map((b) => (
                      <option key={b.value} value={b.value}>
                        {b.label}
                      </option>
                    ))}
                  </select>
                </SettingRow>

                <SettingRow label="Cookie File">
                  <input
                    type="text"
                    className="glass-input w-220"
                    placeholder="None"
                    value={config.cookies_file || ''}
                    readOnly
                    aria-label="Cookie file"
                  />
                  <button type="button" className="util-btn sm" onClick={onPickCookiesFile}>
                    Browse
                  </button>
                  {config.cookies_file && (
                    <button
                      type="button"
                      className="util-btn sm"
                      onClick={() => onPatchConfig({ cookies_file: '' })}
                    >
                      Clear
                    </button>
                  )}
                </SettingRow>
              </div>
            </div>

            <div className="settings-group">
              <h2 className="group-label">Network</h2>
              <div className="rows-list">
                <SettingRow label="Impersonate">
                  <select
                    className="glass-select"
                    aria-label="Impersonate"
                    value={config.impersonate_mode || 'auto'}
                    onChange={(e) => onPatchConfig({ impersonate_mode: e.target.value })}
                  >
                    <option value="auto">Auto</option>
                    <option value="always">Always</option>
                    <option value="off">Off</option>
                  </select>
                </SettingRow>

                <SwitchRow
                  label="Geo Bypass"
                  checked={Boolean(config.geo_bypass)}
                  onToggle={(v) => onPatchConfig({ geo_bypass: v })}
                />

                <SwitchRow
                  label="JS Solver"
                  checked={Boolean(config.remote_ejs)}
                  onToggle={(v) => onPatchConfig({ remote_ejs: v })}
                />

                <SettingRow label="Proxy">
                  <input
                    type="text"
                    className="glass-input w-220"
                    placeholder="None"
                    value={proxyDraft}
                    onChange={(e) => setProxyDraft(e.target.value)}
                    onBlur={() => onPatchConfig({ proxy: proxyDraft.trim() })}
                    aria-label="Proxy"
                  />
                </SettingRow>

                <SliderRow
                  label="Fragments"
                  min={1}
                  max={16}
                  value={config.concurrent_fragments}
                  onChange={(v) => onPatchConfig({ concurrent_fragments: v })}
                />

                <SliderRow
                  label="Retries"
                  min={1}
                  max={30}
                  value={config.retries}
                  onChange={(v) => onPatchConfig({ retries: v })}
                />

                <SettingRow label="Extra Flags">
                  <input
                    type="text"
                    className="glass-input w-240"
                    style={{ fontFamily: 'ui-monospace, monospace', fontSize: 12 }}
                    placeholder="None"
                    value={extraDraft}
                    onChange={(e) => setExtraDraft(e.target.value)}
                    onBlur={() => onPatchConfig({ extra_args: extraDraft.trim() })}
                    aria-label="Extra flags"
                  />
                </SettingRow>
              </div>
            </div>
          </>
        )}

        {tab === 'engine' && (
          <>
            <div className="settings-group">
              <h2 className="group-label">Tools</h2>
              <div className="engine-grid">
                <div className="engine-tile">
                  <div className="k">yt-dlp</div>
                  <div className={`v ${envDiag?.ytdlp_exists ? '' : 'miss'}`}>
                    {envDiag ? (envDiag.ytdlp_exists ? envDiag.ytdlp_version : 'Missing') : '—'}
                  </div>
                </div>
                <div className="engine-tile">
                  <div className="k">FFmpeg</div>
                  <div className={`v ${envDiag?.ffmpeg_exists ? '' : 'miss'}`}>
                    {envDiag ? (envDiag.ffmpeg_exists ? envDiag.ffmpeg_version : 'Missing') : '—'}
                  </div>
                </div>
                <div className="engine-tile">
                  <div className="k">FFprobe</div>
                  <div className={`v ${envDiag?.ffprobe_exists ? '' : 'miss'}`}>
                    {envDiag ? (envDiag.ffprobe_exists ? envDiag.ffprobe_version : 'Missing') : '—'}
                  </div>
                </div>
                <div className="engine-tile">
                  <div className="k">Deno</div>
                  <div className={`v ${envDiag?.deno_exists ? '' : 'miss'}`}>
                    {envDiag ? (envDiag.deno_exists ? envDiag.deno_version : 'Missing') : '—'}
                  </div>
                </div>
              </div>
            </div>

            <div className="settings-group">
              <h2 className="group-label">Updates</h2>
              <div className="rows-list">
                <SettingRow label="Channel">
                  <select
                    className="glass-select"
                    aria-label="Update channel"
                    value={config.ytdlp_channel || 'stable'}
                    onChange={(e) => onPatchConfig({ ytdlp_channel: e.target.value })}
                  >
                    <option value="stable">Stable</option>
                    <option value="nightly">Nightly</option>
                  </select>
                </SettingRow>

                <SettingRow label="yt-dlp">
                  <button type="button" className="util-btn sm" onClick={onRefreshDiag}>
                    Refresh
                  </button>
                  <button
                    type="button"
                    className="util-btn sm"
                    disabled={checkingUpdate || updatingYtdlp}
                    onClick={onCheckYtdlp}
                  >
                    {checkingUpdate ? 'Checking' : 'Check'}
                  </button>
                  <MetalButton
                    variant="chromatic"
                    className="sm"
                    active={updatingYtdlp}
                    paused={reduced}
                    disabled={updatingYtdlp || checkingUpdate}
                    onClick={onUpdateYtdlp}
                  >
                    {updatingYtdlp ? (
                      <>
                        <OrbSpinner state="connecting" paused={reduced} color={accentHex} />
                        <span>Updating</span>
                      </>
                    ) : (
                      <span>{envDiag && !envDiag.ytdlp_exists ? 'Install' : 'Update'}</span>
                    )}
                  </MetalButton>
                </SettingRow>
              </div>
              {updateStatus && (
                <div className={`s-status ${updateStatus.error ? 'err' : ''}`}>{updateStatus.text}</div>
              )}
            </div>
          </>
        )}
      </div>
    </section>
  )
}
