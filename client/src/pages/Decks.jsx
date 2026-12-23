import React, { useState } from "react";
import { familyAddress } from "../components/FamilyArrival.jsx";
import { Pin } from "lucide-react";
import { api } from "../api.js";
import { go, useApp } from "../App.jsx";
import { Busy, Empty, Field, useAsync } from "../components/ui.jsx";
import { STATUS_CHIP, clock } from "../format.js";
import Cover from "../components/Cover.jsx";
import { versionWords } from "./deck/Versions.jsx";
import FamilyActions from "./deck/FamilyActions.jsx";
import FamilyInbox from "./deck/FamilyInbox.jsx";
import FamilyReceiptForm, { sectionLabels } from "./deck/FamilyReceiptForm.jsx";
import MarkdownImport, { markdownLabels } from "./deck/MarkdownImport.jsx";
import DeckQuickPreview, { quickPreviewLabel } from "./deck/DeckQuickPreview.jsx";
import FamilySearch from "./deck/FamilySearch.jsx";
import SlideSearch from "./deck/SlideSearch.jsx";
import { lastSlide } from "./deck/deckVisit.js";

const foldTitle = value => value.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const filters = { title: "", status: "", pinnedOnly: false };

function readFilters() {
  try {
    return { ...filters, ...JSON.parse(window.sessionStorage.getItem("cicero-deck-filters")) };
  } catch {
    return filters;
  }
}

const EMPTY_FORM = { title: "", brief: "", audience: "", tone: "", language: "", slide_count: 10, theme: "" };

export default function Decks() {
  const { t, notify, lang, refresh } = useApp();
  const [creating, setCreating] = useState(false);
  const [markdownImport, setMarkdownImport] = useState(false);
  const [previewDeckId, setPreviewDeckId] = useState(null);
  const [libraryFilters, setLibraryFilters] = useState(readFilters);
  const libraryText = lang === "en"
    ? { search: "Search by title", status: "Status", all: "All statuses", none: "No presentations match your search.", resume: "Resume last slide",
        delivery: "pending delivery", deliveries: "pending deliveries" }
    : { search: "Buscar por título", status: "Estado", all: "Todos los estados", none: "Ninguna presentación coincide con la búsqueda.", resume: "Retomar última diapositiva",
        delivery: "envío pendiente", deliveries: "envíos pendientes" };
  const pinText = lang === "en"
    ? { pin: "Pin", pinned: "Pinned", filter: "Pinned only", empty: "No pinned presentations.", failed: "Could not update the presentation pin." }
    : { pin: "Fijar", pinned: "Fijada", filter: "Solo fijadas", empty: "No hay presentaciones fijadas.", failed: "No se ha podido cambiar el estado de fijado." };
  const [pinning, setPinning] = useState(null);
  const changeFilter = (key, value) => {
    const next = { ...libraryFilters, [key]: value };
    setLibraryFilters(next);
    try {
      window.sessionStorage.setItem("cicero-deck-filters", JSON.stringify(next));
    } catch {
      // Filtering still works for the current page without browser storage.
    }
  };
  const [duplicating, setDuplicating] = useState(null);
  const duplicateLabel = lang === "en" ? "Duplicate presentation" : "Duplicar presentación";
  const duplicatingLabel = lang === "en" ? "Duplicating…" : "Duplicando…";
  const duplicateError = lang === "en"
    ? "Could not duplicate the presentation. Try again."
    : "No se ha podido duplicar la presentación. Inténtalo de nuevo.";
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [importing, setImporting] = useState(false);
  const [pptx, setPptx] = useState({ file: null, title: "", theme: "" });
  const list = useAsync(() => api.decks(), []);
  const themes = useAsync(() => api.themes(), []);
  const settings = useAsync(() => api.settings().catch(() => null), []);

  const defaultLanguage = settings.data?.default_language || lang;
  const set = (key) => (event) => setForm({ ...form, [key]: event.target.value });

  const create = async (event) => {
    event.preventDefault();
    setBusy(true);
    try {
      const body = { title: form.title.trim(), language: form.language || defaultLanguage, slide_count: Number(form.slide_count) || 10 };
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

  const importPptx = async (event) => {
    event.preventDefault();
    if (!pptx.file) { notify(t("import_pptx_choose")); return; }
    setBusy(true);
    try {
      const res = await api.importPptx(pptx.file, { title: pptx.title.trim(), theme: pptx.theme, language: defaultLanguage });
      notify(t("import_pptx_done", { n: res.imported_slides, c: res.charts, t: res.tables, i: res.images }));
      refresh();
      go(`deck/${res.deck_id}/slides`);
    } catch (e) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const duplicate = async (id) => {
    setDuplicating(id);
    try {
      const response = await fetch(`/api/decks/${encodeURIComponent(id)}/duplicate`, { method: "POST" });
      if (!response.ok) throw new Error(duplicateError);
      const copied = await response.json();
      refresh();
      go(`deck/${copied.id}/${copied.slides.length ? "slides" : "brief"}`);
    } catch {
      notify(duplicateError);
    } finally {
      setDuplicating(null);
    }
  };

  const togglePin = async deck => {
    setPinning(deck.id);
    try {
      await api.deckUpdate(deck.id, { pinned: !deck.pinned });
      list.reload();
    } catch {
      notify(pinText.failed);
    } finally {
      setPinning(null);
    }
  };

  const items = list.data?.items || [];
  const query = foldTitle(libraryFilters.title).trim().split(/\s+/).filter(Boolean);
  const visible = items.filter(deck =>
    (!libraryFilters.status || deck.status === libraryFilters.status) &&
    (!libraryFilters.pinnedOnly || deck.pinned) &&
    query.every(word => foldTitle(deck.title).includes(word))
  );
  const themeItems = themes.data?.items || [];
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-[22px] font-semibold">{t("decks_title")}</h1>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn" aria-expanded={importing} onClick={() => { setImporting((v) => !v); setCreating(false); setMarkdownImport(false); }}>{t("import_pptx")}</button>
          <button type="button" className="btn" aria-expanded={markdownImport}
                  onClick={() => { setMarkdownImport(v => !v); setCreating(false); setImporting(false); }}>
            {(markdownLabels[lang] || markdownLabels.es).title}
          </button>
          <button type="button" className="btn btn-primary" aria-expanded={creating} onClick={() => { setCreating((v) => !v); setImporting(false); setMarkdownImport(false); }}>{t("deck_new")}</button>
        </div>
      </div>
      <p className="help max-w-3xl">{t("decks_intro")}</p>
      <FamilyInbox />
      <FamilyReceiptForm action={sectionLabels} url="/api/decks/family-sections" />
      {markdownImport && <MarkdownImport onClose={() => setMarkdownImport(false)} />}
      {importing && (
        <form className="panel grid gap-3 md:grid-cols-2" onSubmit={importPptx} aria-label={t("import_pptx")}>
          <p className="help md:col-span-2">{t("import_pptx_help")}</p>
          <Field label={t("import_pptx_file")}>
            <input className="field" type="file" required accept=".pptx,application/vnd.openxmlformats-officedocument.presentationml.presentation"
              onChange={(e) => setPptx({ ...pptx, file: e.target.files?.[0] || null })} />
          </Field>
          <Field label={t("import_pptx_title")}><input className="field" maxLength={200} value={pptx.title} onChange={(e) => setPptx({ ...pptx, title: e.target.value })} /></Field>
          <div className="md:col-span-2">
            <Field label={t("deck_theme")}>
              <select className="field" value={pptx.theme} onChange={(e) => setPptx({ ...pptx, theme: e.target.value })}>
                <option value="">{t("theme_default")}</option>
                {(themes.data?.items || []).map((th) => <option key={th.id} value={th.id}>{th.name}</option>)}
              </select>
            </Field>
          </div>
          <div className="flex gap-2 md:col-span-2">
            <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? t("import_pptx_busy") : t("import_pptx_run")}</button>
            <button className="btn" type="button" onClick={() => setImporting(false)}>{t("cancel")}</button>
          </div>
        </form>
      )}
      {creating && (
        <form className="panel grid gap-3 md:grid-cols-2" onSubmit={create}>
          <div className="md:col-span-2"><Field label={t("deck_title")}><input className="field" required maxLength={200} value={form.title} onChange={set("title")} autoFocus /></Field></div>
          <div className="md:col-span-2"><Field label={t("deck_brief")} help={t("deck_brief_help")}><textarea className="field" rows={3} value={form.brief} onChange={set("brief")} /></Field></div>
          <Field label={t("deck_audience")}><input className="field" value={form.audience} onChange={set("audience")} placeholder={t("deck_audience_ph")} /></Field>
          <Field label={t("deck_tone")}><input className="field" value={form.tone} onChange={set("tone")} placeholder={t("deck_tone_ph")} /></Field>
          <Field label={t("deck_language")}>
            <select className="field" value={form.language || defaultLanguage} onChange={set("language")}>
              <option value="es">{t("lang_es")}</option>
              <option value="en">{t("lang_en")}</option>
            </select>
          </Field>
          <Field label={t("deck_slide_count")} help={t("deck_slide_count_help")}>
            <input className="field num" type="number" min={3} max={40} required value={form.slide_count} onChange={set("slide_count")} />
          </Field>
          <div className="md:col-span-2">
            <Field label={t("deck_theme")}>
              <select className="field" value={form.theme} onChange={set("theme")}>
                <option value="">{t("theme_default")}</option>
                {themeItems.map((th) => <option key={th.id} value={th.id}>{th.name}</option>)}
              </select>
            </Field>
          </div>
          <div className="flex gap-2 md:col-span-2">
            <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? t("creating") : t("create")}</button>
            <button className="btn" type="button" onClick={() => setCreating(false)}>{t("cancel")}</button>
          </div>
        </form>
      )}
      {items.length > 0 && <SlideSearch lang={lang} untitled={t('untitled')} decks={items} />}
      {list.data && !list.error && <FamilySearch decks={items} />}
      {list.loading && <Busy label={t("loading")} />}
      {list.error && <Empty>
        <p role="alert">{list.error.code === "network" ? t("network_error") : list.error.message}</p>
        <button type="button" className="btn btn-sm mt-2" onClick={list.reload}>{t("retry")}</button>
      </Empty>}
      {!list.loading && !list.error && items.length === 0 && <Empty>{t("decks_empty")}</Empty>}
      {items.length > 0 && (
        <div className="grid items-end gap-2 sm:grid-cols-[minmax(0,1fr)_auto_auto]" role="search" aria-label={libraryText.search}>
          <Field label={libraryText.search}>
            <input type="search" className="field min-h-11 sm:min-h-0" value={libraryFilters.title}
                   onChange={event => changeFilter("title", event.target.value)} />
          </Field>
          <Field label={libraryText.status}>
            <select className="field min-h-11 sm:min-h-0" value={libraryFilters.status}
                    onChange={event => changeFilter("status", event.target.value)}>
              <option value="">{libraryText.all}</option>
              {Object.keys(STATUS_CHIP).map(status => <option key={status} value={status}>{t(`status_${status}`)}</option>)}
            </select>
          </Field>
          <label className="flex min-h-11 items-center gap-2 text-sm sm:min-h-8">
            <input type="checkbox" checked={libraryFilters.pinnedOnly}
                   onChange={event => changeFilter("pinnedOnly", event.target.checked)} />
            {pinText.filter}
          </label>
        </div>
      )}
      {items.length > 0 && visible.length === 0 && <Empty>
        <p role="status">{libraryFilters.pinnedOnly && !items.some(deck => deck.pinned) ? pinText.empty : libraryText.none}</p>
      </Empty>}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {visible.map((d) => {
          const visited = d.slides > 0 ? lastSlide(d.id) : null;
          const previewOpen = previewDeckId === d.id;
          const original = d.version_of ? items.find((x) => x.id === d.version_of) : null;
          return <article key={d.id} className="card flex min-w-0 flex-col" data-hoard-thing={familyAddress("deck", d.id)} data-hoard-type="deck" data-hoard-title={d.title}>
            <a className="block grow" href={`#/deck/${d.id}/${d.slides > 0 ? "slides" : "brief"}`}>
              <Cover key={d.updated_at} src={`/api/decks/${encodeURIComponent(d.id)}/cover.html?v=${encodeURIComponent(d.updated_at)}`} />
              <div className="flex items-start justify-between gap-2">
                <h2 className="min-w-0 text-[15px] font-semibold [overflow-wrap:anywhere]">{d.title}</h2>
                <span className={STATUS_CHIP[d.status] || "chip"}>{t(`status_${d.status}`)}</span>
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5 text-[12px]">
                <span className="chip num">{t("slides_approved", { a: d.approved ?? 0, n: d.slides ?? 0 })}</span>
                <span className="chip">{d.language === "en" ? t("lang_en") : t("lang_es")}</span>
                {d.theme && <span className="chip">{d.theme}</span>}
              </div>
              <div className="help mt-2 text-right">{t("updated")}: {clock(d.updated_at, lang)}</div>
            </a>
            {original && <p className="mt-1 text-[12px] [overflow-wrap:anywhere]"><span className="help">{(versionWords[lang] || versionWords.es).versionOf}</span> <a href={`#/deck/${original.id}/slides`}>{original.title}</a></p>}
            <div className="mt-2 flex flex-wrap gap-2">
              {d.pending_deliveries > 0 && <a className="btn btn-sm min-h-11 sm:min-h-0" href={`#/deck/${d.id}/review?pending=1`}>
                {d.pending_deliveries} {d.pending_deliveries === 1 ? libraryText.delivery : libraryText.deliveries}
              </a>}
              <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" aria-pressed={d.pinned}
                      aria-label={`${pinText.pin} ${d.title}`} disabled={pinning === d.id || list.loading}
                      onClick={() => togglePin(d)}>
                <Pin aria-hidden="true" size={15} fill={d.pinned ? "currentColor" : "none"} />
                {d.pinned ? pinText.pinned : pinText.pin}
              </button>
              <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" aria-expanded={previewOpen}
                      onClick={() => setPreviewDeckId(previewOpen ? null : d.id)}>
                {quickPreviewLabel(lang)}
              </button>
              {visited && <a className="btn btn-sm min-h-11 sm:min-h-0" href={`#/deck/${d.id}/slides?slide=${encodeURIComponent(visited)}`}>
                {libraryText.resume}
              </a>}
              <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" aria-label={`${duplicateLabel}: ${d.title}`}
                      disabled={duplicating !== null} onClick={() => duplicate(d.id)}>
                {duplicating === d.id ? duplicatingLabel : duplicateLabel}
              </button>
            </div>
            {previewOpen && <DeckQuickPreview deckId={d.id} slideId={visited} lang={lang} />}
            <FamilyActions deckId={d.id} />
          </article>;
        })}
      </div>
    </div>
  );
}
