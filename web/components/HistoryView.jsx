import { useMemo, useState } from 'react'
import { RotateCcw, Share2 } from 'lucide-react'
import { formatLabel, formatSize } from '../formats'

export default function HistoryView({
  history,
  isleitReady,
  onOpenFile,
  onRevealFolder,
  onRedownload,
  onSendToIsleit,
  onRemoveItem,
  onClearAll,
}) {
  const [query, setQuery] = useState('')

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return history
      .map((entry, idx) => ({ entry, idx }))
      .filter(({ entry }) => {
        if (!q) return true
        return (
          (entry.title || '').toLowerCase().includes(q) ||
          (entry.site || '').toLowerCase().includes(q)
        )
      })
  }, [history, query])

  return (
    <section className="view" aria-label="History">
      <header className="view-head">
        <h1>History</h1>
        <button type="button" className="util-btn sm danger" onClick={onClearAll}>
          Clear All
        </button>
      </header>

      <div className="history-search">
        <input
          type="search"
          aria-label="Search history"
          className="glass-input"
          placeholder="Search…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </div>

      <div className="scroll-list">
        {filtered.length === 0 ? (
          <div className="empty-state">{query.trim() ? 'No matches' : 'No history'}</div>
        ) : (
          filtered.map(({ entry, idx }) => {
            const metaParts = [
              entry.site,
              entry.format ? formatLabel(entry.format) : '',
              (entry.date || '').slice(0, 10),
              formatSize(entry.filesize),
            ].filter(Boolean)

            return (
              <div key={`${entry.url}-${entry.date}-${idx}`} className="history-row">
                <div className="history-info">
                  <div className="history-title" title={entry.title || 'Untitled'}>
                    {entry.title || 'Untitled'}
                  </div>
                  <div className="history-sub">{metaParts.join(' · ')}</div>
                </div>
                <div className="history-actions">
                  <button
                    type="button"
                    className="util-btn sm"
                    onClick={() => onOpenFile(entry.filepath)}
                  >
                    Open
                  </button>
                  <button
                    type="button"
                    className="util-btn sm"
                    onClick={() => onRevealFolder(entry.filepath)}
                  >
                    Folder
                  </button>
                  {entry.url && (
                    <button
                      type="button"
                      className="util-btn sm"
                      onClick={() => onRedownload(entry)}
                    >
                      <RotateCcw size={12} aria-hidden="true" />
                      <span>Again</span>
                    </button>
                  )}
                  {isleitReady && entry.filepath && (
                    <button
                      type="button"
                      className="util-btn sm accent"
                      onClick={() => onSendToIsleit(entry.filepath)}
                    >
                      <Share2 size={12} aria-hidden="true" />
                      <span>Shelf</span>
                    </button>
                  )}
                  <button
                    type="button"
                    className="util-btn sm danger"
                    onClick={() => onRemoveItem(idx)}
                  >
                    Delete
                  </button>
                </div>
              </div>
            )
          })
        )}
      </div>
    </section>
  )
}
