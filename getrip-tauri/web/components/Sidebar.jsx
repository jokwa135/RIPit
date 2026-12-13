import { useRef } from 'react'
import { Download, History, Settings, SunMoon, ArrowUpRight } from 'lucide-react'
import { LiquidIndicator } from '../Effects'
import iconUrl from '../assets/getrip-icon.png'

const NAV_ITEMS = [
  { id: 'downloads', label: 'Downloads', Icon: Download },
  { id: 'history', label: 'History', Icon: History },
  { id: 'settings', label: 'Settings', Icon: Settings },
]

export default function Sidebar({
  view,
  onNavigate,
  activeCount,
  onToggleTheme,
  onOpenGitHub,
  reducedMotion,
  navFill,
}) {
  const navRef = useRef(null)

  return (
    <aside className="sidebar" aria-label="Navigation">
      <div className="brand">
        <img src={iconUrl} alt="" />
        <span className="brand-name">GetRip</span>
      </div>

      <nav className="nav-stack liquid-wrap" ref={navRef}>
        <LiquidIndicator
          containerRef={navRef}
          activeSelector='[aria-current="page"]'
          activeKey={view}
          fillColor={navFill}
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
        <button type="button" className="side-util-btn" onClick={onToggleTheme}>
          <SunMoon size={15} strokeWidth={1.8} aria-hidden="true" />
          <span>Appearance</span>
        </button>
        <button type="button" className="side-util-btn" onClick={onOpenGitHub}>
          <span>GitHub</span>
          <ArrowUpRight size={14} strokeWidth={1.9} aria-hidden="true" />
        </button>
        <div className="credits">by J.S.</div>
      </div>
    </aside>
  )
}
