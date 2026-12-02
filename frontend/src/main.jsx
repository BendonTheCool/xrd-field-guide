import React from 'react'
import { createRoot } from 'react-dom/client'
import { Hero } from './Hero.jsx'
import './vendor/liquid-glass/glass.css'
import './hero.css'

const data = window.HERO_DATA || {}

// Borrow the parent page's web fonts (Source Serif / Sans / Code, served by Streamlit) so the hero matches the site.
try {
  const rules = []
  for (const sheet of window.parent.document.styleSheets) {
    let list
    try { list = sheet.cssRules } catch (e) { continue }
    const base = sheet.href || window.parent.document.baseURI
    for (const r of list) {
      if (r.type !== CSSRule.FONT_FACE_RULE) continue
      // url(...) in a stylesheet is relative to that stylesheet: make it absolute for this frame
      rules.push(r.cssText.replace(/url\((["']?)([^"')]+)\1\)/g, (m, q, u) => `url("${new URL(u, base).href}")`))
    }
  }
  if (rules.length) {
    const s = document.createElement('style')
    s.textContent = rules.join('\n')
    document.head.appendChild(s)
  }
} catch (e) { /* fonts fall back to the stacks in hero.css */ }

createRoot(document.getElementById('root')).render(<Hero data={data} />)
