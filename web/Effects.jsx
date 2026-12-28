import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { BorderBeam } from 'libraries/border-beam'
import { MetalFx } from 'libraries/metal-fx'
import { ThinkingOrb } from 'libraries/thinking-orbs'
import { Liquid } from 'libraries/liquid-gooey'

export function MetalButton({ variant = 'silver', active = false, paused = false, className = '', children, ...props }) {
  const [hover, setHover] = useState(false)
  const [focus, setFocus] = useState(false)

  return (
    <button
      type="button"
      className={`metal-btn ${variant} ${className}`.trim()}
      {...props}
      onPointerEnter={() => setHover(true)}
      onPointerLeave={() => setHover(false)}
      onFocus={(e) => setFocus(e.target.matches(':focus-visible'))}
      onBlur={() => setFocus(false)}
    >
      {!props.hidden && (
        <MetalFx
          aria-hidden="true"
          className="fx metal-rim"
          theme="dark"
          preset={variant === 'chromatic' ? 'chromatic' : 'silver'}
          innerShadow
          normalizeHostStyles={false}
          ringCssPx={3}
          shaderScale={1.5}
          borderRadius={20}
          paused={paused || props.disabled || !(hover || focus || active)}
        >
          <span />
        </MetalFx>
      )}
      {children}
    </button>
  )
}

export function CardBeam({ kind = 'focus', active = true, paused = false, color }) {
  if (!active || paused) return null
  const isSend = kind === 'send'
  return (
    <div
      className={`fx ${isSend ? 'fx-send' : 'fx-focus'}`}
      aria-hidden="true"
      style={color ? { '--beam-color': color, '--shift': '0deg' } : { '--beam-color': 'var(--accent)', '--shift': '0deg' }}
    >
      <BorderBeam
        active
        theme="dark"
        size={isSend ? 'md' : 'pulse-inner'}
        colorVariant="forest"
        glowSize={1.3}
        borderRadius={14}
        duration={isSend ? 1.65 : 3.8}
        strength={isSend ? 0.95 : 0.55}
      />
    </div>
  )
}

export function OrbSpinner({ state = 'working', paused = false, color = '#E05A5A' }) {
  return (
    <ThinkingOrb
      aria-hidden="true"
      className="fx fx-wait"
      size={64}
      dots={1.35}
      dotSize={1.65}
      theme="dark"
      state={state}
      speed={1.05}
      color={color}
      paused={paused}
    />
  )
}

export function LiquidIndicator({
  containerRef,
  activeSelector,
  activeKey,
  fillColor,
  solid = false,
  pillRadius = 20,
  paused = false,
}) {
  const pillRef = useRef(null)

  const sync = useCallback(() => {
    const pill = pillRef.current
    if (!pill) return
    const container = containerRef?.current || pill.closest('.liquid-wrap')
    if (!container) return
    const target = container.querySelector(activeSelector)
    if (!target) {
      pill.style.opacity = '0'
      return
    }
    pill.style.opacity = '1'
    pill.style.width = `${target.offsetWidth}px`
    pill.style.height = `${target.offsetHeight}px`
    pill.style.transform = `translate(${target.offsetLeft}px, ${target.offsetTop}px)`
  }, [containerRef, activeSelector])

  useLayoutEffect(() => {
    sync()
    const raf = requestAnimationFrame(sync)
    const el = containerRef?.current || pillRef.current?.closest('.liquid-wrap')
    let ro
    if (el && typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver(sync)
      ro.observe(el)
    }
    return () => {
      cancelAnimationFrame(raf)
      ro?.disconnect()
    }
  }, [sync, containerRef, activeKey, paused])

  const resolvedFill = fillColor || (solid ? '#E05A5A' : '#262626')
  const indicator = (
    <span
      ref={pillRef}
      className={`liquid-pill ${solid ? 'solid' : ''}`}
      style={paused ? { background: resolvedFill, border: 0 } : undefined}
      aria-hidden="true"
    />
  )
  if (paused) return indicator
  return (
    <Liquid
      className="liquid-surface"
      aria-hidden="true"
      blur={5}
      contrast={18}
      fill={resolvedFill}
    >
      <Liquid.Item
        effect="move"
        radius={solid ? 8 : pillRadius}
        move={{ advanced: { stiffness: 330, damping: 24, stretch: 0.4, tail: 0.55 } }}
      >
        {indicator}
      </Liquid.Item>
    </Liquid>
  )
}
