// A talk in one file: this page is the presenter's, and it opens the audience's window from what it carries.
import { mountConsole } from './console.js';
import { createState, forServer } from './state.js';
import { readSlides } from './slideview.js';

const data = JSON.parse(document.getElementById('show-data').textContent), key = 'cicero-talk:' + data.talk.deck_id + ':' + data.talk.content_version;
const bytes = text => Uint8Array.fromBase64 ? Uint8Array.fromBase64(text) : Uint8Array.from(atob(text), c => c.charCodeAt(0));
// Pictures and videos travel once; every window makes its own address for them, so closing one never blanks another.
const assets = window.ciceroAssets = new Map();
document.querySelectorAll('script[data-asset-id]').forEach(el => { assets.set(el.dataset.assetId, new Blob([bytes(el.textContent.trim())], { type: el.dataset.mime })); el.remove(); });
for (const [id, file] of Object.entries(data.files || {})) assets.set(id, new URL(file, location.href).href);
const urls = new Map([...assets].map(([id, value]) => [id, typeof value === 'string' ? value : URL.createObjectURL(value)]));
const still = data.still.replace(/data-asset="([^"]+)"/g, (_, id) => `src="${urls.get(id) || ''}"`).replace(/data-poster="([^"]+)"/g, (_, id) => `poster="${urls.get(id) || ''}"`);

const state = createState(data.state);
try {                                             // the page was reloaded in the middle of the talk: go on from there
  const saved = JSON.parse(sessionStorage.getItem(key) || 'null');
  if (saved && Date.now() - saved.at < 4 * 3600e3) {
    const at = state.slides.findIndex(s => s.id === saved.slide_id), now = performance.now() / 1000;
    if (at >= 0) Object.assign(state, { slide_index: at, fragment_index: saved.fragment_index, elapsed: saved.elapsed_seconds + (saved.running ? (Date.now() - saved.at) / 1000 : 0), since: now, mark: now, running: saved.running,
      blackout: saved.blackout, route: saved.route, short: saved.short, dwell: saved.slide_seconds, target_seconds: saved.target_seconds, ink: saved.ink });
  }
} catch { /* a private window keeps nothing */ }

const show = mountConsole(document.getElementById('show'), {
  lang: data.talk.language, title: data.talk.title, talk: data.talk, state, source: readSlides(still),
  stage: {
    monitor: () => { const frame = document.createElement('iframe'); frame.allow = 'fullscreen; autoplay'; frame.srcdoc = data.stage; frame.style.setProperty('--ratio', data.ratio); return frame; },
    open: features => { const win = window.open('', '', features); if (win) { win.document.write(data.stage); win.document.close(); } return win; },
  },
});
setInterval(() => { try { sessionStorage.setItem(key, JSON.stringify({ ...forServer(show.state, performance.now() / 1000), at: Date.now() })); } catch { /* full or forbidden */ } }, 1000);
document.title = data.talk.title;
