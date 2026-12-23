import { useCallback, useRef, useState } from "react";

// The draft of a slide with its own undo. Typing in the same place, without stopping, is one step.
const placeOf = (before, next) => {
  const changed = Object.keys(next).filter((key) => JSON.stringify(before[key]) !== JSON.stringify(next[key]));
  if (changed.length !== 1 || Math.abs(JSON.stringify(before).length - JSON.stringify(next).length) > 2) return "";
  if (changed[0] !== "blocks") return changed[0];
  if (before.blocks.length !== next.blocks.length) return "";
  const at = next.blocks.map((b, i) => (JSON.stringify(b) === JSON.stringify(before.blocks[i]) ? null : i)).filter((i) => i !== null);
  return at.length === 1 ? `blocks/${at[0]}` : "";
};

export function useDraft(initial) {
  const [steps, setSteps] = useState({ past: [], now: initial, future: [] });
  const current = useRef(steps);
  const last = useRef({ place: "", at: 0 });
  const put = (next) => { current.current = next; setSteps(next); };
  const set = useCallback((change) => {
    const { past, now } = current.current;
    const next = typeof change === "function" ? change(now) : change;
    if (JSON.stringify(next) === JSON.stringify(now)) return;
    const place = placeOf(now, next), at = Date.now();
    const joins = place && place === last.current.place && at - last.current.at < 800 && past.length > 0;
    last.current = { place, at };
    put({ past: joins ? past : [...past, now].slice(-100), now: next, future: [] });
  }, []);
  const reset = useCallback((value) => { if (JSON.stringify(current.current.now) !== JSON.stringify(value)) put({ past: [], now: value, future: [] }); }, []);
  const undo = useCallback(() => {
    const { past, now, future } = current.current;
    if (!past.length) return;
    last.current = { place: "", at: 0 };
    put({ past: past.slice(0, -1), now: past[past.length - 1], future: [now, ...future] });
  }, []);
  const redo = useCallback(() => {
    const { past, now, future } = current.current;
    if (!future.length) return;
    last.current = { place: "", at: 0 };
    put({ past: [...past, now], now: future[0], future: future.slice(1) });
  }, []);
  return { draft: steps.now, setDraft: set, reset, undo, redo, canUndo: steps.past.length > 0, canRedo: steps.future.length > 0 };
}
