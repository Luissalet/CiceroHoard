import React, { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { Section } from "./ui.jsx";

// What an assistant proposes to change in a presentation: listed here, kept or discarded one by one.
export const deckUri = (deckId) => `hoard://cicero/deck/${deckId}`;
export const slideOf = (change) => (change?.path?.startsWith("slides/") ? decodeURIComponent(change.path.split("/")[1]) : "");

const WORDS = {
  es: { title: "Cambios propuestos", one: "1 por decidir", many: "{n} por decidir", keep: "Conservar", discard: "Descartar", keepAll: "Conservar todo", discardAll: "Descartar todo", undo: "Deshacer",
    kept: "Conservado", discarded: "Descartado", stale: "Ya no encaja", before: "Antes", after: "Después", see: "Ver la diapositiva", empty: "(vacío)", removed: "Se quita", call: "Acción propuesta", failed: "No se ha podido aplicar." },
  en: { title: "Proposed changes", one: "1 to decide", many: "{n} to decide", keep: "Keep", discard: "Discard", keepAll: "Keep all", discardAll: "Discard all", undo: "Undo",
    kept: "Kept", discarded: "Discarded", stale: "No longer fits", before: "Before", after: "After", see: "See the slide", empty: "(empty)", removed: "Removed", call: "Proposed action", failed: "Could not apply it." },
};

/** The open proposals of a presentation, and the one a `?proposal=` address asks for even when it is already decided. */
export function useProposals(deckId, wanted) {
  const [items, setItems] = useState([]);
  const load = useCallback(async () => {
    try {
      const listed = (await api.proposals(deckUri(deckId))).proposals.map((p) => p.id);
      const ids = wanted && !listed.includes(wanted) ? [wanted, ...listed] : listed;
      const found = await Promise.all(ids.map((id) => api.proposal(id).catch(() => null)));
      // one just decided stays on screen, with its undo; older decided ones only when their address asks for them
      setItems((now) => {
        const open = (p) => p.id === wanted || now.some((q) => q.id === p.id) || p.changes.some((c) => c.status === "pending" || c.status === "stale");
        const next = found.filter((p) => p && open(p));
        const gone = now.filter((p) => !next.some((q) => q.id === p.id));
        return [...next, ...gone];
      });
    } catch { /* without proposals there is nothing to show */ }
  }, [deckId, wanted]);
  useEffect(() => {
    void load();
    const timer = setInterval(() => { if (!document.hidden) void load(); }, 5000);
    window.addEventListener("focus", load);
    return () => { clearInterval(timer); window.removeEventListener("focus", load); };
  }, [load]);
  const act = useCallback(async (pid, verb, body) => {
    const out = await api.proposalAct(pid, verb, body);
    const fresh = await api.proposal(pid);
    setItems((now) => now.map((p) => (p.id === pid ? fresh : p)));
    return out;
  }, []);
  const changes = items.flatMap((p) => p.changes.map((c) => ({ ...c, proposal: p.id })));
  return { items, changes, pending: changes.filter((c) => c.status === "pending"), act, reload: load };
}

function shown(value, w) {
  if (value === null || value === undefined || value === "") return w.empty;
  if (typeof value === "string" || typeof value === "number") return String(value);
  if (Array.isArray(value)) return value.map((item) => (typeof item === "object" ? shown(item, w) : String(item))).join(", ") || w.empty;
  const words = [value.title, value.text, value.items && shown(value.items, w), value.caption, value.blocks && shown(value.blocks, w)].filter(Boolean);
  return words.join(" · ") || JSON.stringify(value).slice(0, 200);
}

export default function ProposalPanel({ deckId, proposals, onSee, onApplied, sectionRef }) {
  const { lang, notify } = useApp();
  const w = WORDS[lang] || WORDS.es;
  const [busy, setBusy] = useState(false);
  if (!proposals.items.some((p) => p.changes.length)) return null;
  const act = async (pid, verb, body) => {
    setBusy(true);
    try {
      const out = await proposals.act(pid, verb, body);
      const wrong = [...(out.failed || []), ...(out.conflicts || [])];
      if (wrong.length) notify(wrong[0].error || w.failed);
      await onApplied();
    } catch (error) { notify(error.message); }
    finally { setBusy(false); }
  };
  const count = proposals.pending.length;
  return (
    <div ref={sectionRef} tabIndex={-1} data-testid="proposals">
      <Section title={w.title} right={count > 0 && <span className="chip chip-amber num">{count === 1 ? w.one : w.many.replace("{n}", count)}</span>}>
        {proposals.items.filter((p) => p.changes.length).map((p) => {
          const open = p.changes.filter((c) => c.status === "pending");
          return (
            <div key={p.id} className="mb-3 last:mb-0">
              <div className="flex flex-wrap items-baseline gap-2">
                <b className="[overflow-wrap:anywhere]">{p.title || p.request}</b>
                <span className="help [overflow-wrap:anywhere]">{[p.agent, p.title ? p.request : ""].filter(Boolean).join(": ")}</span>
              </div>
              <ul className="list-none p-0">
                {p.changes.map((c) => (
                  <li key={c.id} className="border-t py-2" style={{ borderColor: "var(--line)" }}>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold">{c.op === "call" ? w.call : c.label}</span>
                      {c.status !== "pending" && <span className={c.status === "kept" ? "chip chip-ok" : "chip"}>{w[c.status] || c.status}</span>}
                      <span className="ml-auto flex flex-wrap gap-2">
                        {slideOf(c) && c.op !== "insert" && <button type="button" className="btn btn-sm" onClick={() => onSee(c)}>{w.see}</button>}
                        {(c.status === "pending" || c.status === "stale") && <>
                          {c.status === "pending" && <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={() => act(p.id, "decide", { keep: [c.id] })}>{w.keep}</button>}
                          <button type="button" className="btn btn-sm" disabled={busy} onClick={() => act(p.id, "decide", { discard: [c.id] })}>{w.discard}</button>
                        </>}
                        {(c.status === "kept" || c.status === "discarded") && c.undoable && <button type="button" className="btn btn-sm" disabled={busy} onClick={() => act(p.id, "undo", { changes: [c.id] })}>{w.undo}</button>}
                      </span>
                    </div>
                    {c.op === "call" ? <p className="help mt-1">{c.tool}</p> : (
                      <dl className="mt-1 grid gap-x-3 [grid-template-columns:auto_minmax(0,1fr)] [overflow-wrap:anywhere]">
                        {c.op !== "insert" && !c.path.endsWith("/@after") && <><dt className="help">{w.before}</dt><dd className={c.op === "delete" ? "" : "help line-through"}>{shown(c.before, w)}</dd></>}
                        {!c.path.endsWith("/@after") && <><dt className="help">{w.after}</dt><dd>{c.op === "delete" ? w.removed : shown(c.after, w)}</dd></>}
                      </dl>
                    )}
                    {c.reason && <p className="help mt-1">{c.reason}</p>}
                  </li>
                ))}
              </ul>
              {open.length > 1 && <div className="flex flex-wrap gap-2">
                <button type="button" className="btn btn-sm" disabled={busy} onClick={() => act(p.id, "decide", { keep: "all" })}>{w.keepAll}</button>
                <button type="button" className="btn btn-sm" disabled={busy} onClick={() => act(p.id, "decide", { discard: "all" })}>{w.discardAll}</button>
              </div>}
            </div>
          );
        })}
      </Section>
    </div>
  );
}
