// Where a presentation is left: the tab and the slide that were open, what was written and what has nothing yet. The family's
// place.js keeps it in the Hub and brings it back the next time the presentation is opened. Without it nothing happens.
import { useEffect, useRef } from "react";
import { goReplace } from "../App.jsx";
import { approvedCount } from "../format.js";
import { familyAddress } from "./FamilyArrival.jsx";

const SAYS = new Set(["text", "title", "subtitle", "heading", "items", "quote", "caption", "author", "label", "body", "left", "right", "columns", "events", "metrics", "options", "question"]);
const ALONE = new Set(["title", "section", "closing", "quote", "image_full"]);   // these are fine with a title and nothing else

function words(value, out = []) {
  if (typeof value === "string") { if (value.trim()) out.push(value.trim()); }
  else if (Array.isArray(value)) value.forEach((one) => words(one, out));
  else if (value && typeof value === "object") for (const [key, one] of Object.entries(value)) if (SAYS.has(key)) words(one, out);
  return out;
}
const inOrder = (deck) => (deck?.slides || []).slice().sort((a, b) => a.position - b.position);

/** What the presentation says, slide by slide: two of these tell what was written meanwhile. */
export const deckText = (deck) => inOrder(deck).map((slide) => [slide.title || "", slide.subtitle, ...words(slide.blocks), slide.notes].filter(Boolean).join("\n")).join("\n");

/** What is still to do, as the presentation itself shows it. */
export function deckLeft(deck, es) {
  const slides = inOrder(deck), approved = approvedCount(deck);
  const empty = slides.filter((slide) => !ALONE.has(slide.layout) && !(slide.blocks || []).length);
  const left = !empty.length ? [] : empty.length === 1 ? [es ? `Sin contenido: ${empty[0].title || "una diapositiva"}` : `Nothing on it yet: ${empty[0].title || "a slide"}`]
    : [es ? `${empty.length} diapositivas sin contenido` : `${empty.length} slides with nothing on them yet`];
  if (approved > 0 && approved < slides.length) left.push(es ? `${slides.length - approved} de ${slides.length} diapositivas por aprobar` : `${slides.length - approved} of ${slides.length} slides to approve`);
  return left;
}

let ready;
/** gestures.js loads the module by itself; this waits for it instead of asking for a file an older shared package lacks. */
const familyPlace = () => window.hoardPlace ? Promise.resolve(window.hoardPlace) : (ready ??= new Promise((resolve) => {
  let left = 40;
  const timer = setInterval(() => { if (window.hoardPlace || (left -= 1) <= 0) { clearInterval(timer); resolve(window.hoardPlace); } }, 250);
}));

/** `given`: the address already says where to go (a tab, a slide, a source). */
export function useDeckPlace({ deckId, deck, tab, active, query, lang }) {
  const now = useRef({});
  const slides = inOrder(deck), slide = active === "slides" ? slides.find((one) => one.id === query.get("slide")) || slides[0] : null;
  now.current = { deck, active, slide, lang, given: Boolean(tab) || ["slide", "source", "proposal"].some((key) => query.has(key)) };
  const loaded = Boolean(deck);
  useEffect(() => {
    if (!loaded) return undefined;
    let over = false, stop = () => {};
    void familyPlace().then((place) => {
      if (over || !place) return;
      stop = place.track(familyAddress("deck", deckId), {
        title: () => now.current.deck?.title,
        text: () => deckText(now.current.deck),
        where: () => now.current.slide?.title,
        left: () => deckLeft(now.current.deck, now.current.lang !== "en"),
        view: () => ({ tab: now.current.active, slide: now.current.slide?.id || null }),
        restore: (view, _found, asked) => {
          if (!view?.tab || !asked && now.current.given) return;
          const there = view.tab === "slides" && inOrder(now.current.deck).some((one) => one.id === view.slide);
          goReplace(`deck/${encodeURIComponent(deckId)}/${view.tab}${there ? `?slide=${encodeURIComponent(view.slide)}` : ""}`);
        },
      });
    });
    return () => { over = true; stop(); };
  }, [deckId, loaded]);
}
