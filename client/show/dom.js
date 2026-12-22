// The few lines the presenter's page needs instead of a framework: it also runs from a single file on any computer.
export function h(tag, props = {}, ...children) {
  const el = tag === 'svg' || tag === 'path' ? document.createElementNS('http://www.w3.org/2000/svg', tag) : document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith('on')) el.addEventListener(key.slice(2).toLowerCase(), value);
    else if (key === 'text') el.textContent = value;
    else if (key === 'style' && typeof value === 'object') Object.assign(el.style, value);
    else el.setAttribute(key, value === true ? '' : value);
  }
  el.append(...children.flat().filter(c => c !== null && c !== undefined && c !== false));
  return el;
}
export const icon = (d, size = 16) => h('svg', { viewBox: '0 0 16 16', width: size, height: size, class: 'h-ic', 'aria-hidden': 'true', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.4, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, h('path', { d }));
export const ICONS = {
  back: 'M10 3 5 8l5 5', screen: 'M2 3h12v8H2zM6 14h4M8 11v3', phone: 'M5 1.5h6v13H5zM7.5 12.5h1', grid: 'M2.5 2.5h4v4h-4zM9.5 2.5h4v4h-4zM2.5 9.5h4v4h-4zM9.5 9.5h4v4h-4z',
  short: 'M3 4h10M3 8h6M3 12h3', ask: 'M5.6 6a2.4 2.4 0 1 1 3.5 2.2c-.7.4-1.1.8-1.1 1.6M8 12.4v.1', keys: 'M1.5 4.5h13v7h-13zM4 7h.1M6.5 7h.1M9 7h.1M11.5 7h.1M5 9.5h6',
  play: 'M5 3.5v9l7-4.5z', pause: 'M5 3.5v9M11 3.5v9', black: 'M2.5 3.5h11v9h-11zM3 13 13 3', laser: 'M8 6.2a1.8 1.8 0 1 0 0 3.6 1.8 1.8 0 0 0 0-3.6M8 1.5v2M8 12.5v2M1.5 8h2M12.5 8h2',
  pen: 'M3 13l.8-3L11 2.8 13.2 5 6 12.2zM9.6 4.2l2.2 2.2', marker: 'M4 9.5 9.5 4 12 6.5 6.5 12H4zM2.5 14h11', zoom: 'M7 2.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9M10.3 10.3 14 14M5 7h4M7 5v4',
  undo: 'M5.5 3 2.5 6l3 3M2.5 6H10a3.5 3.5 0 0 1 0 7H7', wipe: 'M3 4.5h10M6.5 4V2.5h3V4M4.5 4.5l.6 9h5.8l.6-9', prev: 'M10 3 5 8l5 5', next: 'M6 3l5 5-5 5', mic: 'M8 1.5a2 2 0 0 0-2 2v4a2 2 0 0 0 4 0v-4a2 2 0 0 0-2-2M3.8 7.5a4.2 4.2 0 0 0 8.4 0M8 11.7v2.8',
  close: 'M3.5 3.5l9 9M12.5 3.5l-9 9', sound: 'M2.5 6v4H5l3.5 3V3L5 6zM11 5.5a3.5 3.5 0 0 1 0 5', full: 'M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10', reset: 'M13 8a5 5 0 1 1-1.5-3.6M13 2v3h-3',
};
export const clock = seconds => {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) return '–';
  const s = Math.floor(Math.abs(seconds) + 0.001), sign = seconds < 0 && s > 0 ? '−' : '';
  return s >= 3600 ? `${sign}${Math.floor(s / 3600)}:${String(Math.floor(s % 3600 / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}` : `${sign}${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
};
