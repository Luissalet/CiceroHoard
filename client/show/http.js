// The live talk as the presenter's page talks to it. A network cut has no `status`; anything the server says has one.
export async function call(method, url, body) {
  const response = await fetch(url, { method, headers: body === undefined ? {} : { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
  const text = await response.text(); let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = { error: text.slice(0, 200) }; }
  if (!response.ok) throw Object.assign(new Error(data?.error || `Error ${response.status}`), { status: response.status, code: data?.code });
  return data;
}
export function listenTo(url, onMessage, onLost) {
  const events = new EventSource(url); let fails = 0;
  events.onmessage = event => { fails = 0; onMessage(JSON.parse(event.data)); };
  events.onerror = () => { fails += 1; if (events.readyState === EventSource.CLOSED || fails > 2) { events.close(); onLost?.(); } };
  return () => events.close();
}
export function httpServer(deckId, room) {
  const deck = `/api/decks/${encodeURIComponent(deckId)}`; let session = room.session_id;
  const live = () => `${deck}/live/${session}`;
  return {
    command: command => call('POST', `${live()}/control`, command),
    state: () => call('GET', `${live()}/state`),
    media: body => call('POST', `${live()}/media`, body),
    point: body => { call('POST', `${live()}/pointer`, body).catch(() => {}); },
    adopt: async body => { const answer = await call('POST', `${deck}/live-adopt`, body); session = answer.session_id; return answer; },
    restart: () => call('POST', `${deck}/live`, { restart: true, keep: true }),
    events: (onMessage, onLost) => listenTo(`${live()}/events`, onMessage, onLost),
    saveTimes: () => call('POST', `${deck}/rehearsal/runs`, {}),
    phone: { now: () => call('GET', `${deck}/phone`), open: address => call('POST', `${deck}/phone`, { address: address || '' }), close: () => call('DELETE', `${deck}/phone`) },
  };
}
