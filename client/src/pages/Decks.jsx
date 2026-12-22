import * as React from "react";
import { api } from "../api.js";
import { go, useApp } from "../App.jsx";
import Shell from "../components/Shell.jsx";
import { familyAddress } from "../components/FamilyArrival.jsx";
import { Busy, Empty, Field, Ic, Menu, Whole, useAsync } from "../components/ui.jsx";
import { useGestures } from "../components/gestures.js";
import { STATUS_CHIP, clock } from "../format.js";
import { rowsHook } from "../../../cicero_hoard/hoard_link/ui/fast.js";
import FamilyActions from "./deck/FamilyActions.jsx";
import FamilyInbox from "./deck/FamilyInbox.jsx";
import FamilyReceiptForm, { sectionLabels } from "./deck/FamilyReceiptForm.jsx";
import MarkdownImport, { markdownLabels } from "./deck/MarkdownImport.jsx";
import DeckQuickPreview from "./deck/DeckQuickPreview.jsx";
import FamilySearch from "./deck/FamilySearch.jsx";
import SlideSearch from "./deck/SlideSearch.jsx";
import { lastSlide } from "./deck/deckVisit.js";

const { useEffect, useMemo, useState } = React;
const useRows = rowsHook(React);
const foldTitle = value => value.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const filters = { title: "", status: "", pinnedOnly: false, list: false };
const EMPTY_FORM = { title: "", brief: "", audience: "", tone: "", language: "", slide_count: 10, theme: "" };
const WORDS = {
  es: { all: "Todas", pinned: "Fijadas", library: "Biblioteca", bring: "Buscar y traer", slides: "Diapositivas", sources: "Fuentes de la familia", inbox: "Entregas recibidas",
    sections: "Recibir secciones", search: "Buscar por título", board: "Tablero", list: "Lista", view: "Ver como", import: "Traer", none: "Ninguna presentación con «{q}»", clear: "Borrar la búsqueda",
    nothing: "Aquí no hay ninguna", resume: "Retomar por donde iba", open: "Abrir", pin: "Fijar", unpin: "Dejar de fijar", duplicate: "Duplicar", detail: "Ficha", name: "Nombre", state: "Estado",
    approved: "Aprobadas", theme: "Tema", updated: "Cambiada", language: "Idioma", present: "Presentar", delivery: "envío pendiente", deliveries: "envíos pendientes",
    pinError: "No se ha podido cambiar.", duplicateError: "No se ha podido duplicar la presentación. Inténtalo de nuevo.", noslides: "Sin diapositivas", one: "1 diapositiva", many: "{n} diapositivas", ok: "{n} aprobadas", total: "{n} presentaciones", version: "Versión de" },
  en: { all: "All", pinned: "Pinned", library: "Library", bring: "Search and bring", slides: "Slides", sources: "Family sources", inbox: "Received deliveries",
    sections: "Receive sections", search: "Search by title", board: "Board", list: "List", view: "See as", import: "Bring", none: "No presentation with “{q}”", clear: "Clear the search",
    nothing: "There are none here", resume: "Resume where it was left", open: "Open", pin: "Pin", unpin: "Unpin", duplicate: "Duplicate", detail: "Details", name: "Name", state: "State",
    approved: "Approved", theme: "Theme", updated: "Changed", language: "Language", present: "Present", delivery: "pending delivery", deliveries: "pending deliveries",
    pinError: "Could not change it.", duplicateError: "Could not duplicate the presentation. Try again.", noslides: "No slides", one: "1 slide", many: "{n} slides", ok: "{n} approved", total: "{n} presentations", version: "Version of" },
};

function readFilters() {
  try {
    return { ...filters, ...JSON.parse(window.sessionStorage.getItem("cicero-deck-filters")) };
  } catch {
    return filters;
  }
}

function NewDeck({ themes, language, onClose }) {
  const { t, notify, refresh } = useApp();
  const [form, setForm] = useState(EMPTY_FORM);
  const [busy, setBusy] = useState(false);
  const set = (key) => (event) => setForm({ ...form, [key]: event.target.value });
  const create = async (event) => {
    event.preventDefault();
    setBusy(true);
    try {
      const body = { title: form.title.trim(), language: form.language || language, slide_count: Number(form.slide_count) || 10 };
      for (const key of ["brief", "audience", "tone", "theme"]) if (form[key].trim()) body[key] = form[key].trim();
      const deck = await api.deckCreate(body);
      notify(t("deck_created"));
      refresh();
      go(`deck/${deck.id}/brief`);
    } catch (e) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="grid gap-3 md:grid-cols-2" onSubmit={create} aria-label={t("deck_new")}>
      <h2 className="md:col-span-2">{t("deck_new")}</h2>
      <div className="md:col-span-2"><Field label={t("deck_title")}><input className="field" required maxLength={200} value={form.title} onChange={set("title")} autoFocus /></Field></div>
      <div className="md:col-span-2"><Field label={t("deck_brief")} help={t("deck_brief_help")}><textarea className="field" rows={4} value={form.brief} onChange={set("brief")} /></Field></div>
      <Field label={t("deck_audience")}><input className="field" value={form.audience} onChange={set("audience")} placeholder={t("deck_audience_ph")} /></Field>
      <Field label={t("deck_tone")}><input className="field" value={form.tone} onChange={set("tone")} placeholder={t("deck_tone_ph")} /></Field>
      <Field label={t("deck_language")}>
        <select className="field" value={form.language || language} onChange={set("language")}>
          <option value="es">{t("lang_es")}</option>
          <option value="en">{t("lang_en")}</option>
        </select>
      </Field>
      <Field label={t("deck_slide_count")} help={t("deck_slide_count_help")}>
        <input className="field num" type="number" min={3} max={40} required value={form.slide_count} onChange={set("slide_count")} />
      </Field>
      <Field label={t("deck_theme")}>
        <select className="field" value={form.theme} onChange={set("theme")}>
          <option value="">{t("theme_default")}</option>
          {themes.map((th) => <option key={th.id} value={th.id}>{th.name}</option>)}
        </select>
      </Field>
      <div className="flex gap-2 md:col-span-2">
        <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? t("creating") : t("create")}</button>
        <button className="btn" type="button" onClick={onClose}>{t("cancel")}</button>
      </div>
    </form>
  );
}

function ImportPptx({ themes, language, onClose }) {
  const { t, notify, refresh } = useApp();
  const [pptx, setPptx] = useState({ file: null, title: "", theme: "" });
  const [busy, setBusy] = useState(false);
  const bring = async (event) => {
    event.preventDefault();
    if (!pptx.file) { notify(t("import_pptx_choose")); return; }
    setBusy(true);
    try {
      const res = await api.importPptx(pptx.file, { title: pptx.title.trim(), theme: pptx.theme, language });
      notify(t("import_pptx_done", { n: res.imported_slides, c: res.charts, t: res.tables, i: res.images }));
      refresh();
      go(`deck/${res.deck_id}/slides`);
    } catch (e) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="grid gap-3 md:grid-cols-2" onSubmit={bring} aria-label={t("import_pptx")}>
      <h2 className="md:col-span-2">{t("import_pptx")}</h2>
      <p className="help md:col-span-2">{t("import_pptx_help")}</p>
      <Field label={t("import_pptx_file")}>
        <input className="field" type="file" required accept=".pptx,application/vnd.openxmlformats-officedocument.presentationml.presentation"
          onChange={(e) => setPptx({ ...pptx, file: e.target.files?.[0] || null })} />
      </Field>
      <Field label={t("import_pptx_title")}><input className="field" maxLength={200} value={pptx.title} onChange={(e) => setPptx({ ...pptx, title: e.target.value })} /></Field>
      <Field label={t("deck_theme")}>
        <select className="field" value={pptx.theme} onChange={(e) => setPptx({ ...pptx, theme: e.target.value })}>
          <option value="">{t("theme_default")}</option>
          {themes.map((th) => <option key={th.id} value={th.id}>{th.name}</option>)}
        </select>
      </Field>
      <div className="flex gap-2 md:col-span-2">
        <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? t("import_pptx_busy") : t("import_pptx_run")}</button>
        <button className="btn" type="button" onClick={onClose}>{t("cancel")}</button>
      </div>
    </form>
  );
}

const say = (text, values) => text.replace(/\{(\w+)\}/g, (_, key) => values[key]);
const sizeOf = (deck, w) => (deck.slides ? (deck.slides === 1 ? w.one : say(w.many, { n: deck.slides })) : w.noslides);
const thing = (deck) => ({ "data-hoard-thing": familyAddress("deck", deck.id), "data-hoard-type": "deck", "data-hoard-title": deck.title });

function Board({ decks, chosen, onChoose, onOpen, w }) {
  const rows = useRows(decks, { as: "div" });
  return (
    <div className="balda" ref={rows.ref} role="listbox" aria-label={w.library}>
      {rows.before}
      {rows.rows.map((d) => (
        <button key={d.id} type="button" className="pieza" role="option" aria-selected={d.id === chosen} {...thing(d)}
          onClick={() => onChoose(d.id)} onDoubleClick={() => onOpen(d)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); onOpen(d); } }}>
          <span className="slide-frame slide-frame-inert block"><iframe loading="lazy" tabIndex={-1} aria-hidden="true" title="" src={`/api/decks/${encodeURIComponent(d.id)}/cover.html?v=${encodeURIComponent(d.updated_at)}`} /></span>
          <b>{d.title}</b>
          <small>{d.pinned && <Ic d="pin" />}{sizeOf(d, w)}{d.approved > 0 && `, ${say(w.ok, { n: d.approved })}`}</small>
        </button>
      ))}
      {rows.after}
    </div>
  );
}

const COLUMNS = [["title", "name"], ["status", "state"], ["slides", "slides", true], ["approved", "approved", true], ["theme", "theme"], ["updated_at", "updated"]];
function Table({ decks, chosen, onChoose, onOpen, w }) {
  const { t, lang } = useApp();
  const [order, setOrder] = useState({ by: null, down: false });
  const sorted = useMemo(() => {
    if (!order.by) return decks;
    const by = (a, b) => (typeof a[order.by] === "number" ? a[order.by] - b[order.by] : String(a[order.by] ?? "").localeCompare(String(b[order.by] ?? ""), lang));
    return decks.slice().sort((a, b) => (order.down ? -by(a, b) : by(a, b)));
  }, [decks, order, lang]);
  const rows = useRows(sorted, { as: "tr" });
  return (
    <table className="h-tabla">
      <thead><tr>{COLUMNS.map(([key, name, num]) => (
        <th key={key} className={num ? "h-num" : undefined} aria-sort={order.by === key ? (order.down ? "descending" : "ascending") : undefined}>
          <button type="button" onClick={() => setOrder((now) => ({ by: key, down: now.by === key && !now.down }))}>{w[name]}{order.by === key ? (order.down ? " ↓" : " ↑") : ""}</button>
        </th>))}</tr></thead>
      <tbody ref={rows.ref}>
        {rows.before}
        {rows.rows.map((d) => (
          <tr key={d.id} tabIndex={0} aria-selected={d.id === chosen} {...thing(d)} onClick={() => onChoose(d.id)} onDoubleClick={() => onOpen(d)}
            onKeyDown={(e) => {
              if (e.key === "Enter") onOpen(d);
              const next = e.key === "ArrowDown" ? e.currentTarget.nextElementSibling : e.key === "ArrowUp" ? e.currentTarget.previousElementSibling : null;
              if (next?.dataset.hoardThing) { e.preventDefault(); next.focus(); next.click(); }
            }}>
            <td>{d.title}</td><td><span className={STATUS_CHIP[d.status] || "chip"}>{t(`status_${d.status}`)}</span></td><td className="h-num">{d.slides}</td><td className="h-num">{d.approved}</td><td>{d.theme}</td><td>{clock(d.updated_at, lang)}</td>
          </tr>
        ))}
        {rows.after}
      </tbody>
    </table>
  );
}

function Card({ deck, original, w, onPin, onDuplicate, busy }) {
  const { t, lang } = useApp();
  const visited = deck.slides > 0 ? lastSlide(deck.id) : null;
  return <>
    <div className="h-panel-cab">{w.detail}</div>
    <div className="h-rueda">
      <div className="ficha">
        <h2>{deck.title}</h2>
        <DeckQuickPreview key={deck.id} deckId={deck.id} slideId={visited} lang={lang} />
        <div className="acciones">
          <a className="h-btn h-btn-1" href={`#/deck/${deck.id}/${deck.slides > 0 ? "slides" : "brief"}`}>{w.open}</a>
          {visited && <a className="h-btn" href={`#/deck/${deck.id}/slides?slide=${encodeURIComponent(visited)}`}>{w.resume}</a>}
          <button type="button" className="h-btn" aria-pressed={deck.pinned} disabled={busy} onClick={() => onPin(deck)}>{deck.pinned ? w.unpin : w.pin}</button>
          <button type="button" className="h-btn" disabled={busy} onClick={() => onDuplicate(deck.id)}>{w.duplicate}</button>
        </div>
        {deck.pending_deliveries > 0 && <p className="mb-2"><a href={`#/deck/${deck.id}/review?pending=1`}>{deck.pending_deliveries} {deck.pending_deliveries === 1 ? w.delivery : w.deliveries}</a></p>}
        {original && <p className="mb-1 [overflow-wrap:anywhere]"><span className="help">{w.version}</span> <a href={`#/deck/${original.id}/slides`}>{original.title}</a></p>}
        <dl>
          {[[w.state, t(`status_${deck.status}`)], [w.approved, `${deck.approved} / ${deck.slides}`], [w.language, deck.language === "en" ? t("lang_en") : t("lang_es")], [w.theme, deck.theme], [w.updated, clock(deck.updated_at, lang)]]
            .map(([name, value]) => <div key={name} className="h-dato"><dt>{name}</dt><dd>{value}</dd></div>)}
        </dl>
        <Whole key={`family-${deck.id}`}><FamilyActions deckId={deck.id} /></Whole>
      </div>
    </div>
  </>;
}

const TOOLS = ["new", "pptx", "markdown", "slides", "sources", "inbox", "sections"];

export default function Decks({ query }) {
  const { t, notify, lang, refresh } = useApp();
  const w = WORDS[lang] || WORDS.es;
  const tool = TOOLS.includes(query.get("ver")) ? query.get("ver") : "";
  const show = (name) => go(name ? `decks?ver=${name}` : "decks");
  const [view, setView] = useState(null);
  const [shown, setShown] = useState(readFilters);
  const [chosen, setChosen] = useState(null);
  const [busy, setBusy] = useState(false);
  const list = useAsync(() => api.decks(), []);
  const themes = useAsync(() => api.themes(), []);
  const settings = useAsync(() => api.settings().catch(() => null), []);
  const language = settings.data?.default_language || lang;
  useEffect(() => { setView(null); }, [tool]);

  const change = (values) => {
    const next = { ...shown, ...values };
    setShown(next);
    try {
      window.sessionStorage.setItem("cicero-deck-filters", JSON.stringify(next));
    } catch {
      // Filtering still works for the current page without browser storage.
    }
  };
  const open = (deck) => go(`deck/${deck.id}/${deck.slides > 0 ? "slides" : "brief"}`);
  const duplicate = async (id) => {
    setBusy(true);
    try {
      const response = await fetch(`/api/decks/${encodeURIComponent(id)}/duplicate`, { method: "POST" });
      if (!response.ok) throw new Error();
      const copied = await response.json();
      refresh();
      open({ id: copied.id, slides: copied.slides.length });
    } catch {
      notify(w.duplicateError);
    } finally {
      setBusy(false);
    }
  };
  const pin = async (deck) => {
    setBusy(true);
    try {
      await api.deckUpdate(deck.id, { pinned: !deck.pinned });
      list.reload();
    } catch {
      notify(w.pinError);
    } finally {
      setBusy(false);
    }
  };

  const items = list.data?.items || [];
  const words = foldTitle(shown.title).trim().split(/\s+/).filter(Boolean);
  const visible = useMemo(() => (list.data?.items || []).filter((deck) =>
    (!shown.status || deck.status === shown.status) && (!shown.pinnedOnly || deck.pinned) && words.every((word) => foldTitle(deck.title).includes(word))),
  [list.data, shown.status, shown.pinnedOnly, shown.title]);
  const deck = tool ? null : visible.find((d) => d.id === chosen) || visible[0];

  useGestures("decks", {
    actions: [
      { id: "cicero-new", title: { es: "Nueva presentación", en: "New presentation" }, icon: "plus", when: (things) => !things.length, run: () => show("new") },
      { id: "cicero-open", title: { es: WORDS.es.open, en: WORDS.en.open }, icon: "open", when: (things) => things.length === 1 && things[0].app === "cicero" && things[0].kind === "deck", run: ([one]) => go(`deck/${one.id}/slides`) },
      { id: "cicero-present", title: { es: WORDS.es.present, en: WORDS.en.present }, icon: "play", when: (things) => things.length === 1 && things[0].app === "cicero" && things[0].kind === "deck", run: ([one]) => window.open(`/#/presenter/${one.id}`, "_blank", "noopener") },
      { id: "cicero-copy", title: { es: WORDS.es.duplicate, en: WORDS.en.duplicate }, icon: "copy", when: (things) => things.length === 1 && things[0].app === "cicero" && things[0].kind === "deck", run: ([one]) => duplicate(one.id) },
    ],
  });

  const row = (key, label, count, pressed, press) => (
    <button key={key} type="button" className="h-fila" aria-current={pressed ? "true" : undefined} onClick={() => { press(); setView(null); }}>
      <span className="h-crece">{label}</span>{count !== undefined && <small>{count}</small>}
    </button>
  );
  const filter = (values) => () => { change({ status: "", pinnedOnly: false, ...values }); if (tool) show(""); };
  const side = <nav aria-label={w.library}>
    {row("all", w.all, items.length, !tool && !shown.status && !shown.pinnedOnly, filter({}))}
    {row("pinned", w.pinned, items.filter((d) => d.pinned).length, !tool && shown.pinnedOnly, filter({ pinnedOnly: true }))}
    {Object.keys(STATUS_CHIP).map((status) => row(status, t(`status_${status}`), items.filter((d) => d.status === status).length, !tool && shown.status === status, filter({ status })))}
    <div className="grupo">{w.bring}</div>
    {["slides", "sources", "inbox", "sections"].map((name) => row(name, w[name], undefined, tool === name, () => show(name)))}
  </nav>;

  const close = () => show("");
  const body = {
    new: () => <NewDeck themes={themes.data?.items || []} language={language} onClose={close} />,
    pptx: () => <ImportPptx themes={themes.data?.items || []} language={language} onClose={close} />,
    markdown: () => <MarkdownImport onClose={close} />,
    slides: () => <Whole><SlideSearch lang={lang} untitled={t("untitled")} decks={items} /></Whole>,
    sources: () => <Whole><FamilySearch decks={items} /></Whole>,
    inbox: () => <Whole><FamilyInbox /></Whole>,
    sections: () => <Whole><FamilyReceiptForm action={sectionLabels} url="/api/decks/family-sections" /></Whole>,
  }[tool];

  return (
    <Shell side={side} sideLabel={w.library} view={view} onView={setView} inspectorLabel={w.detail}
      inspector={deck ? <Card deck={deck} original={items.find((d) => d.id === deck.version_of)} w={w} onPin={pin} onDuplicate={duplicate} busy={busy} /> : null}
      status={list.data && <span>{say(w.total, { n: visible.length })}</span>}>
      {body ? (
        <div className="h-rueda hoja-ancha">
          {["slides", "sources", "inbox", "sections"].includes(tool) && <h2 className="mb-3">{{ slides: lang === "en" ? "Search inside slides" : "Buscar en diapositivas" }[tool] || w[tool]}</h2>}
          {list.data ? body() : <Busy label={t("loading")} />}
        </div>
      ) : <>
        <div className="h-herr" role="search" aria-label={w.search}>
          <input type="search" className="h-campo" style={{ maxWidth: 320 }} placeholder={w.search} aria-label={w.search} value={shown.title} onChange={(e) => change({ title: e.target.value })} />
          <span className="h-crece" />
          <div className="h-seg no-movil" role="group" aria-label={w.view}>
            <button type="button" aria-pressed={!shown.list} onClick={() => change({ list: false })}>{w.board}</button>
            <button type="button" aria-pressed={shown.list} onClick={() => change({ list: true })}>{w.list}</button>
          </div>
          <Menu label={w.import} text={w.import} icon={null} className="h-btn" items={[
            { label: t("import_pptx"), run: () => show("pptx") },
            { label: (markdownLabels[lang] || markdownLabels.es).title, run: () => show("markdown") },
            { label: w.sections, run: () => show("sections") },
          ]} />
          <button type="button" className="h-btn h-btn-1" onClick={() => show("new")}>{t("deck_new")}</button>
        </div>
        <div className="h-rueda">
          {list.loading && !list.data && <div className="p-4"><Busy label={t("loading")} /></div>}
          {list.error && <Empty>
            <b role="alert">{list.error.code === "network" ? t("network_error") : list.error.message}</b>
            <button type="button" className="h-btn" onClick={list.reload}>{t("retry")}</button>
          </Empty>}
          {list.data && items.length === 0 && <Empty><b>{t("decks_empty")}</b></Empty>}
          {items.length > 0 && visible.length === 0 && <Empty>
            <b role="status">{words.length ? say(w.none, { q: shown.title.trim() }) : w.nothing}</b>
            {words.length > 0 && <button type="button" className="h-btn" onClick={() => change({ title: "" })}>{w.clear}</button>}
          </Empty>}
          {visible.length > 0 && (shown.list
            ? <Table decks={visible} chosen={deck?.id} w={w} onChoose={(id) => { setChosen(id); if (window.innerWidth <= 760) setView("inspector"); }} onOpen={open} />
            : <Board decks={visible} chosen={deck?.id} w={w} onChoose={(id) => { setChosen(id); if (window.innerWidth <= 760) setView("inspector"); }} onOpen={open} />)}
        </div>
      </>}
    </Shell>
  );
}
