import React, { useEffect, useRef } from "react";
import { deckUri, refreshProposals } from "./Proposals.jsx";

// Things of other apps inside a slide. Picking one and its part, the drop, the pasted address and Ctrl K are the family's shared
// script (/api/family/embed.js, hoard_link.fam_inlays); this file says which presentation it is and puts the block in the slide.
const SCRIPT = "/api/family/embed.js";
let loading = null;

export function loadEmbeds() {
  if (window.hoardEmbeds?.attach) return Promise.resolve(window.hoardEmbeds);
  loading ??= import(/* @vite-ignore */ SCRIPT).then(() => window.hoardEmbeds || null).catch(() => { loading = null; return null; });
  return loading;
}

/** Take things in `ref`: `insert(embed)` puts one in the slide and `change(embed, before)` puts another part in the place of the one just put. */
export function useEmbeds(ref, deckId, { insert, change }) {
  const latest = useRef({});
  latest.current = { insert, change };
  useEffect(() => {
    let stop = null;
    let live = true;
    void loadEmbeds().then((shared) => {
      if (!live || !shared || !ref.current) return;
      stop = shared.attach(ref.current, {
        host: deckUri(deckId),
        insert: (mark, { embed }) => (embed ? latest.current.insert(embed) : undefined),
        change: ({ from, mark }) => { const before = shared.marksIn(from || "")[0]; if (before) latest.current.change(mark, before); return false; },
        links: false,                                  // a slide has no use for a bare address
      });
    });
    return () => { live = false; stop?.(); };
  }, [ref, deckId]);
}

const looked = new Map();

/** Look at the originals when the presentation is opened or comes back to the front. What changed in them arrives as a proposal. */
export function useOriginals(deckId, some) {
  useEffect(() => {
    if (!some) return undefined;
    const look = async (event) => {
      const kept = event?.type === "hoard-proposal-applied";      // the original's side is told which version the slides have now
      if (kept ? event.detail?.uri !== deckUri(deckId) : document.hidden || Date.now() - (looked.get(deckId) || 0) < 15000) return;
      looked.set(deckId, Date.now());
      try {
        const response = await fetch("/api/family/embeds/check", { method: "POST", headers: { "Content-Type": "application/json", "X-Hoard-Request": "1" }, body: JSON.stringify({ host: deckUri(deckId), lang: document.documentElement.lang || "es" }) });
        const { items } = await response.json();
        if (items?.some((item) => item.decided === "pending")) await refreshProposals(deckId);
      } catch { /* without the Hub the slides still show the last version */ }
    };
    void look();
    window.addEventListener("focus", look);
    document.addEventListener("hoard-proposal-applied", look);
    return () => { window.removeEventListener("focus", look); document.removeEventListener("hoard-proposal-applied", look); };
  }, [deckId, some]);
}

/** Where a block comes from, whether its original has changed, and what can be done with it: `onChange(embed)`, with null to take it out. */
export function EmbedLine({ embed, deckId, onChange }) {
  const line = useRef(null);
  const latest = useRef(onChange);
  latest.current = onChange;
  useEffect(() => { void loadEmbeds(); }, []);
  useEffect(() => {
    const node = line.current;
    const heard = (event) => { event.preventDefault(); latest.current(event.detail.mark || null); };
    node.addEventListener("hoard-embed-change", heard);
    return () => node.removeEventListener("hoard-embed-change", heard);
  }, []);
  return (
    <div ref={line} className="my-2">
      <hoard-embed brief="" editable="" host={deckUri(deckId)} uri={embed.uri} part={embed.part || ""} mode={embed.mode || "live"} revision={embed.revision || ""} seen={embed.seen || ""}>
        {embed.title || ""}
      </hoard-embed>
    </div>
  );
}

/** The page of the slide is a frame: what is dropped or pasted on it goes to the desk around it. */
export function passGestures(doc, frame, writing) {
  const again = (event) => {
    const desk = frame.parentElement;
    const mine = event.type === "paste" ? !writing() && /^hoard:\/\/\S+$/.test((event.clipboardData?.getData("text/plain") || "").trim()) : [...(event.dataTransfer?.types || [])].some((type) => type.startsWith("application/x-hoard"));
    if (!desk || !mine) return;
    const box = frame.getBoundingClientRect();
    const copy = event.type === "paste" ? new ClipboardEvent("paste", { clipboardData: event.clipboardData, bubbles: true, cancelable: true })
      : new DragEvent(event.type, { dataTransfer: event.dataTransfer, bubbles: true, cancelable: true, clientX: box.left + event.clientX, clientY: box.top + event.clientY });
    if (!desk.dispatchEvent(copy)) event.preventDefault();
  };
  for (const name of ["dragover", "dragleave", "drop", "paste"]) doc.addEventListener(name, again);
}
