// Overview-page hero: ShaderGradient background, React Three Fiber lattice, Liquid Glass panel and buttons.
// Runs inside the iframe that Streamlit's components.html creates; data arrives in window.HERO_DATA.
import React, { useEffect, useRef, useState } from 'react'
import { useThree } from '@react-three/fiber'
import { ShaderGradientCanvas, ShaderGradient } from '@shadergradient/react'
import html2canvas from 'html2canvas'
import { Lattice } from './Lattice.jsx'
import { Container, Button } from './vendor/liquid-glass/liquid-glass.js'

export function hasWebGL() {
  try {
    const c = document.createElement('canvas')
    return !!(c.getContext('webgl2') || c.getContext('webgl'))
  } catch (e) {
    return false
  }
}

// Navigate the Streamlit page that embeds this frame: click its own navigation link (or scroll to an anchor).
export function go(target) {
  try {
    const doc = window.parent.document
    if (target.startsWith('#')) {
      const el = doc.getElementById(target.slice(1))
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
      return
    }
    const link = [...doc.querySelectorAll('a[href]')].find(a => {
      const path = new URL(a.href, doc.baseURI).pathname.replace(/\/$/, '')
      return path.endsWith('/' + target)
    })
    if (link) { link.click(); return }
  } catch (e) { /* parent not reachable */ }
  window.open(target, '_blank', 'noopener')
}

function el(tag, cls, text) {
  const e = document.createElement(tag)
  if (cls) e.className = cls
  if (text) e.textContent = text
  return e
}

function panelContent(data) {
  const box = el('div', 'xfg-content')
  box.append(el('div', 'xfg-eyebrow', data.eyebrow), el('h1', 'xfg-title', data.title),
             el('p', 'xfg-lead', data.lead), el('div', 'xfg-meta', data.meta))
  return box
}

function makeAccessible(element, label, action) {
  element.setAttribute('role', 'button')
  element.setAttribute('tabindex', '0')
  element.setAttribute('aria-label', label)
  element.addEventListener('keydown', e => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); action() }
  })
}

// Re-take the page snapshot the glass refracts (after a resize moves things).
function refreshGlass() {
  html2canvas(document.body, {
    scale: 1, useCORS: true, allowTaint: true, backgroundColor: null,
    ignoreElements: n => n.classList.contains('glass-container') || n.classList.contains('glass-button') ||
                         n.classList.contains('glass-button-text'),
  }).then(snap => {
    Container.pageSnapshot = snap
    Container.instances.forEach(inst => {
      inst.updateSizeFromDOM()
      const r = inst.gl_refs
      if (r && r.gl && r.texture && !inst.isNestedGlass) {
        r.gl.bindTexture(r.gl.TEXTURE_2D, r.texture)
        r.gl.texImage2D(r.gl.TEXTURE_2D, 0, r.gl.RGBA, r.gl.RGBA, r.gl.UNSIGNED_BYTE, snap)
        r.gl.uniform2f(r.textureSizeLoc, snap.width, snap.height)
        if (inst.render) requestAnimationFrame(() => inst.render())
      }
    })
  }).catch(() => {})
}

// Rendered inside an R3F canvas: it only mounts once that canvas's WebGL renderer exists.
function Ready({ onReady }) {
  const gl = useThree(s => s.gl)
  useEffect(() => { if (gl) onReady() }, [gl])
  return null
}

function GlassColumn({ data, ready }) {
  const panelHost = useRef(null)
  const buttonHost = useRef(null)

  useEffect(() => {
    if (!ready) return
    // Liquid Glass snapshots the page with html2canvas, which takes a 2D context on any canvas that has no
    // context yet. So the glass is built only after both 3D canvases have their WebGL renderers and have
    // drawn a few frames (and the snapshot then contains the gradient).
    const timer = setTimeout(() => {
      const panel = new Container({ type: 'rounded', borderRadius: 30, tintOpacity: 0.18 })
      panel.element.classList.add('xfg-panel')
      panel.element.appendChild(panelContent(data))
      panelHost.current.appendChild(panel.element)
      panel.updateSizeFromDOM()

      const specs = [
        { ...data.primary, tint: 0.55, cls: 'xfg-btn-primary' },
        { ...data.secondary, tint: 0.12, cls: 'xfg-btn-secondary' },
      ]
      specs.forEach(s => {
        const action = () => go(s.target)
        const b = new Button({ text: s.label, size: 17, type: 'pill', tintOpacity: s.tint, onClick: action })
        b.element.classList.add(s.cls)
        makeAccessible(b.element, s.label, action)
        buttonHost.current.appendChild(b.element)
      })
    }, 400)

    let pending = null
    const onResize = () => { clearTimeout(pending); pending = setTimeout(refreshGlass, 350) }
    window.addEventListener('resize', onResize)
    return () => { clearTimeout(timer); clearTimeout(pending); window.removeEventListener('resize', onResize) }
  }, [ready])

  return (
    <div className="xfg-left">
      <div ref={panelHost} className="xfg-panel-host" />
      <div ref={buttonHost} className="xfg-actions" />
    </div>
  )
}

// No WebGL: the same content with plain CSS glass and buttons.
function FallbackColumn({ data }) {
  return (
    <div className="xfg-left">
      <div className="xfg-panel xfg-panel-css">
        <div className="xfg-content">
          <div className="xfg-eyebrow">{data.eyebrow}</div>
          <h1 className="xfg-title">{data.title}</h1>
          <p className="xfg-lead">{data.lead}</p>
          <div className="xfg-meta">{data.meta}</div>
        </div>
      </div>
      <div className="xfg-actions">
        {[data.primary, data.secondary].map((b, i) => (
          <button key={b.target} className={i ? 'xfg-css-btn ghost' : 'xfg-css-btn'} onClick={() => go(b.target)}>
            {b.label}
          </button>
        ))}
      </div>
    </div>
  )
}

export function Hero({ data }) {
  const [webgl] = useState(hasWebGL)
  const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const [gradientReady, setGradientReady] = useState(false)
  const [latticeReady, setLatticeReady] = useState(false)
  const ready = gradientReady && latticeReady
  // Safety net: if the 3D canvases are slow to report ready (or never do), show the CSS version meanwhile so the
  // headline and buttons are never missing; it is swapped for Liquid Glass as soon as both canvases are ready.
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    if (ready || !webgl) return
    const timer = setTimeout(() => setSlow(true), 2500)
    return () => clearTimeout(timer)
  }, [ready])
  const useFallback = !webgl || (slow && !ready)
  // On narrow screens the columns stack and need more height than Streamlit's fixed frame: grow the frame
  // (the iframe is same-origin) so nothing is cut off. Wide screens keep the height set in views/home.py.
  const rootRef = useRef(null)
  useEffect(() => {
    const frame = window.frameElement
    const root = rootRef.current
    if (!frame || !root || !window.ResizeObserver) return
    const narrow = window.matchMedia('(max-width: 760px)')
    // Streamlit also fixes the height of the element container around the iframe
    const box = frame.parentElement && frame.parentElement.getAttribute('data-testid') === 'stElementContainer'
      ? frame.parentElement : null
    const fit = () => {
      const h = narrow.matches ? Math.ceil(root.getBoundingClientRect().height) + 'px' : ''
      frame.style.height = h
      if (box) box.style.height = h
    }
    const ro = new ResizeObserver(fit)
    ro.observe(root)
    narrow.addEventListener('change', fit)
    fit()
    return () => { ro.disconnect(); narrow.removeEventListener('change', fit) }
  }, [])
  return (
    <div ref={rootRef} className={webgl ? 'xfg' : 'xfg xfg-fallback'}>
      <div className="xfg-bg">
        {webgl && (
          <ShaderGradientCanvas style={{ position: 'absolute', inset: 0 }} pixelDensity={1.2} fov={45}
                                lazyLoad={false} preserveDrawingBuffer={true}>
            <Ready onReady={() => setGradientReady(true)} />
            <ShaderGradient
              control="props" type="plane" animate="off"
              color1="#4F9277" color2="#F6F0E4" color3="#E4CBA2"
              uStrength={1.6} uDensity={1.0} uFrequency={3.2} uAmplitude={1}
              positionX={-1.2} positionY={0} positionZ={0} rotationX={0} rotationY={10} rotationZ={50}
              cAzimuthAngle={180} cPolarAngle={90} cDistance={3.6} cameraZoom={1}
              lightType="3d" brightness={1.25} grain="off" reflection={0.05}
            />
          </ShaderGradientCanvas>
        )}
      </div>
      <div className="xfg-grid">
        {useFallback ? <FallbackColumn data={data} /> : <GlassColumn data={data} ready={ready} />}
        <div className="xfg-lattice">
          {webgl && <Lattice spin={!reduceMotion} onReady={() => setLatticeReady(true)} />}
        </div>
      </div>
    </div>
  )
}
