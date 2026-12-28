import { useRef } from 'react'
import { Download, History, Settings, Info, Sun, Moon } from 'lucide-react'
import { LiquidIndicator } from '../Effects'
import iconUrl from '../assets/ripit-icon.png'

const NAV_ITEMS = [
  { id: 'downloads', label: 'Downloads', Icon: Download },
  { id: 'history', label: 'History', Icon: History },
  { id: 'settings', label: 'Settings', Icon: Settings },
  { id: 'about', label: 'About', Icon: Info },
]

export default function Sidebar({
  view,
  onNavigate,
  activeCount,
  isLight,
  onToggleTheme,
  reducedMotion,
  navFill,
}) {
  const navRef = useRef(null)

  return (
    <aside className="sidebar" aria-label="Primary">
      <div className="brand">
        <img src={iconUrl} alt="RIPit" />
        <span className="brand-name">RIPit</span>
      </div>

      <nav className="nav-stack liquid-wrap" ref={navRef} aria-label="Sections">
        <LiquidIndicator
          containerRef={navRef}
          activeSelector='[aria-current="page"]'
          activeKey={view}
          fillColor={navFill}
          pillRadius={20}
          paused={reducedMotion}
        />
        {NAV_ITEMS.map(({ id, label, Icon }) => {
          const current = view === id
          return (
            <button
              key={id}
              type="button"
              className="nav-btn"
              aria-current={current ? 'page' : undefined}
              onClick={() => onNavigate(id)}
            >
              <Icon size={16} strokeWidth={1.9} aria-hidden="true" />
              <span>{label}</span>
              {id === 'downloads' && activeCount > 0 && (
                <span className="nav-badge">{activeCount}</span>
              )}
            </button>
          )
        })}
      </nav>

      <div className="sidebar-spacer" />

      <div className="sidebar-footer">
        <button type="button" className="side-pill-btn" onClick={onToggleTheme}>
          {isLight ? (
            <Moon size={14} strokeWidth={1.9} aria-hidden="true" />
          ) : (
            <Sun size={14} strokeWidth={1.9} aria-hidden="true" />
          )}
          <span>{isLight ? 'Dark' : 'Light'}</span>
        </button>
      </div>
    </aside>
  )
}
