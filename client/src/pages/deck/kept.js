// What was written and could not be saved on the way out (it changed in another window, the app did not answer): this
// browser keeps it until the same place is opened again, where it comes back as changes still to be saved.
import { useEffect, useRef } from "react";

const memory = new Map();                                // the same entries, for a browser without storage or with it full
const flying = new Set();                                // kept while its save has no answer yet: not to be brought back
const placeOf = (deckId, place) => `cicero-kept:${deckId}:${place}:`;
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
let count = 0;

export function keep(deckId, place, base, draft, { saving = false } = {}) {
  const id = `${placeOf(deckId, place)}${Date.now()}-${String(count += 1).padStart(6, "0")}`;
  memory.set(id, { base, draft });
  if (saving) flying.add(id);
  try { window.localStorage.setItem(id, JSON.stringify({ base, draft })); } catch { /* the one in memory remains */ }
  return id;
}

export function forget(id) {
  memory.delete(id);
  flying.delete(id);
  try { window.localStorage.removeItem(id); } catch { /* nothing was stored */ }
}

/** Its save failed: whoever has that place open brings it back. */
export function land(id) {
  flying.delete(id);
  window.dispatchEvent(new CustomEvent("cicero:kept"));
}

/** Everything kept of a place, the oldest first; it is taken out, since whoever asks shows it. */
export function takeKept(deckId, place) {
  const start = placeOf(deckId, place);
  const ids = new Set(memory.keys());
  try { for (let i = 0; i < window.localStorage.length; i += 1) ids.add(window.localStorage.key(i)); } catch { /* only the ones in memory */ }
  return [...ids].filter((id) => id.startsWith(start) && !flying.has(id)).sort().map((id) => {
    let entry = memory.get(id);
    try { entry ||= JSON.parse(window.localStorage.getItem(id)); } catch { /* unreadable: nothing to bring back */ }
    forget(id);
    return entry;
  }).filter((entry) => entry?.base && entry.draft);
}

const blocksOver = (base, mine, now) => {
  const old = new Map(base.map((b) => [b.id, b])), current = new Map(now.map((b) => [b.id, b]));
  const kept = mine.filter((b) => !b.id || current.has(b.id) || !same(b, old.get(b.id)))
    .map((b) => (b.id && current.has(b.id) && same(b, old.get(b.id)) ? current.get(b.id) : b));
  return [...kept, ...now.filter((b) => b.id && !old.has(b.id) && !kept.some((k) => k.id === b.id))];
};

/** What was written, put over what is there now: only what the person had changed, and block by block. */
export function rebase({ base, draft }, now) {
  if (Array.isArray(draft)) return draft;
  const next = { ...now };
  for (const key of Object.keys(now)) {
    if (!(key in draft) || same(draft[key], base[key])) continue;
    next[key] = key === "blocks" ? blocksOver(base.blocks, draft.blocks, now.blocks) : draft[key];
  }
  return next;
}

/** A form that asks before it is left: by a door that does not ask, what was written waits for the person to come back. */
export function useKept(deckId, place, saved, draft, setDraft, discarded, onBack) {
  const latest = useRef(null);
  latest.current = { saved, draft };
  useEffect(() => {
    discarded.current = false;
    let now = latest.current.saved;
    for (const entry of takeKept(deckId, place)) now = rebase(entry, now);
    if (!same(now, latest.current.saved)) { setDraft(now); onBack(); }
    return () => {
      const { saved: base, draft: written } = latest.current;
      if (!discarded.current && !same(base, written)) keep(deckId, place, base, written);
    };
  }, [deckId, place]);
}
