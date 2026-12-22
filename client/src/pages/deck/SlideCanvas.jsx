import React, { useCallback, useEffect, useRef, useState } from "react";
import { useApp } from "../../App.jsx";
import { Ic } from "../../components/ui.jsx";
import { clean, joinField, readField, splitField, splits, toDraw, writeField } from "./fields.js";
import { passGestures } from "../../components/Embeds.jsx";

// The slide, written on the slide. The server draws what is on the screen and not saved yet (the same HTML that ends up in the
// exports) and says where each text comes from; pressing one puts the caret there, and what is typed goes to the draft.
const EDIT_CSS = `
[data-edit]{cursor:text;outline:none;border-radius:2px;min-width:12px;min-height:1em}
[data-edit]:hover:not([contenteditable]){box-shadow:0 0 0 1.5px rgba(236,184,79,.55)}
[data-hint]{opacity:.38}
[contenteditable]{caret-color:currentColor;white-space:pre-wrap}
[data-block]{cursor:default}`;
const LEFT = 72, WIDE = 1136, BOTTOM = 652;
const topOf = (draft) => (draft.subtitle.trim() ? 204 : draft.title.trim() ? 168 : 60);
const between = (value, low, high) => Math.min(high, Math.max(low, value));

export default function SlideCanvas({ deckId, slideId, draft, chosen, onChoose, onDraft, onKey, label, handle }) {
  const { t } = useApp();
  const frame = useRef(null);
  const latest = useRef({});
  latest.current = { draft, onChoose, onDraft, onKey, t };
  const editing = useRef(null);                 // { el, block, field }
  const wanted = useRef(null);                  // where the caret goes after the next drawing
  const places = useRef([]);
  const drawn = useRef("");
  const seq = useRef(0);
  const [boxes, setBoxes] = useState({});
  const [problem, setProblem] = useState("");
  const [drag, setDrag] = useState(null);

  const measure = useCallback(() => {
    const doc = frame.current?.contentDocument;
    const stage = doc?.querySelector(".slide");
    if (!stage) return;
    stage.style.setProperty("--s", stage.clientWidth / 1280);
    const whole = stage.getBoundingClientRect();
    const found = {};
    for (const el of doc.querySelectorAll("[data-block]")) {
      const r = el.getBoundingClientRect();
      if (!r.width && !r.height) continue;
      const at = places.current[Number(el.dataset.block)];
      const x = (r.left - whole.left) / whole.width, y = (r.top - whole.top) / whole.height;
      const box = found[at] || { x, y, r: x, b: y };
      found[at] = { x: Math.min(box.x, x), y: Math.min(box.y, y), r: Math.max(box.r, x + r.width / whole.width), b: Math.max(box.b, y + r.height / whole.height) };
    }
    setBoxes(found);
  }, []);

  const draw = useCallback(async () => {
    if (editing.current) return;                // what is being typed is already on the slide
    const { body, places: next } = toDraw(latest.current.draft, latest.current.t);
    const n = ++seq.current;
    let html;
    try {
      const response = await fetch(`/api/decks/${encodeURIComponent(deckId)}/slides/${encodeURIComponent(slideId)}/draft.html`,
        { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      html = await response.text();
      if (!response.ok) throw new Error(JSON.parse(html).error);
    } catch (e) {
      if (n === seq.current && frame.current) setProblem(e instanceof SyntaxError || e instanceof TypeError ? latest.current.t("network_error") : e.message);
      return;
    }
    if (n !== seq.current || editing.current || !frame.current) return;
    setProblem("");
    places.current = next;
    const doc = frame.current?.contentDocument;
    const now = doc?.querySelector("main.deck");
    const parsed = new DOMParser().parseFromString(html, "text/html");
    if (!now || parsed.querySelector("[data-scene]")) {       // the first time, and a 3D scene, which its own script draws
      if (drawn.current !== html) frame.current.srcdoc = html;
      drawn.current = html;
      return;
    }
    drawn.current = html;
    now.replaceWith(doc.adoptNode(parsed.querySelector("main.deck")));
    doc.documentElement.lang = parsed.documentElement.lang;
    settle();
  }, [deckId, slideId]);

  // `whole`: the element already shows what the draft has, or will have in a moment
  const begin = (el, caret, whole = false) => {
    if (editing.current?.el === el) return;
    finish(false);
    const block = el.closest("[data-block]") ? places.current[Number(el.closest("[data-block]").dataset.block)] : null;
    const field = el.dataset.edit;
    if (!whole) {
      const text = clean(readField(latest.current.draft, block, field));
      if (clean(el.textContent) !== text || !text) el.textContent = text;
    }
    delete el.dataset.hint;
    el.contentEditable = "plaintext-only";
    editing.current = { el, block, field };
    latest.current.onChoose(block, { writing: true });
    if (caret === undefined) return;
    el.focus();
    const range = el.ownerDocument.createRange();
    const node = el.firstChild;
    if (node) range.setStart(node, Math.min(caret < 0 ? node.length : caret, node.length)); else range.setStart(el, 0);
    range.collapse(true);
    const selection = el.ownerDocument.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
  };
  const finish = (redraw = true) => {
    const was = editing.current;
    if (!was) return;
    editing.current = null;
    was.el.removeAttribute("contenteditable");
    if (redraw) void draw();
  };
  const settle = () => {
    measure();
    const next = wanted.current;
    wanted.current = null;
    if (!next) return;
    const doc = frame.current.contentDocument;
    const el = [...doc.querySelectorAll("[data-edit]")].find((one) => one.dataset.edit === next.field
      && (next.block === null ? !one.closest("[data-block]") : places.current[Number(one.closest("[data-block]")?.dataset.block)] === next.block));
    if (el) { frame.current.contentWindow.focus(); begin(el, next.caret); }
  };

  const wire = () => {
    const doc = frame.current?.contentDocument;
    if (!doc?.querySelector("main.deck") || doc.wired) { measure(); return; }
    doc.wired = true;
    const style = doc.createElement("style");
    style.textContent = EDIT_CSS;
    doc.head.append(style);
    doc.addEventListener("pointerdown", (event) => {
      window.document.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }));      // menus of the page close too
      const text = event.target.closest?.("[data-edit]");
      if (text) { begin(text); return; }
      finish();
      const block = event.target.closest?.("[data-block]");
      latest.current.onChoose(block ? places.current[Number(block.dataset.block)] : null, {});
    }, true);
    passGestures(doc, frame.current, () => Boolean(editing.current));
    doc.addEventListener("input", (event) => {
      const now = editing.current;
      if (!now || event.target !== now.el) return;
      const value = clean(now.el.textContent).replace(/\s*\n\s*/g, " ");
      latest.current.onDraft((d) => writeField(d, now.block, now.field, value), `${now.block}/${now.field}`);
    });
    doc.addEventListener("focusout", (event) => { if (editing.current?.el === event.target) finish(); });
    doc.addEventListener("keydown", (event) => {
      const now = editing.current;
      if (!now) { latest.current.onKey(event); return; }
      const selection = doc.getSelection();
      const here = () => {
        const range = doc.createRange();
        range.selectNodeContents(now.el);
        range.setEnd(selection.anchorNode, selection.anchorOffset);
        return clean(range.toString()).length;
      };
      const text = () => clean(now.el.textContent);
      const line = splits(latest.current.draft, now.block, now.field);
      // Lines open and close on the slide at once, so that nothing typed is lost; the server fits them when the writing ends.
      const move = (el, caret, change) => {
        event.preventDefault();
        const key = now.field.split("/")[0];
        [...now.el.closest("[data-block]").querySelectorAll(`[data-edit^="${key}/"]`)].forEach((one, i) => { one.dataset.edit = `${key}/${i}`; });
        finish(false);
        latest.current.onDraft(change);
        begin(el, caret, true);
      };
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") { finish(); latest.current.onKey(event); }
      else if (event.key === "Escape") { event.preventDefault(); now.el.blur(); finish(); }
      else if (event.key === "Enter" && !event.isComposing) {
        event.preventDefault();
        if (!line) { now.el.blur(); finish(); return; }
        selection.deleteFromDocument();
        const at = here(), whole = text(), before = whole.slice(0, at).trimEnd(), after = whole.slice(at).trimStart();
        const rest = now.el.cloneNode(false);
        rest.removeAttribute("contenteditable");
        rest.textContent = after;
        now.el.textContent = before;
        now.el.after(rest);
        move(rest, 0, (d) => splitField(d, now.block, now.field, before || "\u200b", after || "\u200b"));
      } else if (event.key === "Backspace" && line && selection.isCollapsed && here() === 0) {
        const joined = joinField(latest.current.draft, now.block, now.field, text());
        const previous = joined && [...now.el.closest("[data-block]").querySelectorAll("[data-edit]")].find((one) => one.dataset.edit === joined.field);
        if (!previous) return;
        previous.textContent = clean(previous.textContent) + text();
        const gone = now.el;
        move(previous, joined.caret, () => joined.draft);
        gone.remove();
      } else if (event.key === "Tab") {
        event.preventDefault();
        const all = [...doc.querySelectorAll("[data-edit]")];
        const next = all[all.indexOf(now.el) + (event.shiftKey ? -1 : 1)];
        if (next) begin(next, -1); else { now.el.blur(); finish(); }
      }
    });
    settle();
  };

  // the first drawing at once; then a moment after the last change
  const first = useRef(true);
  const key = JSON.stringify([draft.layout, draft.title, draft.subtitle, draft.blocks]);
  useEffect(() => {
    if (first.current || wanted.current) { first.current = false; void draw(); return undefined; }
    const timer = setTimeout(draw, 160);
    return () => clearTimeout(timer);
  }, [key, draw]);
  useEffect(() => {
    const watch = new ResizeObserver(measure);
    watch.observe(frame.current);
    return () => watch.disconnect();
  }, [measure]);

  const frameOf = (block, i, all) => block.frame || [0, i / Math.max(1, all.length), 1, 1 / Math.max(1, all.length)];
  if (handle) handle.current = {
    write: (block, field) => { wanted.current = { block, field, caret: -1 }; void draw(); },
    /** Each block where it is now, as fractions of the content area: what a free composition starts from. */
    frames: () => {
      const top = topOf(draft), tall = BOTTOM - top;
      return draft.blocks.map((block, i) => {
        const box = boxes[i];
        if (!box) return frameOf(block, i, draft.blocks);
        const x = between((box.x * 1280 - LEFT) / WIDE, 0, .95), y = between((box.y * 720 - top) / tall, 0, .95);
        return [x, y, between((box.r - box.x) * 1280 / WIDE, .05, 1 - x), between((box.b - box.y) * 720 / tall, .05, 1 - y)].map((n) => Math.round(n * 10000) / 10000);
      });
    },
  };

  const free = draft.layout === "freeform" && chosen !== null && draft.blocks[chosen];
  const grab = (event, resize) => {
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    const whole = frame.current.getBoundingClientRect();
    const tall = BOTTOM - topOf(draft);
    const start = frameOf(free, chosen, draft.blocks);
    const others = draft.blocks.flatMap((block, i) => (i === chosen ? [] : [frameOf(block, i, draft.blocks)]));
    const edges = [[0, .5, 1, ...others.flatMap((f) => [f[0], f[0] + f[2]])], [0, .5, 1, ...others.flatMap((f) => [f[1], f[1] + f[3]])]];
    const snap = (value, axis) => edges[axis].find((edge) => Math.abs(edge - value) < .012) ?? value;
    let next = start;
    const move = (e) => {
      const dx = (e.clientX - event.clientX) / whole.width * 1280 / WIDE, dy = (e.clientY - event.clientY) / whole.height * 720 / tall;
      if (resize) next = [start[0], start[1], between(snap(start[0] + start[2] + dx, 0) - start[0], .05, 1 - start[0]), between(snap(start[1] + start[3] + dy, 1) - start[1], .05, 1 - start[1])];
      else {
        const place = (from, size, by, axis) => {
          const low = snap(from + by, axis), high = snap(from + by + size, axis) - size;
          return between(low !== from + by ? low : high, 0, 1 - size);
        };
        next = [place(start[0], start[2], dx, 0), place(start[1], start[3], dy, 1), start[2], start[3]];
      }
      setDrag(next);
    };
    const target = event.currentTarget;
    const stop = () => {
      target.removeEventListener("pointermove", move);
      target.removeEventListener("pointerup", stop);
      target.removeEventListener("pointercancel", stop);
      setDrag(null);
      const value = next.map((n) => Math.round(n * 10000) / 10000);
      if (next !== start) onDraft((d) => ({ ...d, blocks: d.blocks.map((b, i) => (i === chosen ? { ...b, frame: value } : { ...b, frame: frameOf(b, i, d.blocks) })) }));
    };
    target.addEventListener("pointermove", move);
    target.addEventListener("pointerup", stop);
    target.addEventListener("pointercancel", stop);
  };
  let mark = chosen === null ? null : boxes[chosen];
  if (free) {
    const [x, y, w, h] = drag || frameOf(free, chosen, draft.blocks);
    const top = topOf(draft), tall = BOTTOM - top;
    mark = { x: (LEFT + x * WIDE) / 1280, y: (top + y * tall) / 720, r: (LEFT + (x + w) * WIDE) / 1280, b: (top + (y + h) * tall) / 720 };
  }
  const pad = free ? 0 : 6;
  return (
    <div className="lienzo">
      <div className="slide-frame"><iframe ref={frame} title={label} onLoad={wire} /></div>
      {mark && (
        <div className="marco" style={{ left: `calc(${mark.x * 100}% - ${pad}px)`, top: `calc(${mark.y * 100}% - ${pad}px)`, width: `calc(${(mark.r - mark.x) * 100}% + ${pad * 2}px)`, height: `calc(${(mark.b - mark.y) * 100}% + ${pad * 2}px)` }}>
          {free && <><b title={t("canvas_move")} onPointerDown={(e) => grab(e, false)}><Ic d="move" /></b><i title={t("canvas_resize")} onPointerDown={(e) => grab(e, true)} /></>}
        </div>
      )}
      {problem && <p className="h-error" role="status" style={{ position: "absolute", left: 0, top: "calc(100% + 6px)" }}>{problem}</p>}
    </div>
  );
}
