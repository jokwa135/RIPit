import { useMemo, useState } from 'react'
import { formatLabel, formatSize } from '../formats'

export default function HistoryView({
  history,
  onOpenFile,
  onRevealFolder,
  onRemoveItem,
  onClearAll,
}) {
  const [query, setQuery] = useState('')

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return history
      .map((entry, idx) => ({ entry, idx }))
      .filter(({ entry }) => !q || (entry.title || '').toLowerCase().includes(q))
  }, [history, query])

  return (
    <section className="view" aria-label="History">
      <header className="view-head">
        <h1>History</h1>
      </header>

      <div className="history-search">
        <input
          type="search"
          className="glass-input"
          placeholder="Search download titles…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button
          type="button"
          className="util-btn danger"
          data-tip="Removes history entries only. Downloaded files are kept."
          onClick={onClearAll}
        >
          Clear history
        </button>
      </div>

      <div className="scroll-list">
        {filtered.length === 0 ? (
          <div className="card empty-state">
            <strong>{query.trim() ? 'No matches' : 'No downloads yet'}</strong>
            <span>{query.trim() ? 'Try a different search term.' : 'Completed downloads appear here.'}</span>
          </div>
        ) : (
          filtered.map(({ entry, idx }) => {
            const metaParts = [
              entry.site,
              entry.format ? formatLabel(entry.format) : '',
              (entry.date || '').slice(0, 10),
              formatSize(entry.filesize),
            ].filter(Boolean)

            return (
              <div key={`${entry.url}-${entry.date}-${idx}`} className="card history-card">
                <div className="history-title">{entry.title || 'Untitled'}</div>
                <div className="history-sub">{metaParts.join(' · ')}</div>
                <div className="history-actions">
                  <button
                    type="button"
                    className="util-btn sm"
                    onClick={() => onOpenFile(entry.filepath)}
                  >
                    Open File
                  </button>
                  <button
                    type="button"
                    className="util-btn sm"
                    onClick={() => onRevealFolder(entry.filepath)}
                  >
                    Open Folder
                  </button>
                  <div className="spacer" />
                  <button
                    type="button"
                    className="util-btn sm"
                    onClick={() => onRemoveItem(idx)}
                  >
                    Remove record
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
