import { Star, Coffee } from 'lucide-react'
import iconUrl from '../assets/ripit-icon.png'

const REPO_URL = 'https://github.com/jokwa135/RIPit'
const COFFEE_URL = 'https://buymeacoffee.com/jokwa135'

export default function AboutView({ appVersion, onOpenUrl }) {
  return (
    <section className="view" aria-label="About">
      <header className="view-head">
        <h1>About</h1>
      </header>

      <div className="about-hero">
        <img src={iconUrl} alt="RIPit" className="about-icon" />
        <div>
          <h2 className="about-title">RIPit</h2>
          <div className="about-ver">v{appVersion}</div>
        </div>
      </div>

      <div className="about-rows">
        <div className="about-row">
          <span className="k">Version</span>
          <span className="v">v{appVersion}</span>
        </div>
        <div className="about-row">
          <span className="k">Author</span>
          <span className="v">jokwa135</span>
        </div>
        <div className="about-row">
          <span className="k">License</span>
          <span className="v">MIT</span>
        </div>
        <div className="about-row">
          <span className="k">Source</span>
          <button
            type="button"
            className="v-link"
            onClick={() => onOpenUrl(REPO_URL)}
          >
            github.com/jokwa135/RIPit
          </button>
        </div>
      </div>

      <div className="about-actions">
        <button
          type="button"
          className="about-pill"
          onClick={() => onOpenUrl(REPO_URL)}
        >
          <Star size={16} fill="#E05A5A" stroke="#E05A5A" aria-hidden="true" />
          <span>Star on GitHub</span>
        </button>
        <button
          type="button"
          className="about-pill"
          onClick={() => onOpenUrl(COFFEE_URL)}
        >
          <Coffee size={16} stroke="#F59E0B" strokeWidth={2} aria-hidden="true" />
          <span>Buy Me a Coffee</span>
        </button>
      </div>
    </section>
  )
}
