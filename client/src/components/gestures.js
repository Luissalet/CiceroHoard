import { useEffect, useRef } from "react";

// What the family's own gestures (Space, Ctrl K, the tray) can do in the page on screen: each page tells its actions while it is there.
const pages = new Map();

function tell() {
  const actions = [...pages.values()].flatMap((page) => page.current.actions || []);
  window.hoardGestures = Object.assign(window.hoardGestures || {}, {
    actions: actions.map((action) => ({ ...action, run: (things) => action.run(things) })),
    open: (thing) => {
      if (thing.app !== "cicero") return false;
      window.location.hash = `#/${thing.kind === "deck" ? `deck/${thing.id}/slides` : `${thing.kind}/${thing.id}`}`;
      return true;
    },
  });
}

export function useGestures(name, page) {
  const latest = useRef(page);
  latest.current = page;
  useEffect(() => {
    pages.set(name, latest);
    tell();
    return () => { pages.delete(name); tell(); };
  }, [name]);
  useEffect(tell);
}
