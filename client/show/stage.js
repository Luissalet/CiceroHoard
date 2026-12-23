// What runs in every window that shows the slides: the audience's screen and the small one on the presenter's page.
// It draws the state it is given. It takes it from the page that opened it; opened on its own, from the server.
import { mediaPlayer } from './media.js';
import { readKey } from './keys.js';

/* global deck */
const config = JSON.parse(document.getElementById('show-config').textContent);
const framed = window.parent !== window;
const monitor = config.monitor || framed;
const boss = framed ? window.parent : window.opener;
const es = document.documentElement.lang === 'es';
const say = (spanish, english) => es ? spanish : english;

// In a package the pictures and videos live in the page that opened this window; each window gives them its own address.
try {
  const shelf = boss?.ciceroAssets, address = id => { const value = shelf.get(id); return typeof value === 'string' ? value : value ? URL.createObjectURL(value) : ''; };
  if (shelf) {
    document.querySelectorAll('[data-poster]').forEach(el => { el.poster = address(el.dataset.poster); });
    document.querySelectorAll('[data-asset]').forEach(el => { el.src = address(el.dataset.asset); });
  }
} catch { /* another origin: a served page, which has its own addresses */ }

const style = document.createElement('style');
style.textContent = `
.show-ink{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:60;overflow:visible}
.show-ink path{fill:none;stroke-linecap:round;stroke-linejoin:round}
.show-ink .marker{mix-blend-mode:multiply;opacity:.55}
.show-glass{position:fixed;inset:0;z-index:90;display:none;touch-action:none}
.show-glass[data-tool]{display:block;cursor:crosshair}.show-glass[data-tool=laser]{cursor:none}.show-glass[data-tool=zoom]{cursor:zoom-in}
.show-laser{position:fixed;left:0;top:0;width:18px;height:18px;margin:-9px 0 0 -9px;border-radius:50%;background:#ff3b30;border:2px solid #fff;z-index:95;pointer-events:none;opacity:0;transition:opacity .15s}
.show-laser.on{opacity:1}
.show-bar{position:fixed;left:0;right:0;bottom:0;z-index:111;display:none;align-items:center;justify-content:center;gap:14px;padding:10px 16px;background:#241d1c;color:#ece3e1;border-top:1px solid #423736;font:600 14px/21px 'Source Sans 3','Segoe UI',system-ui,sans-serif}
.show-bar button{height:30px;padding:0 12px;border:0;border-radius:7px;background:#d98f86;color:#1a1414;font:inherit;cursor:pointer}
.show-idle,.show-idle *{cursor:none!important}
.reveal .slides>section.show-ending{visibility:hidden}
.reveal{transition:transform .2s cubic-bezier(.2,.8,.2,1)}
@media(prefers-reduced-motion:reduce){.reveal,.show-laser{transition:none}}`;
document.head.append(style);
document.querySelectorAll('.elapsed,.hud').forEach(el => el.remove());

const bar = document.createElement('div'); bar.className = 'show-bar'; bar.setAttribute('role', 'alert');
const barText = document.createElement('span'), barButton = document.createElement('button'); barButton.type = 'button';
bar.append(barText, barButton);
const glass = document.createElement('div'); glass.className = 'show-glass';
const laser = document.createElement('div'); laser.className = 'show-laser';
document.body.append(glass, laser, bar);
let barAction = null;
function showBar(text, button, action) { barText.textContent = text; barButton.textContent = button || ''; barButton.hidden = !button; barAction = action; bar.style.display = 'flex'; }
function hideBar(kind) { if (!kind || bar.dataset.kind === kind) bar.style.display = 'none'; }
barButton.addEventListener('click', event => { event.stopPropagation(); barAction?.(); });

let state = null, linked = false, lastWord = 0, tool = null, pen = { color: '#e5484d', width: 0.004 }, sound = !monitor, zoom = null;
const section = () => deck.getCurrentSlide();
const sectionOf = id => document.getElementById('s-' + id);
const tell = message => { try { boss?.postMessage({ show: 1, ...message }, '*'); } catch { /* the page that opened this one is gone */ } };

// ---------------------------------------------------------------- media
const mediaOf = el => Array.from(el?.querySelectorAll('.slide-media') || []);
const player = mediaPlayer({
  isCurrent: media => section()?.contains(media),
  refuse: needsClick => { if (monitor) return; bar.dataset.kind = 'media'; showBar(needsClick ? say('El navegador pide un clic para reproducir.', 'The browser needs a click to play this.')
    : say('No se ha podido reproducir.', 'It could not be played.'), say('Reproducir', 'Play'), () => player.retry()); },
  clear: () => hideBar('media'),
});
const quiet = new WeakMap();                      // media this page is moving itself: its events are not the person's
const hush = media => quiet.set(media, performance.now() + 500);
const hushed = media => performance.now() < (quiet.get(media) || 0);
function doMedia(command) {
  const media = mediaOf(section())[command.media_index ?? 0];
  if (!media) return;
  hush(media);
  if (command.action === 'play') player.play(media);
  else if (command.action === 'pause') { media.pause(); player.forget(); }
  else if (command.action === 'seek') media.currentTime = command.value;
  else if (command.action === 'volume') { if (sound) media.volume = command.value; }
  else if (command.action === 'mute') { if (sound) media.muted = Boolean(command.value); }
}
function setSound(on) {
  sound = on;
  if (monitor) mediaOf(document).forEach(media => { media.muted = !on; if (on) media.volume = Number(media.dataset.volume) || 1; });
}
mediaOf(document).forEach(media => {
  const send = (action, value) => { if (!hushed(media) && state && section()?.contains(media)) command({ media: action, media_index: mediaOf(section()).indexOf(media), value }); };
  media.addEventListener('play', () => { player.started(media); send('play'); });
  media.addEventListener('pause', () => { if (!media.ended) send('pause'); });
  media.addEventListener('seeked', () => send('seek', media.currentTime));
});
if (monitor) setSound(false);
setInterval(() => {                               // the presenter sees how far the video on the big screen is
  if (!linked || monitor) return;
  const media = mediaOf(section()).find(m => !m.paused) || mediaOf(section())[0];
  if (media) tell({ type: 'media', index: mediaOf(section()).indexOf(media), paused: media.paused, time: media.currentTime, duration: Number.isFinite(media.duration) ? media.duration : 0, start: Number(media.dataset.start) || 0, end: Number(media.dataset.end) || 0 });
}, 500);

// ---------------------------------------------------------------- marks, pointer, zoom
const SVG = 'http://www.w3.org/2000/svg';
function strokePath(points, height) {
  const at = i => [points[i] * 1000, points[i + 1] * height];
  if (points.length < 4) { const [x, y] = at(0); return `M${x} ${y}l.01 0`; }
  let [x, y] = at(0), path = `M${x.toFixed(1)} ${y.toFixed(1)}`;
  for (let i = 2; i < points.length - 2; i += 2) {
    [x, y] = at(i); const [nx, ny] = at(i + 2);
    path += `Q${x.toFixed(1)} ${y.toFixed(1)} ${((x + nx) / 2).toFixed(1)} ${((y + ny) / 2).toFixed(1)}`;
  }
  [x, y] = at(points.length - 2);
  return path + `L${x.toFixed(1)} ${y.toFixed(1)}`;
}
function drawInk(el, strokes, live) {
  if (!el) return;
  let svg = el.querySelector(':scope > .show-ink');
  if (!strokes?.length && !live) { svg?.remove(); return; }
  const height = 1000 * (el.offsetHeight || 720) / (el.offsetWidth || 1280);
  if (!svg) { svg = document.createElementNS(SVG, 'svg'); svg.setAttribute('class', 'show-ink'); el.append(svg); }
  svg.setAttribute('viewBox', `0 0 1000 ${height}`);
  const all = [...(strokes || []).filter(s => s.id !== live?.id), ...(live ? [live] : [])];
  while (svg.children.length > all.length) svg.lastChild.remove();
  all.forEach((stroke, i) => {
    let path = svg.children[i];
    if (!path) { path = document.createElementNS(SVG, 'path'); svg.append(path); }
    if (path.dataset.key === stroke.id + ':' + stroke.points.length) return;
    path.dataset.key = stroke.id + ':' + stroke.points.length;
    path.setAttribute('d', strokePath(stroke.points, height)); path.setAttribute('stroke', stroke.color); path.setAttribute('stroke-width', stroke.width * 1000);
    path.setAttribute('class', stroke.marker ? 'marker' : '');
  });
}
let drawing = null, laserTimer = null;
function showLaser(x, y) {
  clearTimeout(laserTimer);
  if (x == null) { laser.classList.remove('on'); return; }
  const r = section().getBoundingClientRect();
  laser.style.transform = `translate(${r.left + x * r.width}px,${r.top + y * r.height}px)`;
  laser.classList.add('on');
  laserTimer = setTimeout(() => laser.classList.remove('on'), 4000);
}
function showZoom(to) {
  const el = document.querySelector('.reveal');
  zoom = to?.s > 1 ? to : null;
  if (!zoom) { el.style.transform = ''; return; }
  const was = el.style.transform; el.style.transform = 'none';
  const r = section().getBoundingClientRect(); el.style.transform = was; void el.offsetWidth;
  el.style.transformOrigin = '0 0';
  const x = r.left + zoom.x * r.width, y = r.top + zoom.y * r.height, clamp = (v, size) => Math.min(0, Math.max(size - size * zoom.s, v));
  el.style.transform = `translate(${clamp(innerWidth / 2 - x * zoom.s, innerWidth)}px,${clamp(innerHeight / 2 - y * zoom.s, innerHeight)}px) scale(${zoom.s})`;
}
const spot = event => { const r = section().getBoundingClientRect(); return { x: (event.clientX - r.left) / r.width, y: (event.clientY - r.top) / r.height }; };
const inside = p => p.x >= -0.05 && p.x <= 1.05 && p.y >= -0.05 && p.y <= 1.05;
const pass = message => { if (linked) tell(message); else if (config.base && message.type === 'pointer') post('/pointer', { x: message.x, y: message.y }); };
let lastPass = 0;
glass.addEventListener('pointerdown', event => {
  const p = spot(event);
  if (tool === 'zoom') { const to = zoom ? { s: 1 } : { ...p, s: 2.2 }; showZoom(to); pass({ type: 'zoom', ...to }); return; }
  if (tool !== 'pen' && tool !== 'marker' || !inside(p)) return;
  glass.setPointerCapture(event.pointerId);
  const wide = tool === 'marker';
  drawing = { id: Math.random().toString(36).slice(2, 12), points: [p.x, p.y], color: pen.color, width: wide ? 0.022 : pen.width, marker: wide };
  drawInk(section(), state?.ink[state.slides[state.slide_index].id], drawing);
});
glass.addEventListener('pointermove', event => {
  const p = spot(event);
  if (tool === 'laser') {
    if (!inside(p)) return;
    showLaser(p.x, p.y);
    if (performance.now() - lastPass > 14) { lastPass = performance.now(); pass({ type: 'pointer', ...p }); }
  } else if (drawing) {
    for (const e of event.getCoalescedEvents?.() || [event]) {
      const q = spot(e), n = drawing.points.length;
      if (n < 2390 && Math.hypot(q.x - drawing.points[n - 2], q.y - drawing.points[n - 1]) > 0.0015) drawing.points.push(Math.min(1.1, Math.max(-0.1, +q.x.toFixed(4))), Math.min(1.1, Math.max(-0.1, +q.y.toFixed(4))));
    }
    drawInk(section(), state?.ink[state.slides[state.slide_index].id], drawing);
    if (performance.now() - lastPass > 30) { lastPass = performance.now(); pass({ type: 'ink-live', stroke: { ...drawing, points: drawing.points.slice() } }); }
  }
});
const finish = () => { if (!drawing) return; const stroke = drawing; drawing = null; command({ action: 'ink', stroke, slide_id: state.slides[state.slide_index].id }); };
glass.addEventListener('pointerup', finish); glass.addEventListener('pointercancel', finish);
glass.addEventListener('pointerleave', () => { if (tool === 'laser') { showLaser(null); pass({ type: 'pointer', x: null, y: null }); } });
function setTool(next, options) {
  tool = next || null; if (options) pen = { ...pen, ...options };
  if (tool) glass.dataset.tool = tool; else delete glass.dataset.tool;
  if (tool !== 'laser') showLaser(null);
}

// ---------------------------------------------------------------- a 3D figure turned by hand
let lastScene = 0;
document.addEventListener('scene-camera', event => {
  if (!state || !section()?.contains(event.target)) return;
  const index = Array.from(section().querySelectorAll('.scene3d')).indexOf(event.target);
  const camera = { index, position: event.detail.position, target: event.detail.target };
  if (event.detail.final) command({ action: 'scene', slide_id: state.slides[state.slide_index].id, camera });
  else if (performance.now() - lastScene > 40) { lastScene = performance.now(); pass({ type: 'scene-live', slide_id: state.slides[state.slide_index].id, camera }); }
});
function turnScene(slideId, camera) {
  const el = sectionOf(slideId)?.querySelectorAll('.scene3d')[camera?.index ?? 0];
  if (!el) return;
  el.sceneCamera = camera; el.dispatchEvent(new CustomEvent('scene-set', { detail: camera }));
}

// ---------------------------------------------------------------- state
let turned = '';
function apply(next) {
  const before = state, moved = !before || before.slide_index !== next.slide_index || before.fragment_index !== next.fragment_index;
  state = next;
  document.body.classList.toggle('blackout', next.blackout);
  if (before && before.slide_index !== next.slide_index) { player.forget(); showZoom(null); drawing = null; }
  const at = deck.getIndices();
  if (moved || at.h !== next.slide_index || (at.f ?? -1) !== next.fragment_index) deck.slide(next.slide_index, 0, next.fragment_index);
  for (const slide of next.slides) if (next.ink[slide.id] !== before?.ink[slide.id]) drawInk(sectionOf(slide.id), next.ink[slide.id]);
  const key = JSON.stringify(next.scene);
  if (key !== turned) { turned = key; for (const [id, camera] of Object.entries(next.scene)) turnScene(id, camera); }
  if (next.running) hideBar('full');
  document.querySelectorAll('.b[data-role=footer]').forEach(el => { el.style.visibility = next.route === 'short' ? 'hidden' : ''; });
}
let base = null, polling = null, mediaVersion = 0;
const post = (path, body) => fetch(config.base + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(async r => {
  const data = await r.json(); if (!r.ok) throw Object.assign(new Error(data.error || 'Presentation unavailable'), { status: r.status }); return data; });
function command(what) {
  if (linked) { tell({ type: 'command', command: what }); return Promise.resolve(); }
  if (!config.base) return Promise.resolve();
  const call = what.media ? post('/media', { action: what.media, media_index: what.media_index, ...(what.value == null ? {} : { value: what.value }) }) : post('/control', what);
  return call.then(fromServer).catch(error => { if (error.status !== 409) { bar.dataset.kind = 'error'; showBar(error.message); } throw error; });
}
window.showCommand = what => command(what);
function fromServer(next) {
  hideBar('error');
  if (next.content_version !== config.content_version) { location.reload(); return; }
  apply(next);
  const media = next.media_command;
  if (media && media.version !== mediaVersion && next.slides[next.slide_index].id === media.slide_id) { mediaVersion = media.version; doMedia(media); }
}
async function poll() {
  try {
    const response = await fetch(config.base + '/state'), data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Presentation unavailable');
    fromServer(data);
  } catch (error) { bar.dataset.kind = 'error'; showBar(error.message); }
}
function alone() {                                // no presenter's page behind: follow the server
  if (base || !config.base) return;
  base = new EventSource(config.base + '/events');
  base.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.type === 'state') fromServer(message.state); else if (message.type === 'pointer') showLaser(message.x, message.y);
  };
  base.onerror = () => { if (!polling) polling = setInterval(poll, 1500); };
  base.onopen = () => { clearInterval(polling); polling = null; };
  void poll();
}
function follow() { base?.close(); base = null; clearInterval(polling); polling = null; }

addEventListener('message', event => {
  if (event.source !== boss || !event.data?.show) return;
  const message = event.data; lastWord = performance.now();
  if (!linked && message.type === 'state') { linked = true; follow(); }
  switch (message.type) {
    case 'state': if (message.sound !== undefined && monitor) setSound(message.sound); hideBar('error'); apply(message.state); break;
    case 'pointer': showLaser(message.x, message.y); break;
    case 'zoom': showZoom(message); break;
    case 'ink-live': if (state) drawInk(section(), state.ink[state.slides[state.slide_index].id], message.stroke); break;
    case 'scene-live': turnScene(message.slide_id, message.camera); break;
    case 'media-do': doMedia(message.command); break;
    case 'tool': setTool(message.tool, message.pen); break;
    case 'fullscreen': toggleFull(); break;
    case 'reload': location.reload(); break;
    default:
  }
});

function toggleFull() {
  if (document.fullscreenElement) return void document.exitFullscreen();
  document.documentElement.requestFullscreen({ navigationUI: 'hide' }).then(() => hideBar('full')).catch(() => {});
}
function offerFull() {
  if (monitor || document.fullscreenElement || matchMedia('(display-mode: fullscreen)').matches || innerHeight >= screen.height) return;
  bar.dataset.kind = 'full'; showBar(say('Lleva esta ventana a la pantalla del público.', 'Move this window to the audience’s screen.'), say('Pantalla completa', 'Full screen'), toggleFull);
}
document.addEventListener('fullscreenchange', () => { if (document.fullscreenElement) hideBar('full'); else if (!state?.running) offerFull(); });

// ---------------------------------------------------------------- hands
deck.configure({ keyboard: false, controls: !monitor && !boss, progress: false });
document.addEventListener('click', event => {
  if (!monitor && bar.style.display === 'flex' && bar.dataset.kind === 'full' && !event.target.closest('.show-bar')) toggleFull();
  const button = event.target.closest('.controls button');
  if (!button) return;
  event.preventDefault(); event.stopImmediatePropagation();
  command({ action: /left|up/.test(button.className) ? 'previous' : 'next' }).catch(() => {});
}, true);
document.addEventListener('keydown', event => {
  const read = readKey(event);
  if (!read) return;
  event.preventDefault();
  if (read.ui === 'fullscreen') { if (monitor && linked) tell({ type: 'ui', ui: 'fullscreen' }); else toggleFull(); return; }
  if (read.ui === 'escape') { if (document.fullscreenElement) document.exitFullscreen(); setTool(null); tell({ type: 'ui', ui: 'escape' }); return; }
  if (linked) { tell({ type: 'key', read }); return; }
  if (read.tool) { setTool(tool === read.tool ? null : read.tool); return; }
  if (read.end && state) command({ action: 'goto', slide_index: state.slides.length - 1 }).catch(() => {});
  if (read.command) command(read.command).catch(() => {});
});
let idle = null;
addEventListener('pointermove', () => { document.documentElement.classList.remove('show-idle'); clearTimeout(idle); idle = setTimeout(() => { if (!monitor && !tool) document.documentElement.classList.add('show-idle'); }, 2000); });
addEventListener('resize', () => { if (zoom) showZoom(zoom); });

function begin() {
  offerFull();
  if (!boss) { alone(); return; }
  const hello = () => tell({ type: 'hello', role: monitor ? 'monitor' : 'audience', session: config.base });
  hello(); setInterval(hello, 1000);
  setTimeout(() => { if (!linked) alone(); }, 1500);
  setInterval(() => { if (linked && performance.now() - lastWord > 6000 && config.base) { linked = false; alone(); } }, 1000);
  addEventListener('pagehide', () => tell({ type: 'bye', role: monitor ? 'monitor' : 'audience' }));
}
if (deck.isReady()) begin(); else deck.on('ready', begin);
