// The phone in the hand: what to say, what comes next, how much time is left, and a finger on the slide that points.
import { h, icon, ICONS, clock } from './dom.js';
import { fromServer, forecast, ahead, slideOf } from './state.js';
import { readSlides, SlideView } from './slideview.js';
import { texts } from './texts.js';
import { call, listenTo } from './http.js';

const lang = document.documentElement.lang, t = texts(lang), root = document.getElementById('remote');
const seconds = () => performance.now() / 1000;
let state = null, talk = null, plan = {}, view = null, source = null, stop = null, warned = 0, size = 21;

const lost = h('div', { class: 'c-notice', hidden: true, role: 'alert', text: t('connection_lost') });
const name = h('b', { class: 'c-grow' }), left = h('b', { class: 'show-big' }), margin = h('span', { class: 'show-end' });
const picture = h('div', { class: 'rem-slide', 'aria-label': t('touch_point') }), notes = h('div', { class: 'show-notes rem-notes', 'data-look': 'content' }), coming = h('div', { class: 'rem-next' });
const act = (command, buzz = 12) => { navigator.vibrate?.(buzz); return call('POST', 'control', command).then(answer => take(answer), error => { lost.hidden = Boolean(error.status); if (error.status) toast(error.message); }); };
const button = (key, text, run, extra = {}) => h('button', { type: 'button', class: 'c-btn', 'aria-label': text, onclick: run, ...extra }, icon(ICONS[key], 18), extra.wide ? h('span', { text }) : null);
const black = button('black', t('black'), () => act({ action: 'blackout', blackout: !state.blackout })), go = button('play', t('start'), () => { act({ action: state.running ? 'pause' : 'resume' }); awake(); });
const short = button('short', t('short'), () => act({ action: 'route', route: state.route === 'short' ? 'full' : 'short' })), full = button('full', t('k_full'), () => { document.documentElement.requestFullscreen?.().catch(() => {}); awake(); });
const list = h('select', { class: 'c-select', 'aria-label': t('grid'), onchange: event => act({ action: 'goto', slide_index: Number(event.target.value) }) });
const toastBox = h('div', { class: 'c-toast c-float show-toast', role: 'status', hidden: true });
function toast(text) { toastBox.textContent = text; toastBox.hidden = false; clearTimeout(toast.timer); toast.timer = setTimeout(() => { toastBox.hidden = true; }, 3500); }
root.append(h('div', { class: 'rem', 'data-hoard-app': 'cicero' }, lost, h('header', { class: 'rem-top' }, go, h('div', { class: 'rem-time' }, left, margin), black, short, full), h('div', { class: 'rem-pick' }, list), h('div', { class: 'rem-cap' }, name), picture, notes, coming,
  h('footer', { class: 'rem-foot' }, button('prev', t('previous'), () => act({ action: 'previous' })), button('next', t('next'), () => act({ action: 'next' }, 25), { class: 'c-btn c-primary rem-go', wide: true })), toastBox));

function take(answer) {
  const again = !state || slideOf(state).id !== answer.slides[answer.slide_index].id || state.route !== answer.route;
  state = fromServer(answer, seconds(), state); lost.hidden = true; draw(again);
}
function draw(again) {
  const slide = slideOf(state), mine = talk.slides.find(s => s.id === slide.id) || {}, next = ahead(state);
  if (again) {
    list.replaceChildren(...state.slides.map((s, i) => h('option', { value: i, selected: i === state.slide_index, text: `${i + 1}. ${s.title}` })));
    notes.replaceChildren(...((mine.notes || '').trim() ? mine.notes.split(/\n+/).filter(Boolean).map(p => h('p', { text: p })) : [h('p', { class: 'show-none', text: t('no_notes') })])); notes.scrollTop = 0;
  }
  name.textContent = `${state.slide_index + 1}/${state.main_slide_count}`;
  view.show(slide.id, state.fragment_index);
  coming.textContent = !next ? t('last') : next.index === state.slide_index ? `${t('next')}: ${t('next_step', { n: next.step + 1, total: slide.steps }).toLowerCase()}` : `${t('next')}: ${next.index + 1}. ${state.slides[next.index].title}`;
  black.setAttribute('aria-pressed', String(state.blackout)); short.setAttribute('aria-pressed', String(state.route === 'short')); short.hidden = !state.short.length;
  go.replaceChildren(icon(ICONS[state.running ? 'pause' : 'play'], 18)); go.setAttribute('aria-label', t(state.running ? 'pause' : 'start'));
  picture.classList.toggle('is-black', state.blackout); tick();
}
function tick() {
  if (!state) return;
  const f = forecast(state, plan, seconds()), gap = Math.round(f.margin);
  left.textContent = clock(f.remaining); left.classList.toggle('late', f.remaining < 0);
  margin.textContent = f.elapsed < 1 ? '' : Math.abs(gap) < 10 ? t('exact') : `${t(gap > 0 ? 'spare' : 'over')} ${clock(Math.abs(gap))}`; margin.classList.toggle('late', gap < -10);
  for (const mark of [300, 60]) if (state.running && f.remaining <= mark && f.remaining > mark - 5 && warned !== mark) { warned = mark; navigator.vibrate?.([200, 100, 200]); }
}

// the finger is the pointer; a swipe anywhere else turns the slide
let last = 0;
const point = event => { const r = picture.getBoundingClientRect(), x = (event.clientX - r.left) / r.width, y = (event.clientY - r.top) / r.height; if (performance.now() - last > 45) { last = performance.now(); call('POST', 'pointer', { x: Math.min(1, Math.max(0, x)), y: Math.min(1, Math.max(0, y)) }).catch(() => {}); } };
picture.addEventListener('pointerdown', event => { picture.setPointerCapture(event.pointerId); last = 0; point(event); });
picture.addEventListener('pointermove', event => { if (picture.hasPointerCapture(event.pointerId)) point(event); });
for (const end of ['pointerup', 'pointercancel']) picture.addEventListener(end, () => setTimeout(() => call('POST', 'pointer', { x: null, y: null }).catch(() => {}), 120));
let from = null;
notes.addEventListener('touchstart', event => { from = event.touches.length === 1 ? { x: event.touches[0].clientX, y: event.touches[0].clientY } : null; }, { passive: true });
notes.addEventListener('touchend', event => { if (!from) return; const dx = event.changedTouches[0].clientX - from.x, dy = event.changedTouches[0].clientY - from.y; from = null; if (Math.abs(dx) > 60 && Math.abs(dx) > 2 * Math.abs(dy)) act({ action: dx < 0 ? 'next' : 'previous' }); }, { passive: true });
document.addEventListener('keydown', event => { if (/^(ArrowRight|PageDown| )$/.test(event.key)) act({ action: 'next' }); else if (/^(ArrowLeft|PageUp)$/.test(event.key)) act({ action: 'previous' }); });

// A page without HTTPS may not ask the phone to stay awake: a silent moving picture keeps it on instead.
let wake = null;
function awake() {
  if (wake) return;
  if (navigator.wakeLock) { const ask = () => navigator.wakeLock.request('screen').catch(() => {}); wake = ask(); document.addEventListener('visibilitychange', () => { if (!document.hidden) ask(); }); return; }
  const canvas = h('canvas', { width: 8, height: 8 }), pen = canvas.getContext('2d'), video = h('video', { muted: true, playsinline: true, loop: true, style: { position: 'fixed', width: '1px', height: '1px', opacity: '0.01', left: '0', bottom: '0' } });
  if (!canvas.captureStream) return;
  wake = setInterval(() => { pen.fillStyle = pen.fillStyle === '#000000' ? '#010101' : '#000000'; pen.fillRect(0, 0, 8, 8); }, 900);
  video.muted = true; video.srcObject = canvas.captureStream(2); document.body.append(video); video.play().catch(() => {});
}
addEventListener('pointerup', awake, { once: true });

async function begin() {
  try {
    const [data, html] = await Promise.all([call('GET', 'talk.json'), fetch('slides.html').then(r => r.text())]);
    talk = data; plan = Object.fromEntries(talk.slides.map(s => [s.id, s.seconds])); source = readSlides(html);
    if (!view) { view = new SlideView(source); picture.replaceChildren(view.el); } else { const fresh = new SlideView(source); picture.replaceChildren(fresh.el); view = fresh; }
    state = null; take(talk.state);
    stop?.(); stop = listenTo('events', message => { if (message.type === 'state') take(message.state); else if (message.type === 'replaced') begin(); }, () => { lost.hidden = false; setTimeout(begin, 1500); });
  } catch (error) { lost.hidden = false; lost.textContent = error.status ? error.message : t('connection_lost'); setTimeout(begin, 2000); }
}
notes.style.fontSize = size + 'px';
notes.addEventListener('dblclick', () => { size = size >= 30 ? 17 : size + 4; notes.style.fontSize = size + 'px'; });
setInterval(tick, 250);
void begin();
