import React, { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../../api.js";
import { go, useApp } from "../../App.jsx";
import { useDeck, useDirty } from "../../components/deckContext.js";
import { CopyFamilyAddress, FamilyRouteError, familyAddress, useFamilyArrival } from "../../components/FamilyArrival.jsx";
import { ConfirmButton, Field, Section, useAsync } from "../../components/ui.jsx";
import { formatBytes } from "../../format.js";
import DataPanel from './DataPanel.jsx';
import FamilyLinks, { FamilyLinksOf } from "../../components/FamilyLinks.jsx";
import FamilyRelated from "../../components/FamilyRelated.jsx";

const MAX_BYTES = 20 * 1024 * 1024;
const ACCEPT = ".txt,.md,.markdown,.pdf,.docx,.pptx";

const fromDeck = (deck) => ({
  title: deck.title || "", brief: deck.brief || "", audience: deck.audience || "", tone: deck.tone || "",
  language: deck.language || "es", slide_count: deck.slide_count || 10,
});

function BriefForm() {
  const { t, lang, notify, refresh } = useApp();
  const { deckId, deck, setDeck, run, busy } = useDeck();
  const initialKey = JSON.stringify(fromDeck(deck));
  const initial = useMemo(() => JSON.parse(initialKey), [initialKey]);
  const [form, setForm] = useState(initial);
  useEffect(() => setForm(initial), [initial]);
  const dirty = JSON.stringify(form) !== initialKey;
  useDirty(dirty);
  const set = (key) => (event) => setForm({ ...form, [key]: event.target.value });

  const save = async (event) => {
    event.preventDefault();
    await run(t("busy_saving"), async () => {
      const res = await api.deckUpdate(deckId, { ...form, title: form.title.trim(), slide_count: Number(form.slide_count) || 10 });
      setDeck(res.deck || res);
      notify(t("saved"));
      refresh();
    });
  };

  return (
    <form className="grid gap-3 md:grid-cols-2" onSubmit={save}>
      <div className="md:col-span-2"><Field label={t("deck_title")}><input className="field" data-proposal-path="title" required maxLength={200} value={form.title} onChange={set("title")} /></Field></div>
      <div className="md:col-span-2"><Field label={t("deck_brief")} help={t("deck_brief_help")}><textarea className="field" rows={5} value={form.brief} onChange={set("brief")} /></Field><FamilyLinksOf text={form.brief} label={t("family_links_in_brief")} lang={lang} /></div>
      <Field label={t("deck_audience")}><input className="field" data-proposal-path="audience" value={form.audience} onChange={set("audience")} placeholder={t("deck_audience_ph")} /></Field>
      <Field label={t("deck_tone")}><input className="field" data-proposal-path="tone" value={form.tone} onChange={set("tone")} placeholder={t("deck_tone_ph")} /></Field>
      <Field label={t("deck_language")}>
        <select className="field" data-proposal-path="language" value={form.language} onChange={set("language")}>
          <option value="es">{t("lang_es")}</option>
          <option value="en">{t("lang_en")}</option>
        </select>
      </Field>
      <Field label={t("deck_slide_count")} help={t("deck_slide_count_help")}>
        <input className="field num" data-proposal-path="slide_count" type="number" min={3} max={40} required value={form.slide_count} onChange={set("slide_count")} />
      </Field>
      <div className="flex items-center gap-3 md:col-span-2">
        <button className="btn btn-primary" type="submit" disabled={!!busy || !dirty}>{t("save")}</button>
        {dirty && <span className="help">{t("unsaved")}</span>}
      </div>
    </form>
  );
}

function SourceRow({ source, onShown, focus }) {
  const { t, lang } = useApp();
  const { deckId, run, busy, reload } = useDeck();
  const [text, setText] = useState(null);
  const [manuallyOpen, setManuallyOpen] = useState(false);
  const [closedArrival, setClosedArrival] = useState(null);
  const rowRef = useRef(null);
  const markRef = useRef(null);
  const directed = focus && focus !== closedArrival;
  const hasRange = !!focus && focus.from !== null && focus.to > focus.from && focus.from < source.chars;
  const offset = hasRange ? Math.max(0, focus.from - 1000) : 0;
  const excerpt = useAsync(async () => directed ? { focus, ...await api.source(deckId, source.id, { offset }) } : null,
    [directed, focus, deckId, source.id, offset]);
  const arrived = directed && excerpt.data?.focus === focus ? excerpt.data : null;
  const open = !!arrived || manuallyOpen;
  const phrase = arrived && hasRange ? [...(arrived.text || "")] : null;
  const from = phrase ? focus.from - offset : 0;
  const to = phrase ? Math.min(focus.to - offset, phrase.length) : 0;
  const mark = to > from;
  const shown = arrived ? arrived.text : text;
  useFamilyArrival(mark ? markRef : rowRef, arrived, source.title);
  const toggle = async () => {
    if (open) {
      setClosedArrival(focus);
      setManuallyOpen(false);
      onShown(source.id, false);
      return;
    }
    if (text === null) {
      const res = await run(t("busy_loading"), () => api.source(deckId, source.id));
      if (!res) return;
      setText(res.text ?? "");
    }
    setManuallyOpen(true);
    onShown(source.id, true);
  };
  const remove = async () => {
    const done = await run(t("busy_saving"), async () => { await api.sourceDelete(deckId, source.id); await reload(); return true; });
    return done;
  };
  return (
    <li ref={rowRef} tabIndex={-1} className="py-2" data-source-id={source.id}>
      <div className="font-medium [overflow-wrap:anywhere]">{source.title}</div>
      <div className="help num">{t(`kind_${source.kind}`)}, {t("chars", { n: (source.chars ?? 0).toLocaleString(lang === "en" ? "en-GB" : "es-ES") })}</div>
      <div className="mt-1 flex flex-wrap items-center gap-2">
        <button type="button" className="btn btn-sm" aria-expanded={open} onClick={toggle} disabled={!!busy || (directed && !arrived && excerpt.loading)}>{open ? t("hide_text") : t("show_text")}</button>
        <CopyFamilyAddress kind="source" id={source.id} locator={mark ? `chars:${focus.from}-${to + offset}` : null} />
        <ConfirmButton t={t} disabled={!!busy} label={t("remove")} confirmLabel={t("source_remove_confirm")} onConfirm={remove} />
      </div>
      {directed && !arrived && (excerpt.error
        ? <FamilyRouteError error={excerpt.error} retry={excerpt.reload} />
        : <p className="help mt-2" role="status">{t("loading")}</p>)}
      {open && <FamilyLinks version={`${shown}|${from}-${to}`} lang={lang} className="pre-box mt-2 mono" tabIndex={0} role="region" aria-label={source.title}>
        {mark ? <>{offset > 0 && "… "}{phrase.slice(0, from).join("")}<mark ref={markRef} tabIndex={-1}>{phrase.slice(from, to).join("")}</mark>{phrase.slice(to).join("")}</> : shown}
      </FamilyLinks>}
    </li>
  );
}

function AddSources() {
  const { t, notify } = useApp();
  const { deckId, run, busy, reload } = useDeck();
  const [drag, setDrag] = useState(false);
  const [pasteTitle, setPasteTitle] = useState("");
  const [pasteText, setPasteText] = useState("");

  const upload = async (files) => {
    const list = Array.from(files || []);
    if (!list.length) return;
    await run(t("busy_uploading"), async () => {
      let added = 0;
      for (const file of list) {
        if (file.size > MAX_BYTES) throw new Error(t("file_too_big", { name: file.name, max: formatBytes(MAX_BYTES) }));
        await api.sourceAddFile(deckId, file);
        added += 1;
        await reload();
      }
      notify(t("sources_added", { n: added }));
    });
  };
  const addText = async (event) => {
    event.preventDefault();
    const done = await run(t("busy_saving"), async () => {
      await api.sourceAddText(deckId, { title: pasteTitle.trim() || t("pasted_text"), text: pasteText });
      await reload();
      return true;
    });
    if (done) { setPasteTitle(""); setPasteText(""); notify(t("sources_added", { n: 1 })); }
  };

  return (
    <div className="mt-3 space-y-2">
      <label
        className="dropzone relative flex min-h-[64px] cursor-pointer flex-col justify-center rounded-[5px] border border-dashed px-3 py-2"
        style={{ borderColor: drag ? "var(--hoard-acento)" : "var(--hoard-tinta-off)", background: drag ? "var(--hoard-acento-velo)" : "transparent" }}
        data-hoard-own-drop-files=""
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); if (!busy) upload(e.dataTransfer.files); }}
      >
        <span className="font-medium">{t("drop_files")}</span>
        <span className="help">{t("drop_help")}</span>
        <input type="file" multiple accept={ACCEPT} className="sr-only-live" disabled={!!busy} onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
      </label>
      <details><summary>{t("add_text")}</summary><form className="space-y-2" onSubmit={addText}>
        <Field label={t("source_title")}><input className="field" value={pasteTitle} onChange={(e) => setPasteTitle(e.target.value)} /></Field>
        <Field label={t("source_text")}><textarea className="field" rows={4} required value={pasteText} onChange={(e) => setPasteText(e.target.value)} /></Field>
        <button type="submit" className="btn" disabled={!!busy || !pasteText.trim()}>{t("add_text")}</button>
      </form></details>
    </div>
  );
}

export default function Brief() {
  const { t, lang, notify, refresh } = useApp();
  const { deckId, deck, run, busy, query, confirmDiscard } = useDeck();
  const [shown, setShown] = useState([]);
  const [closedSource, setClosedSource] = useState(null);
  const [relatedCount, setRelatedCount] = useState(0);
  const relatedRef = useRef(null);
  const remove = async () => {
    const done = await run(t("busy_deleting"), async () => { await api.deckDelete(deckId); return true; });
    if (done) { notify(t("deck_deleted")); refresh(); go("decks"); }
  };
  const sources = deck.sources || [];
  const focus = useMemo(() => {
    const int = (key) => {
      const value = query.get(key);
      return /^\d+$/.test(value || "") && Number.isSafeInteger(Number(value)) ? Number(value) : null;
    };
    return query.has("source") ? { id: query.get("source"), from: int("from"), to: int("to"),
      rows: (query.get("rows") || "").split(",").map(Number).filter((row) => Number.isSafeInteger(row) && row > 0) } : null;
  }, [query]);
  const arrivingSource = sources.find((source) => String(source.id) === focus?.id);
  const displayDataset = arrivingSource?.kind === "dataset" && focus.from === null;
  const relatedSource = sources.find((source) => source.id === shown.at(-1))
    || (focus !== closedSource ? arrivingSource : null);
  const onShown = (id, open) => {
    if (String(id) === focus?.id) setClosedSource(open ? null : focus);
    setShown((parents) => open ? [...parents.filter((parent) => parent !== id), id] : parents.filter((parent) => parent !== id));
  };
  const relatedUri = relatedSource ? familyAddress("source", relatedSource.id) : familyAddress("deck", deckId);
  useEffect(() => { setRelatedCount(0); }, [relatedUri]);
  const jumpToRelated = () => {
    relatedRef.current?.focus({ preventScroll: true });
    relatedRef.current?.scrollIntoView({ block: "center" });
  };
  if (focus && !arrivingSource) return <FamilyRouteError back={`#/deck/${deckId}/brief`} />;
  return (
    <div className="dos">
      <div className="min-w-0">
      <Section title={t("deck_brief_section")} right={relatedCount > 0 &&
        <button className="btn-link" type="button" onClick={jumpToRelated}>{t("related_count", { n: relatedCount })}</button>}>
        <BriefForm />
      </Section>
      <Section title={t('data_section')}><DataPanel familySource={displayDataset ? arrivingSource : null} arrival={displayDataset ? focus : null} /></Section>
      <Section title={t("danger_zone")}>
        <p className="help mb-2">{t("deck_delete_help")}</p>
        <ConfirmButton t={t} disabled={!!busy} label={t("deck_delete")} confirmLabel={t("deck_delete_confirm")} onConfirm={() => { if (confirmDiscard()) remove(); }} />
      </Section>
      </div>
      <div className="al-lado min-w-0">
      <Section title={t("sources_section")}>
        {sources.length === 0 ? (
          <p className="help">{t("sources_empty")}</p>
        ) : (
          <ul className="list-none divide-y divide-[var(--hoard-linea-suave)] p-0">{sources.map((s) => <SourceRow key={s.id} source={s} onShown={onShown}
            focus={!displayDataset && s === arrivingSource ? focus : null} />)}</ul>
        )}
        <AddSources />
      </Section>
      <div ref={relatedRef} tabIndex={-1} data-related-for={relatedSource ? "source" : "deck"} className="mb-[72px] min-w-0">
        {relatedSource && <p className="help mb-1 [overflow-wrap:anywhere]">{t("related_about_source", { name: relatedSource.title })}</p>}
        <FamilyRelated uri={relatedUri} title={relatedSource?.title || deck.title} lang={lang} onCount={setRelatedCount} />
      </div>
      </div>
    </div>
  );
}
