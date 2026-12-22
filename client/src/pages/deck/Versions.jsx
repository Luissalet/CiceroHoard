import React, { useEffect, useMemo, useState } from "react";
import { api } from "../../api.js";
import { go, useApp } from "../../App.jsx";
import { useDeck } from "../../components/deckContext.js";
import { refreshProposals } from "../../components/Proposals.jsx";
import SlideFrame from "../../components/SlideFrame.jsx";
import { ConfirmButton, Field, Section, useAsync } from "../../components/ui.jsx";

export const versionWords = {
  es: {
    make: "Hacer una versión", minutes: "Minutos", whole: "La charla entera dura {t}", total: "{n} diapositivas, {t}", over: "{t} de más", title: "Título", audience: "Para quién", same: "El mismo público", create: "Crear versión", creating: "Creando la versión",
    versions: "Versiones", none: "Todavía no hay ninguna.", fresh: "Al día", behind: "{n} cambios por llevar", behindOne: "1 cambio por llevar", waiting: "{n} cambios por decidir", waitingOne: "1 cambio por decidir", own: "{n} diapositivas adaptadas", ownOne: "1 diapositiva adaptada",
    send: "Llevar los cambios", decide: "Decidir", open: "Abrir", original: "Es una versión de", lost: "La presentación original ya no existe.", unfollow: "Dejar de seguirla", unfollowSure: "Dejar de seguirla: se queda como está",
    changed: "Ha cambiado", added: "Es nueva", removed: "Ya no está", theme: "El tema es otro", both: "cambiada también aquí", bring: "Ver los cambios aquí", back: "Llevar lo de aquí a la original", nothing: "No hay nada nuevo que llevar.", bar: "La original ha cambiado", support: "de apoyo",
    fields: { title: "título", subtitle: "subtítulo", notes: "notas", layout: "composición", blocks: "contenido", sources: "fuentes", image_prompt: "imagen" },
    reasons: { opening: "abre", closing: "cierra", divider: "separa partes", in_closing: "sale en el cierre", evidence: "lleva datos", states: "afirma algo", said_key: "la llamas clave", repeats: "repite otra", mood: "ambiente" },
  },
  en: {
    make: "Make a version", minutes: "Minutes", whole: "The whole talk takes {t}", total: "{n} slides, {t}", over: "{t} too long", title: "Title", audience: "For whom", same: "The same people", create: "Create version", creating: "Creating the version",
    versions: "Versions", none: "There are none yet.", fresh: "Up to date", behind: "{n} changes to take", behindOne: "1 change to take", waiting: "{n} changes to decide", waitingOne: "1 change to decide", own: "{n} adapted slides", ownOne: "1 adapted slide",
    send: "Take the changes", decide: "Decide", open: "Open", original: "A version of", lost: "The original presentation no longer exists.", unfollow: "Stop following it", unfollowSure: "Stop following: it stays as it is",
    changed: "Changed", added: "New", removed: "Gone", theme: "The theme is another", both: "changed here too", bring: "See the changes here", back: "Take what is here to the original", nothing: "There is nothing new to take.", bar: "The original has changed", support: "support",
    fields: { title: "title", subtitle: "subtitle", notes: "notes", layout: "layout", blocks: "content", sources: "sources", image_prompt: "image" },
    reasons: { opening: "opens", closing: "closes", divider: "divides parts", in_closing: "is in the closing", evidence: "has data", states: "states something", said_key: "you call it key", repeats: "repeats another", mood: "mood" },
  },
};
const fill = (text, values) => text.replace(/\{(\w+)\}/g, (_, key) => values[key]);
export const span = (seconds) => (seconds < 60 ? `${Math.round(seconds)} s` : `${Math.floor(seconds / 60)} min${Math.round(seconds % 60) ? ` ${Math.round(seconds % 60)} s` : ""}`);
export const countOf = (w, name, n) => (n === 1 ? w[`${name}One`] : fill(w[name], { n }));

function Maker({ onMade }) {
  const { t, lang, notify } = useApp();
  const { deckId, deck, run, busy } = useDeck();
  const w = versionWords[lang] || versionWords.es;
  const [minutes, setMinutes] = useState("");
  const [asked, setAsked] = useState(null);
  const [chosen, setChosen] = useState(null);              // null: what fits in the minutes
  const [title, setTitle] = useState("");
  const [audience, setAudience] = useState("");
  const plan = useAsync(() => api.versions(deckId, asked).then((d) => d.plan), [deckId, asked, deck.updated_at]);
  useEffect(() => {
    if (minutes === "" && plan.data && asked === null) return undefined;
    const value = Number(String(minutes).replace(",", "."));
    const timer = setTimeout(() => { setAsked(value >= .5 && value <= 240 ? value : null); setChosen(null); }, 250);
    return () => clearTimeout(timer);
  }, [minutes]);
  const rows = plan.data?.slides || [];
  const full = plan.data?.full_seconds || 0;
  const kept = useMemo(() => chosen || new Set(rows.filter((r) => r.kept).map((r) => r.slide_id)), [chosen, plan.data]);
  const total = rows.filter((r) => kept.has(r.slide_id)).reduce((sum, r) => sum + r.seconds, 0);
  const longest = Math.max(1, ...rows.map((r) => r.seconds));
  const over = asked ? total - asked * 60 : 0;
  const byId = new Map(deck.slides.map((s) => [s.id, s]));
  const toggle = (id) => { const next = new Set(kept); if (next.has(id)) next.delete(id); else next.add(id); setChosen(next); };
  const create = (event) => {
    event.preventDefault();
    void run(w.creating, async () => {
      const made = await api.versionCreate(deckId, { ...(asked ? { minutes: asked } : {}), slide_ids: rows.filter((r) => kept.has(r.slide_id)).map((r) => r.slide_id), title: title.trim(), audience: audience.trim() });
      notify(made.title);
      onMade();
      go(`deck/${made.deck_id}/slides`);
      return true;
    });
  };
  return (
    <form onSubmit={create}>
      <Section title={w.make}>
        <div className="mb-3 flex flex-wrap items-end gap-3">
          <Field label={w.minutes}><input className="field num" style={{ width: 88 }} inputMode="decimal" value={minutes} placeholder={full ? String(Math.ceil(full / 60)) : ""} onChange={(e) => setMinutes(e.target.value)} /></Field>
          <input type="range" className="h-des mb-1 flex-1" style={{ maxWidth: 320 }} aria-label={w.minutes} min="1" max={Math.max(2, Math.ceil(full / 60))} step={full < 600 ? .5 : 1}
            value={asked || Math.max(2, Math.ceil(full / 60))} onChange={(e) => setMinutes(e.target.value)} />
          <span className="help pb-1.5">{full > 0 && fill(w.whole, { t: span(full) })}</span>
        </div>
        <ol className="elegir" aria-busy={plan.loading || undefined}>
          {rows.map((r) => {
            const inside = kept.has(r.slide_id);
            return (
              <li key={r.slide_id} data-out={inside ? undefined : ""}>
                <label>
                  <input type="checkbox" checked={inside} disabled={!!busy} onChange={() => toggle(r.slide_id)} />
                  {byId.get(r.slide_id) && <SlideFrame inert deckId={deckId} slide={byId.get(r.slide_id)} theme={deck.theme} />}
                  <span className="min-w-0"><b>{r.position}. {r.title || t("untitled")}</b>
                    <small>{[r.support && w.support, ...r.reasons.map((x) => w.reasons[x.split(":")[0]])].filter(Boolean).join(", ")}</small></span>
                  <span className="tiempo"><i style={{ width: `${r.seconds / longest * 100}%` }} /></span>
                  <span className="num h-num">{span(r.seconds)}</span>
                </label>
              </li>
            );
          })}
        </ol>
        <div className="pie-version">
          <b className="num">{fill(w.total, { n: kept.size, t: span(total) })}</b>
          {over > 0 && <span className="chip chip-amber num">{fill(w.over, { t: span(over) })}</span>}
        </div>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <Field label={w.title}><input className="field" maxLength={200} value={title} placeholder={asked ? `${deck.title} (${String(asked).replace(".", deck.language === "en" ? "." : ",")} min)` : deck.title} onChange={(e) => setTitle(e.target.value)} /></Field>
          <Field label={w.audience}><input className="field" maxLength={300} value={audience} placeholder={deck.audience || w.same} onChange={(e) => setAudience(e.target.value)} /></Field>
        </div>
        <button type="submit" className="btn btn-primary mt-3" disabled={!!busy || kept.size === 0}>{w.create}</button>
      </Section>
    </form>
  );
}

/** What is new in the original of this version, and the way to it. */
function Original({ of, onChanged }) {
  const { t, lang, notify } = useApp();
  const { deckId, run, busy, reload } = useDeck();
  const w = versionWords[lang] || versionWords.es;
  const act = (body, done) => run(t("busy_loading"), async () => { const made = await api.versionUpdate(deckId, body); await reload(); onChanged(); await refreshProposals(deckId); done(made); return true; });
  if (of.lost) return <Section title={w.original}><p className="help">{w.lost}</p><button type="button" className="btn" disabled={!!busy} onClick={() => act({ follow: false }, () => {})}>{w.unfollow}</button></Section>;
  const line = (item, word) => <li key={item.slide_id || item.from} className="flex items-baseline gap-2 py-1"><span className="chip">{word}</span>
    <span className="min-w-0 [overflow-wrap:anywhere]">{item.title || t("untitled")}{item.fields?.length > 0 && <span className="help">: {item.fields.map((f) => w.fields[f] || f).join(", ")}{item.both ? ` (${w.both})` : ""}</span>}</span></li>;
  return (
    <Section title={w.original}>
      <p className="mb-2"><a href={`#/deck/${of.deck_id}/slides`}>{of.title}</a></p>
      {of.waiting > 0 && <p>{countOf(w, "waiting", of.waiting)}</p>}
      {!of.waiting && of.behind === 0 && !of.theme_changed && <p className="help">{w.fresh}</p>}
      <ul className="list-none p-0">
        {of.changed.map((c) => line(c, w.changed))}
        {of.new.map((c) => line(c, w.added))}
        {of.gone.map((c) => line(c, w.removed))}
        {of.theme_changed && <li className="py-1">{w.theme}</li>}
      </ul>
      <div className="mt-2 flex flex-wrap gap-2">
        {of.waiting > 0 ? <button type="button" className="btn" onClick={() => go(`deck/${deckId}/slides`)}>{w.decide}</button>
          : (of.behind > 0 || of.theme_changed) && <button type="button" className="btn btn-primary" disabled={!!busy} onClick={() => act({ direction: "from_original" }, (made) => (made.proposal ? go(`deck/${deckId}/slides${of.changed[0] ? `?slide=${encodeURIComponent(of.changed[0].slide_id)}` : ""}`) : notify(w.nothing)))}>{w.bring}</button>}
        {of.own > 0 && <button type="button" className="btn" disabled={!!busy} title={countOf(w, "own", of.own)} onClick={() => act({ direction: "to_original" }, (made) => (made.proposal ? go(`deck/${of.deck_id}/slides`) : notify(w.nothing)))}>{w.back}</button>}
        <ConfirmButton t={t} className="btn" disabled={!!busy} label={w.unfollow} confirmLabel={w.unfollowSure} onConfirm={() => act({ follow: false }, () => {})} />
      </div>
    </Section>
  );
}

export default function Versions() {
  const { t, lang, notify } = useApp();
  const { deckId, deck, run, busy, versions, reloadVersions } = useDeck();
  const w = versionWords[lang] || versionWords.es;
  const items = versions?.versions || [];
  const send = (item) => run(t("busy_loading"), async () => {
    const made = await api.versionUpdate(item.deck_id, { direction: "from_original" });
    reloadVersions();
    if (made.proposal) go(`deck/${item.deck_id}/slides`); else notify(w.nothing);
    return true;
  });
  return (
    <div className="dos">
      <div className="min-w-0">{deck.slides.length > 0 ? <Maker onMade={reloadVersions} /> : <p className="help">{t("slides_empty")}</p>}</div>
      <div className="al-lado min-w-0">
        {versions?.version_of && <Original of={versions.version_of} onChanged={reloadVersions} />}
        <Section title={w.versions}>
          {items.length === 0 && <p className="help">{w.none}</p>}
          <ul className="list-none divide-y divide-[var(--hoard-linea-suave)] p-0">
            {items.map((item) => (
              <li key={item.deck_id} className="py-2" data-hoard-thing={item.uri} data-hoard-type="deck" data-hoard-title={item.title}>
                <a className="font-medium" href={`#/deck/${item.deck_id}/slides`}>{item.title}</a>
                <p className="help num">{fill(w.total, { n: item.slides, t: span(item.seconds) })}{item.audience && `, ${item.audience}`}</p>
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <span className={item.waiting || item.behind ? "chip chip-amber" : "chip chip-ok"}>{item.waiting ? countOf(w, "waiting", item.waiting) : item.behind ? countOf(w, "behind", item.behind) : w.fresh}</span>
                  {item.own > 0 && <span className="help">{countOf(w, "own", item.own)}</span>}
                  <span className="h-crece" />
                  {item.waiting ? <a className="btn btn-sm" href={`#/deck/${item.deck_id}/slides`}>{w.decide}</a>
                    : item.behind > 0 && <button type="button" className="btn btn-sm" disabled={!!busy} onClick={() => send(item)}>{w.send}</button>}
                </div>
              </li>
            ))}
          </ul>
        </Section>
      </div>
    </div>
  );
}
