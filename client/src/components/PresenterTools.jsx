import React, { useEffect, useState } from "react";
import { Highlighter, LayoutGrid, MessageCircleQuestion, Pencil, Pointer, Trash2, Undo2 } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import SlideFrame from "./SlideFrame.jsx";
import { Section } from "./ui.jsx";

// What the presenter does beside the slide: point, draw and wipe on it, go to any slide seeing them all, and the
// prepared questions of the talk.
const WORDS = {
  es: { tools: "Sobre la diapositiva", laser: "Puntero", pen: "Lápiz", marker: "Rotulador", undo: "Borrar el último trazo", wipe: "Borrar todo", color: "Color {n}",
    all: "Todas", title: "Ir a una diapositiva", find: "Buscar por título o notas", none: "Ninguna diapositiva con eso.", close: "Cerrar",
    ask: "Preguntas", askTitle: "Preguntas", filter: "Buscar", noAnswer: "Sin respuesta preparada.", see: "Ver la diapositiva {n}", back: "Volver a la {n}", noneAsk: "Ninguna pregunta con eso." },
  en: { tools: "On the slide", laser: "Pointer", pen: "Pen", marker: "Marker", undo: "Erase the last stroke", wipe: "Erase all", color: "Colour {n}",
    all: "All", title: "Go to a slide", find: "Search by title or notes", none: "No slide with that.", close: "Close",
    ask: "Questions", askTitle: "Questions", filter: "Search", noAnswer: "No prepared answer.", see: "See slide {n}", back: "Back to {n}", noneAsk: "No question with that." },
};
const COLORS = ["#e5484d", "#2f7fd6", "#111111", "#ffd84d"];
const useWords = () => { const { lang } = useApp(); return WORDS[lang] || WORDS.es; };
const fold = (text) => String(text || "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const matches = (hay, query) => fold(query).split(/\s+/).filter(Boolean).every((word) => fold(hay).includes(word));

/** The tools of the small slide: the page inside `frame` draws and points; here only which tool is in the hand. */
export function DrawTools({ frame, inked, disabled, command }) {
  const w = useWords();
  const [tool, setTool] = useState("");
  const [color, setColor] = useState(COLORS[0]);
  useEffect(() => {
    const send = () => frame.current?.contentWindow?.postMessage({ show: 1, type: "tool", tool: tool || null, pen: { color } }, window.location.origin);
    send();
    // the page of the slide says hello when it loads and every second: it gets the tool again after a reload
    const hello = (event) => { if (event.source === frame.current?.contentWindow && event.data?.show && event.data.type === "hello") send(); };
    window.addEventListener("message", hello);
    return () => window.removeEventListener("message", hello);
  }, [frame, tool, color]);
  const pick = (name) => {
    setTool((now) => (now === name ? "" : name));
    if (name === "marker" && color === COLORS[2]) setColor(COLORS[3]);
  };
  const toggle = (name, Icon) => <button type="button" className={`btn btn-sm ${tool === name ? "btn-active" : ""}`} aria-pressed={tool === name} onClick={() => pick(name)}><Icon size={15} />{w[name]}</button>;
  return (
    <div className="flex flex-wrap items-center gap-2 pt-2" role="toolbar" aria-label={w.tools}>
      {toggle("laser", Pointer)}{toggle("pen", Pencil)}{toggle("marker", Highlighter)}
      <span className="inline-flex gap-1">
        {COLORS.map((value, i) => <button key={value} type="button" className="presenter-color" style={{ background: value }} aria-label={w.color.replace("{n}", i + 1)} title={w.color.replace("{n}", i + 1)}
          aria-pressed={color === value} onClick={() => { setColor(value); setTool((now) => (now === "marker" ? now : "pen")); }} />)}
      </span>
      <button type="button" className="btn btn-icon" title={w.undo} aria-label={w.undo} disabled={disabled || !inked} onClick={() => command("ink_undo")}><Undo2 size={16} /></button>
      <button type="button" className="btn btn-icon" title={w.wipe} aria-label={w.wipe} disabled={disabled || !inked} onClick={() => command("ink_clear")}><Trash2 size={16} /></button>
    </div>
  );
}

export function PanelButtons({ open, setOpen, asks }) {
  const w = useWords();
  const button = (name, Icon) => <button type="button" className={`btn ${open === name ? "btn-active" : ""}`} aria-expanded={open === name} onClick={() => setOpen(open === name ? "" : name)}><Icon size={16} />{w[name]}</button>;
  return <>{button("all", LayoutGrid)}{asks > 0 && button("ask", MessageCircleQuestion)}</>;
}

export function SlideGrid({ deckId, room, notes, onGo, onClose }) {
  const w = useWords();
  const [query, setQuery] = useState("");
  const found = room.slides.map((s, i) => ({ ...s, at: i })).filter((s) => (/^\d+$/.test(query.trim()) ? s.at + 1 === Number(query.trim()) : matches(`${s.title} ${notes.find((n) => n.id === s.id)?.notes || ""}`, query)));
  return (
    <div className="my-2">
      <Section title={w.title} right={<button type="button" className="btn btn-sm" onClick={onClose}>{w.close}</button>}>
        <input className="field mb-3" type="search" autoFocus aria-label={w.find} placeholder={w.find} value={query} onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && found[0] && query.trim()) onGo(found[0].at); }} />
        {found.length === 0 && <p className="help">{w.none}</p>}
        <ol className="presenter-grid">
          {found.map((s) => (
            <li key={s.id}>
              <button type="button" aria-current={s.at === room.slide_index ? "true" : undefined} aria-label={`${s.at + 1}. ${s.title}`} onClick={() => onGo(s.at)}>
                <SlideFrame inert deckId={deckId} slide={s} />
                <span aria-hidden="true"><b className="num">{s.at + 1}</b> {s.title}</span>
              </button>
            </li>
          ))}
        </ol>
      </Section>
    </div>
  );
}

export function Questions({ deckId, room, command, disabled, items, onClose }) {
  const w = useWords();
  const [query, setQuery] = useState("");
  const place = (id) => room.slides.findIndex((s) => s.id === id) + 1;
  const found = items.filter((q) => matches(`${q.question} ${q.answer}`, query));
  const back = room.stack?.length ? room.stack[room.stack.length - 1][0] : null;
  return (
    <div className="my-2">
      <Section title={w.askTitle} right={<span className="flex gap-2">
        {back !== null && <button type="button" className="btn btn-sm" disabled={disabled} onClick={() => command("return")}>{w.back.replace("{n}", back + 1)}</button>}
        <button type="button" className="btn btn-sm" onClick={onClose}>{w.close}</button></span>}>
        <input className="field mb-2" type="search" aria-label={w.filter} placeholder={w.filter} value={query} onChange={(e) => setQuery(e.target.value)} />
        {found.length === 0 && <p className="help">{w.noneAsk}</p>}
        {found.map((q, i) => (
          <details key={q.question + i} className="border-t py-2" style={{ borderColor: "var(--line)" }}>
            <summary className="cursor-pointer font-semibold">{q.question}</summary>
            <p className="my-2 [overflow-wrap:anywhere]">{q.answer || w.noAnswer}</p>
            {q.source && <p className="help"><b>{q.source.title}</b>{q.source.quote ? ` “${q.source.quote}”` : ""}</p>}
            {q.slide_id && place(q.slide_id) > 0 && <button type="button" className="btn btn-sm mt-1" disabled={disabled} onClick={() => command("branch", { slide_id: q.slide_id })}>{w.see.replace("{n}", place(q.slide_id))}</button>}
          </details>
        ))}
      </Section>
    </div>
  );
}
