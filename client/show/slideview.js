// A still picture of a slide, drawn from the same HTML as the real one. No frame per slide: forty of them would be slow.
export function readSlides(html) {
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const css = Array.from(doc.querySelectorAll('style')).map(el => el.textContent).join('\n');
  const slides = new Map();
  doc.querySelectorAll('section.slide').forEach(el => {
    el.querySelectorAll('.slide-media').forEach(media => { media.nextElementSibling?.classList.contains('media-poster') ? media.remove() : media.replaceWith(blank(media, '▶ ' + (media.getAttribute('aria-label') || ''))); });
    el.querySelectorAll('.scene3d').forEach(scene => { if (!scene.childElementCount) scene.append(caption(scene.getAttribute('aria-label') || '3D')); });
    el.querySelectorAll('[id]').forEach(node => { if (node !== el) node.dataset.was = node.id; });
    slides.set(el.id.slice(2), el);
  });
  const stage = doc.querySelector('.stage');
  const own = /width:\s*([\d.]+)px;height:\s*([\d.]+)px/.exec(stage?.getAttribute('style') || '');
  return { css, slides, width: own ? Number(own[1]) : 1280, height: own ? Number(own[2]) : 720 };
}
function caption(text) { const p = document.createElement('p'); p.textContent = text; p.style.cssText = 'position:absolute;inset:0;display:grid;place-items:center;font:24px sans-serif;color:#7d8791'; return p; }
function blank(media, text) { const box = document.createElement('div'); box.className = 'b'; box.style.cssText = media.style.cssText + ';background:#1c1f26;color:#c9ced8;display:grid;place-items:center;font:22px sans-serif'; box.textContent = text; return box; }

const EXTRA = `:host{display:block;position:relative;overflow:hidden;background:#000}
.fit{position:absolute;left:0;top:0;transform-origin:0 0}
.slide{width:auto!important;aspect-ratio:auto!important;margin:0!important;box-shadow:none!important;display:block!important;height:100%}
.stage{transform:none!important}.media-poster{display:block!important}
.fragment.gone{visibility:hidden!important}*{animation:none!important;transition:none!important}`;

export class SlideView {
  constructor(source) {
    this.source = source;
    this.el = document.createElement('div');
    this.el.className = 'show-slide'; this.el.style.aspectRatio = `${source.width}/${source.height}`;
    const root = this.el.attachShadow({ mode: 'open' });
    const style = document.createElement('style'); style.textContent = source.css + EXTRA;
    this.fit = document.createElement('div'); this.fit.className = 'fit'; this.fit.style.cssText = `width:${source.width}px;height:${source.height}px`;
    root.append(style, this.fit);
    this.watch = new ResizeObserver(() => { const w = this.el.clientWidth; if (w) this.fit.style.transform = `scale(${w / source.width})`; });
    this.watch.observe(this.el);
  }
  // step: how many click stages are on screen minus one (-1: none yet). Infinity shows them all.
  show(id, step = Infinity) {
    if (this.id !== id) { this.id = id; const slide = this.source.slides.get(id); this.fit.replaceChildren(...(slide ? [slide.cloneNode(true)] : [])); }
    this.fit.querySelectorAll('.fragment').forEach(el => el.classList.toggle('gone', Number(el.dataset.fragmentIndex) > step));
    return this;
  }
}
