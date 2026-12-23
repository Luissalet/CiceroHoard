import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { deckUri } from "./Proposals.jsx";
import { Field } from "./ui.jsx";

// Things of other apps inside a slide: picked here, kept by the server as an ordinary block that remembers where it comes from.
const WORDS = {
  es: { add: "Incrustar de otra app", title: "Incrustar de otra app", search: "Buscar", none: "Nada que incrustar con ese nombre.", hub: "Hace falta Hoard Hub abierto para ver las cosas de las otras apps.",
    show: "Mostrar como", table: "Tabla", bars: "Barras", line: "Línea", area: "Área", pie: "Tarta", from: "Desde la fila", to: "Hasta la fila",
    follow: "Sigue al original", live: "Sí", fixed: "No, se queda como hoy", insert: "Incrustar", cancel: "Cancelar", of: "De", stays: "Fija", follows: "Sigue al original", update: "Traer como está ahora", unlink: "Desvincular" },
  en: { add: "Embed from another app", title: "Embed from another app", search: "Search", none: "Nothing to embed by that name.", hub: "Hoard Hub has to be open to see the things of other apps.",
    show: "Show as", table: "Table", bars: "Bars", line: "Line", area: "Area", pie: "Pie", from: "From row", to: "To row",
    follow: "Follows the original", live: "Yes", fixed: "No, it stays as today", insert: "Embed", cancel: "Cancel", of: "From", stays: "Fixed", follows: "Follows the original", update: "Bring it as it is now", unlink: "Unlink" },
};
const appOf = (uri) => { const name = String(uri).split("/")[2] || ""; return name.charAt(0).toUpperCase() + name.slice(1); };
const said = (value, lang) => (typeof value === "string" ? value : value?.[lang] || value?.es || value?.en || "");

/** Look at the originals when the presentation is opened or comes back to the front. What changed in them arrives as a proposal. */
export function useOriginals(deckId, some, onChanged) {
  const latest = useRef(onChanged);
  latest.current = onChanged;
  useEffect(() => {
    if (!some) return undefined;
    let last = 0;
    const look = async () => {
      if (document.hidden || Date.now() - last < 15000) return;
      last = Date.now();
      try {
        const { items } = await api.embedCheck({ host: deckUri(deckId), lang: document.documentElement.lang || "es" });
        if (items?.some((item) => item.decided === "pending")) latest.current?.();
      } catch { /* without the Hub the slides still show the last version */ }
    };
    void look();
    window.addEventListener("focus", look);
    return () => window.removeEventListener("focus", look);
  }, [deckId, some]);
}

/** Where a block comes from and what can be done with that. */
export function EmbedLine({ embed, disabled, onUpdate, onUnlink }) {
  const { lang } = useApp();
  const w = WORDS[lang] || WORDS.es;
  return (
    <div className="mb-2 flex flex-wrap items-center gap-2">
      <span className="help min-w-0 [overflow-wrap:anywhere]">{w.of} {appOf(embed.uri)}: {embed.title || embed.uri}</span>
      <span className="chip">{embed.mode === "fixed" ? w.stays : w.follows}</span>
      <span className="ml-auto flex flex-wrap gap-2">
        <button type="button" className="btn btn-sm" disabled={disabled} onClick={onUpdate}>{w.update}</button>
        <button type="button" className="btn btn-sm" disabled={disabled} onClick={onUnlink}>{w.unlink}</button>
      </span>
    </div>
  );
}

/** The button and the panel that pick a thing of another app. `onPick(embed)` puts it in the slide. */
export default function EmbedPicker({ deckId, disabled, onPick }) {
  const { lang, notify } = useApp();
  const w = WORDS[lang] || WORDS.es;
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [found, setFound] = useState(null);
  const [thing, setThing] = useState(null);
  const [table, setTable] = useState(0);                 // how many rows the picked thing has, when it is a table
  const [show, setShow] = useState("table");
  const [rows, setRows] = useState(["", ""]);
  const [mode, setMode] = useState("live");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  useEffect(() => {
    if (!open || thing) return undefined;
    let alive = true;
    const timer = setTimeout(() => {
      api.embedThings(query.trim()).then((r) => { if (alive) { setFound((r.things || []).filter((x) => x.uri !== deckUri(deckId))); setProblem(""); } })
        .catch(() => { if (alive) { setFound([]); setProblem(w.hub); } });
    }, 200);
    return () => { alive = false; clearTimeout(timer); };
  }, [open, thing, query, deckId, w.hub]);
  const close = () => { setOpen(false); setThing(null); setQuery(""); setFound(null); setProblem(""); };
  const pick = (one) => {
    setThing(one); setTable(0); setShow("table"); setRows(["", ""]); setProblem("");
    api.embedLook(one.uri, deckUri(deckId)).then((got) => { const block = (got.blocks || []).find((b) => b.as === "table"); if (block) setTable(block.total || block.rows?.length || 0); }).catch(() => {});
  };
  const insert = async () => {
    setBusy(true); setProblem("");
    try {
      const part = [];
      if (table && (rows[0] || rows[1])) part.push(`rows=${rows[0] || 1}-${rows[1] || table}`);
      if (table && show !== "table") part.push(`show=${show}`);
      const made = await api.embedMake({ uri: thing.uri, part: part.join(";"), mode, host: deckUri(deckId), title: thing.title || "" });
      await onPick(made.embed);
      close();
    } catch (error) { setProblem(error.message); notify(error.message); }
    finally { setBusy(false); }
  };
  if (!open) return <button type="button" className="btn" disabled={disabled} onClick={() => setOpen(true)}>{w.add}</button>;
  return (
    <div className="panel w-full space-y-2" role="group" aria-label={w.title}>
      <div className="flex items-center justify-between gap-2">
        <h4 className="m-0 text-[13px] font-semibold [overflow-wrap:anywhere]">{thing ? thing.title : w.title}</h4>
        <button type="button" className="btn btn-sm" onClick={close}>{w.cancel}</button>
      </div>
      {!thing && <>
        <Field label={w.search}><input className="field" type="search" value={query} autoFocus onChange={(e) => setQuery(e.target.value)} /></Field>
        {found && found.length === 0 && !problem && <p className="help">{w.none}</p>}
        <ul className="m-0 max-h-64 list-none overflow-y-auto p-0">
          {(found || []).map((x) => <li key={x.uri} className="py-0.5">
            <button type="button" className="btn w-full justify-between" style={{ whiteSpace: "normal", textAlign: "left" }} onClick={() => pick(x)}>
              <span className="[overflow-wrap:anywhere]">{x.title}</span><span className="help">{appOf(x.uri)}{said(x.type_label, lang) && `, ${said(x.type_label, lang).toLowerCase()}`}</span>
            </button>
          </li>)}
        </ul>
      </>}
      {thing && <>
        {table > 0 && <div className="grid gap-2 sm:grid-cols-3">
          <Field label={w.show}><select className="field" value={show} onChange={(e) => setShow(e.target.value)}>{["table", "bars", "line", "area", "pie"].map((k) => <option key={k} value={k}>{w[k]}</option>)}</select></Field>
          <Field label={w.from}><input className="field num" type="number" min="1" max={table} placeholder="1" value={rows[0]} onChange={(e) => setRows([e.target.value, rows[1]])} /></Field>
          <Field label={w.to}><input className="field num" type="number" min="1" max={table} placeholder={String(table)} value={rows[1]} onChange={(e) => setRows([rows[0], e.target.value])} /></Field>
        </div>}
        <Field label={w.follow}><select className="field" value={mode} onChange={(e) => setMode(e.target.value)}><option value="live">{w.live}</option><option value="fixed">{w.fixed}</option></select></Field>
        <button type="button" className="btn btn-primary" disabled={busy} onClick={insert}>{w.insert}</button>
      </>}
      {problem && <p className="help" role="alert" style={{ color: "var(--danger)" }}>{problem}</p>}
    </div>
  );
}
