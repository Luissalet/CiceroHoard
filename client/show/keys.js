// The keys of a talk, the same on the presenter's page, on the audience's window and in a package.
// A clicker sends PageDown and PageUp, and most of them B or a full stop for the black screen.
const COMMANDS = { arrowright: 'next', arrowdown: 'next', pagedown: 'next', ' ': 'next', enter: 'next', n: 'next',
  arrowleft: 'previous', arrowup: 'previous', pageup: 'previous', backspace: 'previous', p: 'previous', b: 'blackout', '.': 'blackout' };
const UI = { g: 'grid', o: 'grid', s: 'short', q: 'questions', f: 'fullscreen', escape: 'escape', '+': 'bigger', '=': 'bigger', '-': 'smaller', '?': 'keys' };
const TOOLS = { l: 'laser', d: 'pen', m: 'marker', z: 'zoom' };

export function readKey(event) {
  if (event.altKey || event.ctrlKey || event.metaKey) return null;
  const target = event.target, tag = target?.tagName, key = event.key.toLowerCase();
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(tag || '') || target?.isContentEditable) return null;
  if (/^(BUTTON|A|SUMMARY)$/.test(tag || '') && (key === ' ' || key === 'enter')) return null;
  if (COMMANDS[key]) return { command: { action: COMMANDS[key] } };
  if (key === 'home') return { command: { action: 'goto', slide_index: 0 } };
  if (key === 'end') return { end: true };
  if (key === 'u') return { command: { action: 'ink_undo' } };
  if (key === 'e') return { command: { action: 'ink_clear' } };
  if (TOOLS[key]) return { tool: TOOLS[key] };
  if (UI[key]) return { ui: UI[key] };
  return /^\d$/.test(key) ? { digit: key } : null;
}
