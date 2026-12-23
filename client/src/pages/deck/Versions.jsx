import React, { useEffect, useMemo, useState } from "react";
import { api } from "../../api.js";
import { go, useApp } from "../../App.jsx";
import { useDeck } from "../../components/deckContext.js";
import { ConfirmButton, Field, Section, useAsync } from "../../components/ui.jsx";

export const versionWords = {
  es: {
    tab: "Versiones", make: "Hacer una versión", minutes: "Minutos", whole: "La charla entera dura {t}", total: "{n} diapositivas, {t}", over: "{t} de más", title: "Título", audience: "Para quién", same: "El mismo público", create: "Crear versión", creating: "Creando la versión",
    versions: "Versiones", none: "Todavía no hay ninguna.", fresh: "Al día", behind: "{n} cambios por llevar", behindOne: "1 cambio por llevar", waiting: "{n} cambios por decidir", waitingOne: "1 cambio por decidir", own: "{n} diapositivas adaptadas", ownOne: "1 diapositiva adaptada",
    send: "Llevar los cambios", decide: "Decidir", original: "Es una versión de", lost: "La presentación original ya no existe.", unfollow: "Dejar de seguirla", unfollowSure: "Sí, se queda como está",
    changed: "Ha cambiado", added: "Es nueva", removed: "Ya no está", theme: "El tema es otro", both: "cambiada también aquí", bring: "Ver los cambios aquí", back: "Llevar lo de aquí a la original", nothing: "No hay nada nuevo que llevar.", bar: "La original ha cambiado", support: "de apoyo", versionOf: "Versión de",
    fields: { title: "título", subtitle: "subtítulo", notes: "notas", layout: "composición", blocks: "contenido", sources: "fuentes", image_prompt: "imagen" },
    reasons: { opening: "abre", closing: "cierra", divider: "separa partes", in_closing: "sale en el cierre", evidence: "lleva datos", states: "afirma algo", said_key: "la llamas clave", repeats: "repite otra", mood: "ambiente" },
  },
  en: {
    tab: "Versions", make: "Make a version", minutes: "Minutes", whole: "The whole talk takes {t}", total: "{n} slides, {t}", over: "{t} too long", title: "Title", audience: "For whom", same: "The same people", create: "Create version", creating: "Creating the version",
    versions: "Versions", none: "There are none yet.", fresh: "Up to date", behind: "{n} changes to take", behindOne: "1 change to take", waiting: "{n} changes to decide", waitingOne: "1 change to decide", own: "{n} adapted slides", ownOne: "1 adapted slide",
    send: "Take the changes", decide: "Decide", original: "A version of", lost: "The original presentation no longer exists.", unfollow: "Stop following it", unfollowSure: "Yes, it stays as it is",
    changed: "Changed", added: "New", removed: "Gone", theme: "The theme is another", both: "changed here too", bring: "See the changes here", back: "Take what is here to the original", nothing: "There is nothing new to take.", bar: "The original has changed", support: "support", versionOf: "Version of",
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
  // without minutes, a very long talk says what every slide takes
  const plan = useAsync(() => api.versions(deckId, asked ?? 240).then((d) => d.plan), [deckId, asked, deck.updated_at]);
  useEffect(() => {
    const value = Number(String(minutes).replace(",", "."));
    const timer = setTimeout(() => { const next = value >= .5 && value <= 240 ? value : null; setAsked((now) => { if (now !== next) setChosen(null); return next; }); }, 250);
    return () => clearTimeout(timer);
  }, [minutes]);
  const rows = plan.data?.slides || [];
  const full = plan.data?.full_seconds || 0;
  const kept = useMemo(() => chosen || new Set(rows.filter((r) => r.kept).map((r) => r.slide_id)), [chosen, plan.data]);
  const total = rows.filter((r) => kept.has(r.slide_id)).reduce((sum, r) => sum + r.seconds, 0);
  const over = asked ? total - asked * 60 : 0;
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
          <Field label={w.minutes}><input className="field num" style={{ width: 96 }} inputMode="decimal" value={minutes} placeholder={full ? String(Math.ceil(full / 60)) : ""} onChange={(e) => setMinutes(e.target.value)} /></Field>
          <span className="help pb-1.5">{full > 0 && fill(w.whole, { t: span(full) })}</span>
        </div>
        <ol className="m-0 list-none p-0" aria-busy={plan.loading || undefined}>
          {rows.map((r) => (
            <li key={r.slide_id} className="border-t py-1.5" style={{ borderColor: "var(--line)" }}>
              <label className="flex items-start gap-2" style={{ opacity: kept.has(r.slide_id) ? 1 : .6 }}>
                <input type="checkbox" className="mt-1" checked={kept.has(r.slide_id)} disabled={!!busy} onChange={() => toggle(r.slide_id)} />
                <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">{r.position}. {r.title || t("untitled")}
                  <span className="help block">{[r.support && w.support, ...r.reasons.map((x) => w.reasons[x.split(":")[0]])].filter(Boolean).join(", ")}</span></span>
                <span className="num help whitespace-nowrap">{span(r.seconds)}</span>
              </label>
            </li>
          ))}
        </ol>
        <div className="mt-2 flex flex-wrap items-center gap-2">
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

const SHORT = {
  es: { title: "Versión corta de la charla", help: "Se activa desde la consola del orador.", seconds: "Segundos", in: "Entra", out: "Fuera", auto: "Según Cicero", hold: "Siempre dentro", drop: "Siempre fuera", choose: "Diapositiva {n} en la corta", reset: "Volver a la automática", total: "{n} diapositivas, {t} de {full}" },
  en: { title: "Short version of the talk", help: "Switched on from the presenter console.", seconds: "Seconds", in: "In", out: "Out", auto: "As Cicero says", hold: "Always in", drop: "Always out", choose: "Slide {n} in the short version", reset: "Back to the automatic one", total: "{n} slides, {t} of {full}" },
};

/** The same talk with fewer slides, for the day there is less time: the person pins a slide in or keeps it out. */
function ShortVersion() {
  const { t, lang, notify } = useApp();
  const { deckId, deck, run, busy } = useDeck();
  const w = SHORT[lang] || SHORT.es;
  const [view, setView] = useState(null);
  useEffect(() => { let alive = true; api.short(deckId).then((v) => alive && setView(v), (e) => notify(e.message)); return () => { alive = false; }; }, [deckId, deck.updated_at]);
  if (!view) return null;
  const change = (body) => run(t("busy_saving"), async () => { setView(await api.shortSet(deckId, body)); return true; });
  const ids = (name) => view.slides.filter((r) => r[name]).map((r) => r.slide_id);
  const pin = (id, how) => change({ action: "set", hold: [...ids("held").filter((x) => x !== id), ...(how === "hold" ? [id] : [])], drop: [...ids("dropped").filter((x) => x !== id), ...(how === "drop" ? [id] : [])] });
  const seconds = (event) => { const value = Number(event.target.value); if (Number.isInteger(value) && value >= 20 && value <= 14400 && value !== view.seconds) void change({ action: "set", seconds: value }); else event.target.value = view.seconds; };
  return (
    <Section title={w.title} right={!view.automatic && <button type="button" className="btn btn-sm" disabled={!!busy} onClick={() => change({ action: "reset" })}>{w.reset}</button>}>
      <div className="mb-2 flex flex-wrap items-end gap-3">
        <Field label={w.seconds}><input key={view.seconds} className="field num" style={{ width: 96 }} type="number" min="20" max="14400" defaultValue={view.seconds} disabled={!!busy} onBlur={seconds} onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} /></Field>
        <b className="num pb-1.5">{fill(w.total, { n: ids("kept").length, t: span(view.short_seconds), full: span(view.full_seconds) })}</b>
      </div>
      <p className="help">{w.help}</p>
      <ol className="m-0 list-none p-0">
        {view.slides.map((r) => (
          <li key={r.slide_id} className="flex flex-wrap items-center gap-2 border-t py-1.5" style={{ borderColor: "var(--line)" }}>
            <span className={r.kept ? "chip chip-ok" : "chip"}>{r.kept ? w.in : w.out}</span>
            <span className="min-w-0 flex-1 [overflow-wrap:anywhere]" style={{ opacity: r.kept ? 1 : .6 }}>{r.position}. {r.title || t("untitled")}</span>
            <span className="num help whitespace-nowrap">{span(r.seconds)}</span>
            <select className="field" style={{ width: 170 }} aria-label={fill(w.choose, { n: r.position })} disabled={!!busy} value={r.held ? "hold" : r.dropped ? "drop" : "auto"} onChange={(e) => pin(r.slide_id, e.target.value)}>
              <option value="auto">{w.auto}</option><option value="hold">{w.hold}</option><option value="drop">{w.drop}</option>
            </select>
          </li>
        ))}
      </ol>
    </Section>
  );
}

/** What is new in the original of this version, and the way to it. */
function Original({ of, onChanged }) {
  const { t, lang, notify } = useApp();
  const { deckId, run, busy, reload, proposals } = useDeck();
  const w = versionWords[lang] || versionWords.es;
  const act = (body, done) => run(t("loading"), async () => { const made = await api.versionUpdate(deckId, body); await reload(); onChanged(); await proposals.reload(); done(made); return true; });
  if (of.lost) return <Section title={w.original}><p className="help mb-2">{w.lost}</p><button type="button" className="btn" disabled={!!busy} onClick={() => act({ follow: false }, () => {})}>{w.unfollow}</button></Section>;
  const line = (item, word) => <li key={item.slide_id || item.from} className="flex items-baseline gap-2 py-1"><span className="chip">{word}</span>
    <span className="min-w-0 [overflow-wrap:anywhere]">{item.title || t("untitled")}{item.fields?.length > 0 && <span className="help">: {item.fields.map((f) => w.fields[f] || f).join(", ")}{item.both ? ` (${w.both})` : ""}</span>}</span></li>;
  return (
    <Section title={w.original}>
      <p className="mb-2"><a href={`#/deck/${of.deck_id}/slides`}>{of.title}</a></p>
      {of.waiting > 0 && <p>{countOf(w, "waiting", of.waiting)}</p>}
      {!of.waiting && of.behind === 0 && !of.theme_changed && <p className="help">{w.fresh}</p>}
      <ul className="m-0 list-none p-0">
        {of.changed.map((c) => line(c, w.changed))}
        {of.new.map((c) => line(c, w.added))}
        {of.gone.map((c) => line(c, w.removed))}
        {of.theme_changed && <li className="py-1">{w.theme}</li>}
      </ul>
      <div className="mt-2 flex flex-wrap gap-2">
        {of.waiting > 0 ? <button type="button" className="btn" onClick={() => go(`deck/${deckId}/slides`)}>{w.decide}</button>
          : (of.behind > 0 || of.theme_changed) && <button type="button" className="btn btn-primary" disabled={!!busy} onClick={() => act({ direction: "from_original" }, (made) => (made.proposal ? go(`deck/${deckId}/slides?proposal=${made.proposal.id}`) : notify(w.nothing)))}>{w.bring}</button>}
        {of.own > 0 && <button type="button" className="btn" disabled={!!busy} title={countOf(w, "own", of.own)} onClick={() => act({ direction: "to_original" }, (made) => (made.proposal ? go(`deck/${of.deck_id}/slides?proposal=${made.proposal.id}`) : notify(w.nothing)))}>{w.back}</button>}
        <ConfirmButton t={t} className="btn" disabled={!!busy} label={w.unfollow} confirmLabel={w.unfollowSure} onConfirm={() => act({ follow: false }, () => {})} />
      </div>
    </Section>
  );
}

export default function Versions() {
  const { t, lang, notify } = useApp();
  const { deck, run, busy, versions, reloadVersions } = useDeck();
  const w = versionWords[lang] || versionWords.es;
  const items = versions?.versions || [];
  const send = (item) => run(t("loading"), async () => {
    const made = await api.versionUpdate(item.deck_id, { direction: "from_original" });
    reloadVersions();
    if (made.proposal) go(`deck/${item.deck_id}/slides?proposal=${made.proposal.id}`); else notify(w.nothing);
    return true;
  });
  return (
    <div className="max-w-4xl space-y-4">
      {versions?.version_of && <Original of={versions.version_of} onChanged={reloadVersions} />}
      <Section title={w.versions}>
        {items.length === 0 && <p className="help">{w.none}</p>}
        <ul className="m-0 list-none p-0">
          {items.map((item) => (
            <li key={item.deck_id} className="py-2" data-hoard-thing={item.uri || `hoard://cicero/deck/${item.deck_id}`} data-hoard-type="deck" data-hoard-title={item.title}>
              <a className="font-semibold [overflow-wrap:anywhere]" href={`#/deck/${item.deck_id}/slides`}>{item.title}</a>
              <p className="help num">{fill(w.total, { n: item.slides, t: span(item.seconds) })}{item.audience && `, ${item.audience}`}</p>
              <div className="mt-1 flex flex-wrap items-center gap-2">
                <span className={item.waiting || item.behind ? "chip chip-amber" : "chip chip-ok"}>{item.waiting ? countOf(w, "waiting", item.waiting) : item.behind ? countOf(w, "behind", item.behind) : w.fresh}</span>
                {item.own > 0 && <span className="help">{countOf(w, "own", item.own)}</span>}
                <span className="ml-auto" />
                {item.waiting ? <a className="btn btn-sm" href={`#/deck/${item.deck_id}/slides`}>{w.decide}</a>
                  : item.behind > 0 && <button type="button" className="btn btn-sm" disabled={!!busy} onClick={() => send(item)}>{w.send}</button>}
              </div>
            </li>
          ))}
        </ul>
      </Section>
      {deck.slides.length > 0 ? <><Maker onMade={reloadVersions} /><ShortVersion /></> : <p className="help">{t("slides_empty")}</p>}
    </div>
  );
}
