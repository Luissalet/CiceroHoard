import React, { useEffect, useRef, useState } from "react";

// The first slide of a presentation on its card. A library has dozens: only the ones on screen are opened.
export default function Cover({ src }) {
  const box = useRef(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const eye = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) { setSeen(true); eye.disconnect(); }
    });
    eye.observe(box.current);
    return () => eye.disconnect();
  }, []);
  return (
    <span ref={box} className="slide-frame slide-frame-inert block mb-3">
      {seen && <iframe tabIndex={-1} aria-hidden="true" title="" loading="lazy" src={src} />}
    </span>
  );
}
