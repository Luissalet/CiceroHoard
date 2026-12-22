import * as React from "react";

const { useEffect, useRef, useState } = React;

// A cover is a whole document, and a library shows dozens. The list is painted first; then only the covers on screen
// are opened, a few at a time, so that typing and scrolling never wait for them.
const TOGETHER = 3;
const SETTLE_MS = 120;
const LONGEST_MS = 5000;
const line = [];
let opening = 0;

function advance() {
  while (opening < TOGETHER && line.length) {
    const open = line.shift();
    let ended = false;
    opening += 1;
    const done = () => {
      if (ended) return;
      ended = true;
      window.clearTimeout(limit);
      opening -= 1;
      advance();
    };
    const limit = window.setTimeout(done, LONGEST_MS);
    open(done);
  }
}

/** Asks for a turn. Returns how to give it up while it has not come. */
function turn(open) {
  const timer = window.setTimeout(() => { line.push(open); advance(); }, SETTLE_MS);
  return () => {
    window.clearTimeout(timer);
    const at = line.indexOf(open);
    if (at >= 0) line.splice(at, 1);
  };
}

export default function Cover({ src }) {
  const box = useRef(null);
  const done = useRef(null);
  const [opened, setOpened] = useState(false);
  useEffect(() => {
    let leave = null;
    const eye = new IntersectionObserver((seen) => {
      if (done.current) return;
      const visible = seen[seen.length - 1].isIntersecting;
      if (visible && !leave) leave = turn((finished) => { done.current = finished; eye.disconnect(); setOpened(true); });
      else if (!visible && leave) { leave(); leave = null; }
    });
    eye.observe(box.current);
    return () => { eye.disconnect(); leave?.(); done.current?.(); };
  }, []);
  return (
    <span ref={box} className="slide-frame slide-frame-inert block">
      {opened && <iframe tabIndex={-1} aria-hidden="true" title="" src={src} onLoad={() => done.current?.()} />}
    </span>
  );
}
