// The presenter's page: the slide on screen, what comes next, the notes in large letters and the time against the plan.
// It leads the talk. The server is told about everything and may speak too (a phone, an agent), but if it stops
// answering nothing changes here. Without a server at all it is the presenter's page of a package.
import { h, icon, ICONS, clock } from './dom.js';
import { reduce, fromServer, forServer, forecast, ahead, slideOf, elapsedOf, fitLeft } from './state.js';
import { readKey } from './keys.js';
import { SlideView } from './slideview.js';
import { texts } from './texts.js';

const COLORS = ['#e5484d', '#2f7fd6', '#111111', '#ffd84d'];
const seconds = () => performance.now() / 1000;
const remember = (key, value) => { try { if (value === undefined) return localStorage.getItem('cicero-show:' + key); localStorage.setItem('cicero-show:' + key, value); } catch { /* a page without storage */ } return null; };

export function mountConsole(root, options) {
  const { lang, title, talk, source, server = null, stage, rehearse = null, leave } = options;
  const t = texts(lang), me = Math.random().toString(36).slice(2, 10);
  const plan = Object.fromEntries(talk.slides.map(s => [s.id, s.seconds])), info = new Map(talk.slides.map(s => [s.id, s]));
  let state = options.state, online = Boolean(server), changed = false, gone = false, panel = null, tool = null, color = COLORS[0], digits = '', video = null, serverVersion = 0;
  let pending = 0, queue = Promise.resolve(), stopEvents = null, retry = null, recording = null, talkBox = '';
  const stages = new Map(), timers = [], disposers = [];
  const number = id => info.get(id)?.position ?? state.slides.findIndex(s => s.id === id) + 1;

  // ---------------------------------------------------------------- windows
  const post = (win, message) => { try { win.postMessage({ show: 1, ...message }, '*'); } catch { stages.delete(win); } };
  const everyone = (message, except) => { for (const win of stages.keys()) if (win !== except) post(win, message); };
  const audience = () => [...stages.entries()].filter(([, s]) => s.role === 'audience' && seconds() - s.seen < 4).map(([win]) => win);
  const stateMessage = () => ({ type: 'state', state, sound: !audience().length });
  const broadcast = () => everyone(stateMessage());
  function onMessage(event) {
    const message = event.data;
    if (!message?.show || (event.origin !== location.origin && event.origin !== 'null')) return;
    const known = stages.get(event.source);
    if (message.type === 'hello') {
      stages.set(event.source, { role: message.role, seen: seconds() });
      if (!known) { post(event.source, { type: 'tool', tool: message.role === 'monitor' ? tool : null, pen: { color } }); drawBar(); broadcast(); } else post(event.source, stateMessage());
      return;
    }
    if (!known) return;
    known.seen = seconds();
    if (message.type === 'command') { if (message.command.media) media(message.command, event.source); else act(message.command); }
    else if (['pointer', 'zoom', 'ink-live', 'scene-live'].includes(message.type)) { everyone(message, event.source); if (message.type === 'pointer') farPointer(message); }
    else if (message.type === 'media') { video = { ...message, at: seconds() }; drawVideo(); }
    else if (message.type === 'key') obey(message.read);
    else if (message.type === 'ui') obey({ ui: message.ui });
    else if (message.type === 'bye') { stages.delete(event.source); drawBar(); broadcast(); }
  }
  let farAt = 0;
  function farPointer({ x, y }) { if (server && online && (x == null || seconds() - farAt > 0.08)) { farAt = seconds(); server.point({ x, y, from: me }); } }

  // ---------------------------------------------------------------- commands
  function act(command, { silent = false } = {}) {
    const before = state;
    state = reduce(state, command, seconds());
    if (state === before) return;
    broadcast(); draw();
    if (command.action === 'resume') recording?.resume(); else if (command.action === 'pause') recording?.pause();
    if (!server || !online || silent) return;
    pending += 1;
    queue = queue.then(() => server.command(command)).then(answer => { pending -= 1; if (!pending) take(answer); }, error => {
      pending -= 1;
      if (error.status === 409) { changed = true; cut(); } else if (!error.status || error.status >= 500 || error.status === 400) cut(); else if (!pending) void server.state().then(take, cut);
    });
  }
  function take(answer) {
    if (!answer || pending || !online) return;
    if (answer.version < serverVersion && answer.session_id === state.session_id) return;
    serverVersion = answer.version;
    const other = answer.media_command;
    if (other && other.version !== state.media_command?.version && other.version > (sentMedia.version || 0)) {
      if (seconds() - sentMedia.at < 2 && sentMedia.action === other.action && sentMedia.index === other.media_index) sentMedia.version = other.version;
      else if (state.media_command || other.version === answer.version) everyone({ type: 'media-do', command: other });
    }
    const again = slideOf(state)?.id !== answer.slides[answer.slide_index].id;
    state = fromServer(answer, seconds(), state);
    broadcast(); draw(again);
  }
  let sentMedia = { at: -9, version: 0 };
  function media(command, from) {
    const plain = { action: command.media, media_index: command.media_index, ...(command.value == null ? {} : { value: command.value }) };
    everyone({ type: 'media-do', command: plain }, from);
    sentMedia = { ...sentMedia, at: seconds(), action: plain.action, index: plain.media_index };
    if (server && online) server.media(plain).catch(() => {});
  }
  // The server stopped answering: go on alone and hand everything back when it returns.
  function cut() {
    if (!server || gone) return;
    if (online) { online = false; stopEvents?.(); stopEvents = null; drawNotice(); }
    clearTimeout(retry);
    if (!changed) retry = setTimeout(async () => {
      try { const answer = await server.adopt(forServer(state, seconds())); back(answer); toast(t('restored')); } catch (error) { if (error.status === 409) changed = true; cut(); drawNotice(); }
    }, 2000);
  }
  function back(answer) {
    online = true; changed = false; pending = 0; queue = Promise.resolve(); serverVersion = 0;
    if (answer.session_id !== state.session_id) state = { ...state, session_id: answer.session_id };
    listen(); take(answer); drawNotice();
  }
  function listen() {
    stopEvents?.();
    stopEvents = server.events(message => {
      if (message.type === 'state') take(message.state);
      else if (message.type === 'pointer' && message.from !== me) everyone({ type: 'pointer', x: message.x, y: message.y });
      else if (message.type === 'replaced') { if (!gone) options.replaced?.(); }
      else if (message.type === 'phone') { phone = { ...phone, seen: message.connected }; drawPhone(); drawBar(); }
    }, () => cut());
  }
  async function update() {
    try { gone = true; await server.adopt(forServer(state, seconds())).catch(() => {}); await server.restart(); options.reload(); } catch (error) { gone = false; toast(error.message); }
  }

  // ---------------------------------------------------------------- page
  const press = (key, name, run, extra = {}) => h('button', { type: 'button', class: 'h-btn h-btn-0 show-i', title: name, 'aria-label': name, onclick: run, ...extra }, icon(ICONS[key]));
  const word = (key, name, run, extra = {}) => h('button', { type: 'button', class: 'h-btn h-btn-0', onclick: run, ...extra }, icon(ICONS[key]), h('span', { text: name }));
  const openButton = word('screen', t('audience_open'), () => void openAudience(), { class: 'h-btn' });
  const phoneButton = server?.phone && word('phone', t('phone'), () => toggle('phone'), { 'aria-expanded': 'false' });
  const gridButton = word('grid', t('grid'), () => toggle('grid')), shortButton = word('short', t('short'), () => toggle('short')), askButton = word('ask', t('questions'), () => toggle('questions'), { hidden: !talk.questions?.length });
  const notice = h('div', { class: 'h-aviso show-notice', role: 'status', hidden: true });
  const bar = h('header', { class: 'h-barra h-arriba show-bar-top' }, leave ? press('back', t('back'), () => leave()) : null, h('b', { class: 'show-title', text: title, 'data-look': 'content' }),
    openButton, phoneButton, h('span', { class: 'show-gap' }), gridButton, shortButton, askButton, press('keys', t('keys'), () => toggle('keys')));

  const spentText = h('b', { class: 'show-big', 'data-look': 'content' }), targetInput = h('input', { class: 'h-campo show-target', type: 'number', min: '0.5', max: '240', step: '0.5', 'aria-label': t('minutes'), onchange: event => { const v = Number(event.target.value); if (v >= 0.5 && v <= 240) act({ action: 'target', target_seconds: Math.round(v * 60) }); event.target.blur(); } });
  const slideText = h('b', { class: 'show-big', 'data-look': 'content' }), slidePlan = h('span'), endText = h('span', { class: 'show-end' }), leftText = h('b', { class: 'show-big', 'data-look': 'content' });
  const goButton = h('button', { type: 'button', class: 'h-btn h-btn-1 show-go', onclick: () => run() }), meter = h('span', { class: 'show-meter', hidden: true, title: t('rehearse_mic') }, h('i'));
  const resetButton = press('reset', t('reset'), () => act({ action: 'reset' }));
  const doneButton = rehearse && h('button', { type: 'button', class: 'h-btn', hidden: true, onclick: () => void finish() }, h('span', { text: t('rehearse_stop') }));
  const saveButton = server?.saveTimes && !rehearse && h('button', { type: 'button', class: 'h-btn h-btn-0', hidden: true, onclick: () => server.saveTimes().then(() => toast(t('saved_times')), e => toast(e.message)) }, h('span', { text: t('save_times') }));
  const time = h('section', { class: 'show-time', 'aria-label': t('minutes') }, goButton, doneButton, meter, h('div', { class: 'show-pair' }, spentText, h('label', {}, t('of'), targetInput, t('minutes'))), resetButton, saveButton,
    h('div', { class: 'show-pair' }, slideText, slidePlan), h('span', { class: 'show-gap' }), endText, h('div', { class: 'show-pair show-left' }, h('span', { text: t('remaining') }), leftText));
  const ruler = h('div', { class: 'show-ruler', role: 'group', 'aria-label': t('grid') }), dues = h('i', { class: 'show-due' });

  const frame = stage.monitor(); frame.classList.add('show-frame'); frame.title = title;
  const tools = Object.fromEntries(['laser', 'pen', 'marker', 'zoom'].map(name => [name, press(name, t(name), () => pick(name), { 'aria-pressed': 'false' })]));
  const colorButtons = COLORS.map((value, i) => h('button', { type: 'button', class: 'show-color', style: { background: value }, 'data-look': 'data', title: t('color', { n: i + 1 }), 'aria-label': t('color', { n: i + 1 }), 'aria-pressed': 'false', onclick: () => { color = value; if (tool !== 'marker') pick('pen', true); else sendTool(); } }));
  const blackButton = press('black', t('black'), () => act({ action: 'blackout', blackout: !state.blackout }), { 'aria-pressed': 'false' });
  const videoBar = h('div', { class: 'show-video', hidden: true });
  const toolbar = h('div', { class: 'show-tools', role: 'toolbar' }, press('prev', t('previous'), () => act({ action: 'previous' })), press('next', t('next'), () => act({ action: 'next' })), h('i', { class: 'show-sep' }), ...Object.values(tools), h('span', { class: 'show-colors' }, ...colorButtons),
    press('undo', t('undo'), () => act({ action: 'ink_undo' })), press('wipe', t('wipe'), () => act({ action: 'ink_clear' })), h('i', { class: 'show-sep' }), blackButton, press('full', t('k_full'), () => full()));
  const nextView = new SlideView(source), nextName = h('span', { class: 'h-crece' }), nextBox = h('section', { class: 'show-next' }, h('div', { class: 'show-cap' }, h('b', { text: t('next') }), nextName), nextView.el);
  const here = h('div', { class: 'show-cap' }), left = h('div', { class: 'show-left-col' }, here, h('div', { class: 'show-now' }, frame), toolbar, videoBar, nextBox);
  let size = Math.min(56, Math.max(16, Number(remember('notes')) || 27));
  const notes = h('div', { class: 'show-notes', tabindex: '0', 'data-look': 'content', 'aria-label': t('notes') });
  const right = h('div', { class: 'show-right-col' }, h('div', { class: 'show-cap' }, h('b', { text: t('notes') }), h('span', { class: 'show-gap' }), h('button', { type: 'button', class: 'h-btn h-btn-0 h-btn-s', title: t('smaller'), 'aria-label': t('smaller'), onclick: () => scale(-2), text: 'A−' }), h('button', { type: 'button', class: 'h-btn h-btn-0 h-btn-s', title: t('bigger'), 'aria-label': t('bigger'), onclick: () => scale(2), text: 'A+' })), notes);
  const layer = h('div', { class: 'show-layer' }), jump = h('div', { class: 'show-jump h-suelto', hidden: true, role: 'status' }), toastBox = h('div', { class: 'h-toast h-suelto show-toast', role: 'status', hidden: true });
  const page = h('div', { class: 'show h', 'data-hoard-app': 'cicero', lang }, bar, notice, time, ruler, h('main', { class: 'show-body', id: 'main' }, left, right), layer, jump, toastBox);
  root.replaceChildren(page);

  let toastTimer = null;
  function toast(text) { toastBox.textContent = text; toastBox.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => { toastBox.hidden = true; }, 4000); }
  function scale(by) { size = Math.min(56, Math.max(16, size + by)); remember('notes', String(size)); notes.style.fontSize = size + 'px'; }
  const flag = (el, on) => el.setAttribute('aria-pressed', String(Boolean(on)));

  function sendTool() { for (const [win, s] of stages) if (s.role === 'monitor') post(win, { type: 'tool', tool, pen: { color } }); for (const [name, el] of Object.entries(tools)) flag(el, name === tool); colorButtons.forEach((el, i) => flag(el, (tool === 'pen' || tool === 'marker') && COLORS[i] === color)); }
  function pick(name, stay = false) { tool = tool === name && !stay ? null : name; if (name === 'marker' && color === '#111111') color = '#ffd84d'; if (tool !== 'laser') everyone({ type: 'pointer', x: null, y: null }); sendTool(); }
  function full() { frame.focus(); if (document.fullscreenElement) void document.exitFullscreen(); else frame.requestFullscreen?.().catch(() => {}); }

  // ---------------------------------------------------------------- the screens of this computer
  async function openAudience(chosen) {
    const open = audience()[0];
    if (open && !chosen) { try { open.focus(); } catch { /* closed meanwhile */ } return; }
    let where = chosen || null;
    if (!where && 'getScreenDetails' in window && window.screen.isExtended) {
      try {
        const details = await window.getScreenDetails(), others = details.screens.filter(s => s !== details.currentScreen), last = remember('screen');
        if (others.length > 1 && !others.some(s => s.label === last)) { screens = others; toggle('screens', true); return; }
        where = others.find(s => s.label === last) || others[0] || null;
      } catch { /* not allowed: an ordinary window, to be moved by hand */ }
    }
    const win = stage.open(where ? `popup,left=${where.availLeft},top=${where.availTop},width=${where.availWidth},height=${where.availHeight},fullscreen` : 'popup,width=1280,height=720');
    if (!win) toast(t('popup'));
  }
  let screens = [];

  // ---------------------------------------------------------------- what is on
  function drawBar() {
    const on = audience().length > 0;
    openButton.querySelector('span').textContent = t(on ? 'audience_on' : 'audience_open');
    openButton.classList.toggle('h-btn-0', on);
    shortButton.setAttribute('aria-pressed', String(state.route === 'short'));
    if (phoneButton) phoneButton.querySelector('span').textContent = phone?.seen ? t('phone_on') : t('phone');
  }
  function drawNotice() {
    if (changed) notice.replaceChildren(h('span', { class: 'h-crece', text: t('changed') }), h('button', { type: 'button', class: 'h-btn h-btn-s', onclick: () => void update(), text: t('update') }));
    else if (server && !online) notice.replaceChildren(h('span', { class: 'h-crece', text: t('offline') }));
    notice.hidden = !changed && (online || !server);
  }
  function drawVideo() {
    const list = slideOf(state).media || [];
    videoBar.hidden = !list.length;
    if (!list.length) return;
    const now = video && seconds() - video.at < 3 && audience().length ? video : null, playing = now ? !now.paused : false;
    const at = now ? now.time : 0, from = now?.start || 0, to = now?.end || now?.duration || 0;
    if (!videoBar.childElementCount || videoBar.dataset.of !== slideOf(state).id) {
      videoBar.dataset.of = slideOf(state).id;
      videoBar.replaceChildren(h('button', { type: 'button', class: 'h-btn h-btn-s', onclick: () => media({ media: videoBar.dataset.playing === '1' ? 'pause' : 'play', media_index: Number(videoBar.dataset.index) || 0 }) }), h('span', { class: 'h-crece' }), h('span', { class: 'h-num' }));
    }
    videoBar.dataset.playing = playing ? '1' : '0'; videoBar.dataset.index = now?.index ?? 0;
    const [button, name, clockText] = videoBar.children;
    button.textContent = t(playing ? 'video_pause' : 'video_play'); name.textContent = list[now?.index ?? 0]?.caption || t('video');
    clockText.textContent = to ? `${clock(at - from)} / ${clock(to - from)}` : '';
  }
  function drawRuler() {
    const now = state.slide_index, kept = new Set(state.short), short = state.route === 'short';
    if (ruler.childElementCount !== state.slides.length + 1) ruler.replaceChildren(...state.slides.map((s, i) => h('button', { type: 'button', title: `${number(s.id)}. ${s.title}`, 'aria-label': `${number(s.id)}. ${s.title}`, onclick: () => act({ action: 'goto', slide_index: i }) }, h('i'))), dues);
    state.slides.forEach((s, i) => {
      const el = ruler.children[i], support = i >= state.main_slide_count, out = short && !support && i !== now && !kept.has(s.id);
      el.style.flexGrow = support ? 0 : out ? 0 : Math.max(6, plan[s.id] || 0);
      el.dataset.kind = support ? 'support' : out ? 'out' : '';
      el.setAttribute('aria-current', String(i === now)); el.classList.toggle('done', i < now);
    });
  }
  let drawn = '';
  function draw(force = false) {
    const slide = slideOf(state), mine = info.get(slide.id) || {}, next = ahead(state);
    const key = [slide.id, state.route, state.short.join()].join('|');
    if (force || key !== drawn) {
      drawn = key;
      const at = state.short.indexOf(slide.id), before = at > 0 ? state.slides.findIndex(s => s.id === state.short[at - 1]) : -1;
      const out = state.route === 'short' && at > 0 ? state.slides.slice(before + 1, state.slide_index).map(s => number(s.id)) : [];
      const link = talk.links?.[slide.id];
      notes.replaceChildren(...(out.length ? [h('p', { class: 'show-skip' }, t(out.length > 1 ? 'skipped' : 'skipped_one', { list: listed(out) }), link ? h('span', { text: ' ' + link }) : null)] : []),
        ...(mine.notes || '').split(/\n{1,}/).filter(p => p.trim()).map(p => h('p', { text: p })), ...((mine.notes || '').trim() ? [] : [h('p', { class: 'show-none', text: t('no_notes') })]));
      // what the next slide starts with, to tie one thing to the other
      const to = ahead({ ...state, fragment_index: slide.steps - 1 }), then = to && state.slides[to.index], start = then && /^[\s\S]{0,220}?[.!?…](?=\s|$)/.exec((info.get(then.id)?.notes || '').trim());
      if (then) notes.append(h('div', { class: 'show-after' }, h('b', { text: `${number(then.id)}. ${then.title}` }), start ? start[0] : null));
      notes.scrollTop = 0; notes.style.fontSize = size + 'px';
      here.replaceChildren(h('b', { text: `${number(slide.id)}. ${slide.title}`, 'data-look': 'content' }), h('span', { class: 'show-gap' }), h('span', { class: 'show-step' }));
      drawRuler();
    }
    here.lastChild.textContent = slide.steps ? t('next_step', { n: state.fragment_index + 1, total: slide.steps }) : '';
    if (next) { nextView.el.hidden = false; nextView.show(state.slides[next.index].id, next.step); nextName.textContent = next.index === state.slide_index ? t('next_step', { n: next.step + 1, total: slide.steps }) : `${number(state.slides[next.index].id)}. ${state.slides[next.index].title}`; }
    else { nextView.el.hidden = true; nextName.textContent = t('last'); }
    ruler.childNodes.forEach((el, i) => { if (el !== dues) { el.setAttribute('aria-current', String(i === state.slide_index)); el.classList.toggle('done', i < state.slide_index); } });
    flag(blackButton, state.blackout); page.classList.toggle('is-black', state.blackout);
    if (document.activeElement !== targetInput) targetInput.value = String(Math.round(state.target_seconds / 6) / 10);
    goButton.replaceChildren(icon(ICONS[state.running ? 'pause' : 'play']), h('span', { text: state.running ? t('pause') : elapsedOf(state, seconds()) > 0.5 ? t('resume') : t(rehearse ? 'rehearse_start' : 'start') }));
    goButton.classList.toggle('h-btn-1', !state.running);
    drawBar(); drawVideo(); tick();
    if (panel === 'grid') markGrid();
  }
  const listed = items => new Intl.ListFormat(lang, { type: 'conjunction' }).format(items.map(String));
  function tick() {
    const now = seconds(), f = forecast(state, plan, now), began = f.elapsed > 0.5;
    spentText.textContent = clock(f.elapsed); slideText.textContent = clock(f.spent); leftText.textContent = clock(f.remaining);
    slidePlan.textContent = `${t('of')} ${clock(f.planned)}`;
    slideText.classList.toggle('late', f.planned > 0 && f.spent > f.planned * 1.15 + 3); leftText.classList.toggle('late', f.remaining < 0);
    const margin = Math.round(f.margin);
    endText.textContent = !began ? `${t('ends')} ${clock(f.end)}` : Math.abs(margin) < 10 ? t('exact') : `${t('ends')} ${clock(f.end)}, ${t(margin > 0 ? 'spare' : 'over')} ${clock(Math.abs(margin))}`;
    endText.classList.toggle('late', margin < -10);
    if (saveButton) saveButton.hidden = f.elapsed < 5 || state.running;
    if (doneButton) doneButton.hidden = !began;
    resetButton.disabled = !began;
    const el = ruler.children[state.slide_index];
    if (el && el !== dues) el.firstChild.style.width = `${Math.min(100, 100 * f.spent / Math.max(1, f.planned))}%`;
    ruler.querySelectorAll('.done>i').forEach(i => { i.style.width = '100%'; }); ruler.querySelectorAll('button:not(.done):not([aria-current=true])>i').forEach(i => { i.style.width = '0'; });
    // where the plan says one should be by now
    let left = f.elapsed; const kept = new Set(state.short);
    for (let i = 0; i < state.main_slide_count; i += 1) {
      const id = state.slides[i].id; if (state.route === 'short' && !kept.has(id) && i !== state.slide_index) continue;
      const cost = plan[id] || 1; if (left <= cost || i === state.main_slide_count - 1) { const b = ruler.children[i]; dues.style.left = `${b.offsetLeft + b.offsetWidth * Math.min(1, left / cost)}px`; break; }
      left -= cost;
    }
    dues.hidden = !began;
  }

  // ---------------------------------------------------------------- layers
  function toggle(name, keep = false) {
    const next = panel === name && !keep ? null : name; panel = next;
    for (const [button, key] of [[gridButton, 'grid'], [shortButton, 'short'], [askButton, 'questions'], [phoneButton, 'phone']]) button?.setAttribute('aria-expanded', String(next === key));
    layer.replaceChildren(); layer.dataset.open = next || '';
    if (!next) { page.focus?.(); return; }
    const body = { grid: drawGrid, short: drawShort, questions: drawQuestions, phone: drawPhone, keys: drawKeys, screens: drawScreens }[next];
    body();
    (layer.querySelector('input') || layer.querySelector('.h-fila,button'))?.focus();
  }
  const box = (name, wide, ...children) => layer.replaceChildren(h('div', { class: 'h-velo', onclick: () => toggle(panel) }), h('section', { class: `show-panel h-suelto${wide ? ' wide' : ''}`, role: 'dialog', 'aria-label': name }, h('div', { class: 'h-panel-cab' }, h('span', { class: 'h-crece', text: name }), press('close', t('dismiss'), () => toggle(panel))), ...children));

  let cells = null;
  function drawGrid() {
    const input = h('input', { class: 'h-campo', type: 'search', placeholder: t('jump_placeholder'), 'aria-label': t('jump_placeholder') });
    const list = h('div', { class: 'show-grid' }), none = h('div', { class: 'h-vacio', hidden: true });
    cells = state.slides.map((s, i) => {
      const view = new SlideView(source).show(s.id);
      const cell = h('button', { type: 'button', class: 'show-cell', onclick: () => { act({ action: 'goto', slide_index: i }); toggle('grid'); } }, view.el, h('span', {}, h('b', { text: String(number(s.id)) }), h('span', { class: 'h-crece', text: s.title }), i >= state.main_slide_count ? h('small', { text: t('support') }) : null));
      cell.hay = `${s.title} ${info.get(s.id)?.text || ''} ${info.get(s.id)?.notes || ''}`.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase(); cell.at = i; return cell;
    });
    list.append(...cells);
    const filter = () => {
      const q = input.value.trim().normalize('NFD').replace(/\p{M}/gu, '').toLowerCase(), n = /^\d+$/.test(q) ? Number(q) : 0;
      let first = null;
      cells.forEach(cell => { const ok = n ? number(state.slides[cell.at].id) === n : q.split(/\s+/).every(w => cell.hay.includes(w)); cell.hidden = !ok; if (ok) first ||= cell; });
      none.hidden = Boolean(first); none.textContent = first ? '' : t('jump_none', { q: input.value.trim() });
      return first;
    };
    input.addEventListener('input', filter);
    input.addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); if (input.value.trim()) filter()?.click(); } });
    box(t('grid'), true, h('div', { class: 'h-herr' }, input), h('div', { class: 'h-rueda' }, list, none));
    markGrid();
    list.addEventListener('keydown', event => {
      const cols = getComputedStyle(list).gridTemplateColumns.split(' ').length, by = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols, ArrowUp: -cols }[event.key];
      if (!by) return;
      event.preventDefault(); event.stopPropagation();
      const seen = cells.filter(c => !c.hidden), at = seen.indexOf(document.activeElement); seen[Math.min(seen.length - 1, Math.max(0, at + by))]?.focus();
    });
  }
  function markGrid() { const kept = new Set(state.short); cells?.forEach(cell => { cell.setAttribute('aria-current', String(cell.at === state.slide_index)); cell.classList.toggle('out', state.route === 'short' && cell.at < state.main_slide_count && !kept.has(state.slides[cell.at].id)); }); }

  function drawShort() {
    const now = seconds(), f = forecast(state, plan, now), room = Math.max(0, Math.round(f.remaining - Math.max(0, f.planned - f.spent)));
    const ready = (talk.short || []).filter(id => state.slides.findIndex(s => s.id === id) > state.slide_index), cost = ids => ids.reduce((n, id) => n + (plan[id] || 0), 0);
    const fits = fitLeft(state, plan, talk.order || state.slides.map(s => s.id), room, { held: talk.held, dropped: talk.dropped });
    const all = state.slides.slice(state.slide_index + 1, state.main_slide_count).map(s => s.id), count = n => n === 1 ? t('slides_one') : t('slides_n', { n });
    const choose = (route, slides) => { act({ action: 'route', route, ...(slides ? { slides: [...state.slides.slice(0, state.slide_index + 1).map(s => s.id).filter(id => state.short.includes(id) || id === slideOf(state).id), ...slides] } : {}) }); toggle('short'); };
    const same = (a, b) => a.length === b.length && a.every((id, i) => id === b[i]);
    const following = state.route === 'short' ? state.short.filter(id => all.includes(id)) : all;
    const row = (name, ids, run) => h('button', { type: 'button', class: 'h-fila', 'aria-pressed': String(same(following, ids)), onclick: run }, h('span', { class: 'h-crece', text: name }), h('span', { class: 'show-nums', text: ids.map(number).join('  ') }), h('small', { text: count(ids.length) }), h('b', { class: `h-num${cost(ids) > room + 5 ? ' late' : ''}`, text: clock(cost(ids)) }));
    box(t('short'), false, h('p', { class: 'show-line', text: t('short_left', { time: clock(room) }) }), h('div', { class: 'show-rows' }, row(t('route_full'), all, () => choose('full')), ready.length ? row(t('route_ready'), ready, () => choose('short', ready)) : null, fits.slides.length && !same(fits.slides, all) && !same(fits.slides, ready) ? row(t('route_fits'), fits.slides, () => choose('short', fits.slides)) : null),
      !fits.slides.length && all.length ? h('div', { class: 'show-line' }, t('short_none'), ' ', h('button', { type: 'button', class: 'h-btn h-btn-s', onclick: () => { act({ action: 'goto', slide_index: state.main_slide_count - 1 }); toggle('short'); }, text: t('to_end') })) : null);
  }

  let origin = null;
  function drawQuestions() {
    const input = h('input', { class: 'h-campo', type: 'search', placeholder: t('question_filter'), 'aria-label': t('question_filter') }), list = h('div', { class: 'show-asks' });
    const items = talk.questions || [];
    const fill = () => {
      const words = input.value.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().split(/\s+/).filter(Boolean);
      list.replaceChildren(...items.filter(q => { const hay = `${q.question} ${q.answer}`.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase(); return words.every(w => hay.includes(w)); }).map(q => h('details', {}, h('summary', { text: q.question }), h('p', { class: 'show-answer', 'data-look': 'content', text: q.answer || t('no_answer') }),
        q.source ? h('p', { class: 'show-src' }, h('b', { text: q.source.title }), q.source.quote ? h('q', { text: q.source.quote }) : null) : null,
        q.slide_id && info.has(q.slide_id) ? h('button', { type: 'button', class: 'h-btn h-btn-s', onclick: () => { origin = slideOf(state).id; act({ action: 'branch', slide_id: q.slide_id }); toggle('questions'); }, text: t('see_slide', { n: number(q.slide_id) }) }) : null)));
    };
    input.addEventListener('input', fill); fill();
    box(t('questions'), false, items.length ? h('div', { class: 'h-herr' }, input) : null, state.stack.length ? h('div', { class: 'show-line' }, h('button', { type: 'button', class: 'h-btn h-btn-s', onclick: () => { act({ action: 'return' }); toggle('questions'); }, text: t('see_back', { n: number(state.slides[state.stack.at(-1)[0]].id) }) })) : null,
      items.length ? h('div', { class: 'h-rueda' }, list) : h('div', { class: 'h-vacio' }, h('b', { text: t('question_none') })));
  }

  let phone = null;
  function drawPhone() {
    if (panel !== 'phone') return;
    if (!phone) { box(t('phone'), false, h('p', { class: 'show-line h-carga', text: t('phone_wait') })); server.phone.open().then(answer => { phone = answer; drawPhone(); drawBar(); }, error => { phone = { error: error.message }; drawPhone(); }); return; }
    if (phone.error) { box(t('phone'), false, h('p', { class: 'show-line', text: t('phone_fail', { error: phone.error }) })); phone = null; return; }
    const pick = phone.addresses.length > 1 ? h('select', { class: 'h-sel', 'aria-label': t('phone_other'), onchange: event => server.phone.open(event.target.value).then(answer => { phone = answer; drawPhone(); }) }, ...phone.addresses.map(a => h('option', { value: a, selected: a === phone.address, text: a }))) : null;
    const code = h('div', { class: 'show-qr', 'data-look': 'content' }); code.innerHTML = phone.qr;
    box(t('phone'), false, h('div', { class: 'show-phone' }, code, h('div', {}, h('p', { class: 'show-url', 'data-look': 'content', text: phone.url }), h('p', { text: phone.seen ? t('phone_on') : t('phone_wait') }), phone.seen ? null : h('p', { class: 'show-soft', text: `${t('phone_same')} ${t('phone_block')}` }), pick,
      h('button', { type: 'button', class: 'h-btn h-btn-s', onclick: () => server.phone.close().then(() => { phone = null; toggle('phone'); drawBar(); }), text: t('phone_off') }))));
  }
  function drawScreens() { box(t('audience_open'), false, h('div', { class: 'show-rows' }, ...screens.map((s, i) => h('button', { type: 'button', class: 'h-fila', onclick: () => { remember('screen', s.label); toggle('screens'); void openAudience(s); } }, h('span', { class: 'h-crece', text: s.label || String(i + 2) }), h('small', { text: `${s.width} × ${s.height}` }))))); }
  function drawKeys() {
    const rows = [['→', 'k_next'], ['←', 'k_prev'], ['B', 'k_black'], ['G', 'k_grid'], [t('k_digits'), 'k_number'], ['L', 'k_laser'], ['D', 'k_pen'], ['M', 'k_marker'], ['Z', 'k_zoom'], ['U', 'k_undo'], ['E', 'k_wipe'], ['S', 'k_short'], ...(talk.questions?.length ? [['Q', 'k_questions']] : []), ['F', 'k_full'], ['+ −', 'k_size']];
    box(t('keys'), false, h('dl', { class: 'show-keys' }, ...rows.flatMap(([key, name]) => [h('dt', {}, h('kbd', { class: 'h-tecl', text: key })), h('dd', { text: t(name) })])));
  }

  // ---------------------------------------------------------------- hands
  function typed(digit) {
    digits = (digits + digit).slice(-2); jump.hidden = false; jump.textContent = t('jump_to', { n: digits });
    clearTimeout(typed.timer); typed.timer = setTimeout(() => { digits = ''; jump.hidden = true; }, 3000);
  }
  function landed() {
    const at = state.slides.findIndex(s => number(s.id) === Number(digits)); digits = ''; jump.hidden = true;
    if (at >= 0) act({ action: 'goto', slide_index: at });
  }
  function obey(read) {
    if (read.digit) { typed(read.digit); return; }
    if (digits && read.command?.action === 'next') { landed(); return; }
    if (read.end) { act({ action: 'goto', slide_index: state.main_slide_count - 1 }); return; }
    if (read.command) { act(read.command); return; }
    if (read.tool) { pick(read.tool); return; }
    switch (read.ui) {
      case 'questions': if (talk.questions?.length) toggle(read.ui); break;
      case 'grid': case 'short': case 'keys': toggle(read.ui); break;
      case 'fullscreen': full(); break;
      case 'bigger': scale(2); break;
      case 'smaller': scale(-2); break;
      case 'escape': if (panel) toggle(panel); else if (digits) { digits = ''; jump.hidden = true; } else if (tool) pick(tool); break;
      default:
    }
  }
  function onKey(event) {
    if (event.key === 'Escape' && panel) { event.preventDefault(); toggle(panel); return; }
    if (panel && /^(Arrow|Enter| |Home|End|Page)/.test(event.key) && layer.contains(event.target)) return;
    if (event.key === 'Enter' && digits) { event.preventDefault(); landed(); return; }
    const read = readKey(event);
    if (read) { event.preventDefault(); obey(read); }
  }
  // A button pressed with the mouse gives the keyboard back: the next space bar turns the slide, it does not press it again.
  const release = event => { if (event.detail > 0 && !layer.contains(event.target)) document.activeElement?.blur?.(); };
  async function run() {
    if (state.running) { act({ action: 'pause' }); return; }
    if (rehearse && !recording) {
      goButton.disabled = true;
      try { recording = await rehearse.start(); meter.hidden = !recording.live; if (!recording.live) toast(t('rehearse_no_mic')); } finally { goButton.disabled = false; }
      if (elapsedOf(state, seconds()) > 0) act({ action: 'reset' });
    }
    act({ action: 'resume' }); recording?.began?.(elapsedOf(state, seconds()));
  }
  async function finish() {
    if (state.running) act({ action: 'pause' });
    page.classList.add('is-saving'); toast(t('rehearse_save'));
    try { await queue; await rehearse.finish(recording, { marks: state.marks, state: forServer(state, seconds()) }); } catch (error) { page.classList.remove('is-saving'); toast(error.message); }
  }

  addEventListener('message', onMessage); document.addEventListener('keydown', onKey); page.addEventListener('click', release);
  disposers.push(() => removeEventListener('message', onMessage), () => document.removeEventListener('keydown', onKey));
  let silence = 0;
  timers.push(setInterval(() => {
    tick(); drawVideo();
    if (recording?.live) { const level = recording.level(); meter.firstChild.style.width = `${Math.min(100, level * 260)}%`; silence = level < 0.004 && state.running ? silence + 0.25 : 0; if (silence === 8) toast(t('rehearse_silent')); }
  }, 250), setInterval(() => { const before = audience().length; for (const [win, s] of stages) if (seconds() - s.seen > 5) stages.delete(win); if (audience().length !== before) { drawBar(); broadcast(); } }, 1500));
  if (server) { listen(); if (server.phone) server.phone.now().then(answer => { if (answer?.url) { phone = answer; drawBar(); } }, () => {}); }
  sendTool(); draw(true); drawNotice();
  if (options.open) toggle(options.open);

  return { get state() { return state; }, act, dispose() { gone = true; stopEvents?.(); clearTimeout(retry); timers.forEach(clearInterval); disposers.forEach(fn => fn()); recording?.cancel?.(); root.replaceChildren(); } };
}
