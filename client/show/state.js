// What a command does to a live talk. The server applies the same rules (presentation.py `apply`); the presenter's page
// keeps applying them here when the server does not answer, and a package on a memory stick has nothing else.
// tests/fixtures/show_vectors.json holds both to the same answers.

export const MAX_STROKES = 400;

export function createState({ slides, target_seconds = 900, main_slide_count, short = [], route = 'full', ...rest }) {
  return { version: 1, slide_index: 0, fragment_index: -1, blackout: false, running: false, elapsed: 0, since: 0, dwell: {}, mark: 0,
    target_seconds, main_slide_count: main_slide_count || slides.length, slides, route, short, ink: {}, scene: {}, stack: [], media_command: null, marks: [], ...rest };
}

export const elapsedOf = (state, now) => state.elapsed + (state.running ? Math.max(0, now - state.since) : 0);
export const slideOf = state => state.slides[state.slide_index];

export function dwellOf(state, now) {
  const out = { ...state.dwell };
  if (state.running) { const id = slideOf(state).id; out[id] = (out[id] || 0) + Math.max(0, now - state.mark); }
  return out;
}

function shortStep(state, direction) {
  const kept = new Set(state.short);
  for (let at = state.slide_index + direction; at >= 0 && at < state.slides.length; at += direction) if (kept.has(state.slides[at].id)) return at;
  return null;
}

// Where `next` leads from here: the click after this one, for the presenter's preview.
export function ahead(state) {
  if (state.fragment_index < slideOf(state).steps - 1) return { index: state.slide_index, step: state.fragment_index + 1 };
  const index = state.route === 'short' ? shortStep(state, 1) : state.slide_index < state.slides.length - 1 ? state.slide_index + 1 : null;
  return index === null ? null : { index, step: -1 };
}

export function reduce(state, command, now) {
  const next = { ...state, version: state.version + 1, dwell: dwellOf(state, now), mark: now };
  const { slides } = state;
  let slide = state.slide_index, step = state.fragment_index;
  const here = command.slide_id || slides[slide].id;
  switch (command.action) {
    case 'next': { const to = ahead(state); if (to) { slide = to.index; step = to.step; } break; }
    case 'previous':
      if (step >= 0) step -= 1;
      else {
        const before = state.route === 'short' ? shortStep(state, -1) : slide > 0 ? slide - 1 : null;
        if (before !== null) { slide = before; step = slides[before].steps - 1; }
      }
      break;
    case 'goto': case 'sync': case 'branch': {
      const target = command.slide_id ? slides.findIndex(s => s.id === command.slide_id) : command.slide_index;
      if (target === undefined || target < 0 || target >= slides.length) return state;
      const to = command.fragment_index ?? -1;
      if (to >= slides[target].steps) return state;
      if (command.action === 'branch' && (target !== slide || to !== step)) next.stack = [...state.stack, [slide, step]];
      slide = target; step = to;
      break;
    }
    case 'return': if (!state.stack.length) return state; [slide, step] = state.stack.at(-1); next.stack = state.stack.slice(0, -1); break;
    case 'blackout': next.blackout = command.blackout ?? !state.blackout; break;
    case 'pause': case 'resume': case 'reset':
      next.elapsed = command.action === 'reset' ? 0 : elapsedOf(state, now);
      next.running = command.action === 'resume'; next.since = now;
      if (command.action === 'reset') { next.dwell = {}; next.marks = []; }
      break;
    case 'target': next.target_seconds = command.target_seconds; break;
    case 'main': next.main_slide_count = command.main_slide_count; break;
    case 'route': {
      if (command.route === 'short') {
        const chosen = new Set(command.slides || state.short), kept = slides.filter(s => chosen.has(s.id)).map(s => s.id);
        if (!kept.length) return state;
        next.short = kept;
      }
      next.route = command.route;
      break;
    }
    case 'ink': case 'ink_undo': case 'ink_clear': {
      let strokes = command.action === 'ink_clear' ? [] : state.ink[here] || [];
      if (command.action === 'ink') strokes = [...strokes.filter(s => s.id !== command.stroke.id), command.stroke].slice(-MAX_STROKES);
      if (command.action === 'ink_undo') strokes = strokes.slice(0, -1);
      next.ink = { ...state.ink }; delete next.ink[here];
      if (strokes.length) next.ink[here] = strokes;
      break;
    }
    case 'scene': next.scene = { ...state.scene, [here]: command.camera }; break;
    default: return state;
  }
  if (slide !== state.slide_index) next.media_command = null;
  next.slide_index = slide; next.fragment_index = step;
  if (next.running) {
    const last = next.marks.at(-1), id = slides[slide].id;
    if (!last || last.slide_id !== id || last.step !== step) next.marks = [...next.marks, { at: Math.round(elapsedOf(next, now) * 100) / 100, slide_id: id, step }].slice(-2000);
  }
  return next;
}

// The server's answer as a local state, with its clock anchored to this page's.
export function fromServer(answer, now, before) {
  return { ...before, ...answer, elapsed: answer.elapsed_seconds, since: now, mark: now, dwell: { ...answer.slide_seconds },
    stack: answer.stack || [], marks: before?.marks || [] };
}

// What the server needs to go on from where this page got to.
export const forServer = (state, now) => ({ slide_id: slideOf(state).id, fragment_index: state.fragment_index, elapsed_seconds: elapsedOf(state, now), running: state.running,
  blackout: state.blackout, route: state.route, short: state.short, slide_seconds: dwellOf(state, now), target_seconds: state.target_seconds, ink: state.ink });

// Where the talk is against the plan: seconds left to tell if everything takes what it should, and when it will end.
export function forecast(state, plan, now) {
  const ids = state.slides.map(s => s.id), main = new Set(ids.slice(0, state.main_slide_count)), kept = new Set(state.short);
  const elapsed = elapsedOf(state, now), here = slideOf(state).id, spent = dwellOf(state, now)[here] || 0;
  let left = 0;
  ids.forEach((id, i) => {
    if (i < state.slide_index || !main.has(id)) return;
    if (i === state.slide_index) left += Math.max(0, (plan[id] || 0) - spent);
    else if (state.route !== 'short' || kept.has(id)) left += plan[id] || 0;
  });
  const end = elapsed + left;
  return { elapsed, spent, planned: plan[here] || 0, left, end, margin: state.target_seconds - end, remaining: state.target_seconds - elapsed };
}

// The slides of the talk that fit in `seconds` after the one on screen, most needed first (short_version.py `fit`).
export function fitLeft(state, plan, order, seconds, { held = [], dropped = [] } = {}) {
  const after = new Set(state.slides.slice(state.slide_index + 1, state.main_slide_count).map(s => s.id));
  let left = seconds; const chosen = new Set();
  for (const id of order) {
    if (!after.has(id) || dropped.includes(id)) continue;
    const cost = plan[id] || 0;
    if (held.includes(id) || cost <= left) { chosen.add(id); left -= cost; }
  }
  const slides = state.slides.filter(s => chosen.has(s.id)).map(s => s.id);
  return { slides, takes: slides.reduce((n, id) => n + (plan[id] || 0), 0), full: [...after].reduce((n, id) => n + (plan[id] || 0), 0), skips: [...after].filter(id => !chosen.has(id)) };
}
