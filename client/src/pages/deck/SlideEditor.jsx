import React, { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "../../api.js";
import { useApp } from "../../App.jsx";
import { useDeck, useDirty } from "../../components/deckContext.js";
import { ConfirmButton, Field, Section } from "../../components/ui.jsx";
import { BLOCK_TYPES, LAYOUTS, clock } from "../../format.js";
import BlockEditor from "./BlockEditor.jsx";
import FamilyLinks, { FamilyLinksOf } from "../../components/FamilyLinks.jsx";
import SlideFrame from "../../components/SlideFrame.jsx";
import { blockToApi, blockToDraft, duplicateSlideBody, newBlock } from "./blocks.js";
import {Play,Eye} from 'lucide-react';
import DataPanel from './DataPanel.jsx';
import LinkedData from './LinkedData.jsx';
import FamilyReceiptForm, { appendSectionLabels } from './FamilyReceiptForm.jsx';
import SlideEvidence from './SlideEvidence.jsx';
import { rememberSlide } from './deckVisit.js';
import SlideCanvas from './SlideCanvas.jsx';
import { tidy } from './fields.js';
import { useDraft } from './useDraft.js';
import { forget, keep, land, rebase, takeKept } from './kept.js';
import { Redo2, Undo2 } from 'lucide-react';
import EmbedPicker, { EmbedLine } from '../../components/Embeds.jsx';

const SlideFamilySends = React.lazy(() => import('./SlideFamilySends.jsx'));
const FamilyFigure = React.lazy(() => import('./FamilyFigure.jsx'));
const ChartReviewOrigin = React.lazy(() => import('./ChartReviewOrigin.jsx'));

const toDraft = (slide) => ({
  layout: slide.layout || "bullets",
  title: slide.title || "",
  subtitle: slide.subtitle || "",
  notes: slide.notes || "",
  image_prompt: slide.image_prompt || "",
  blocks: (slide.blocks || []).map(blockToDraft),
  sources:[...(slide.sources||[])],
});

function Revisions({ slide }) {
  const { t, lang } = useApp();
  const { deck, deckId, run, busy, reload } = useDeck();
  const [items, setItems] = useState(null);
  const [comparison, setComparison] = useState(null);
  const labels = lang === "en"
    ? { compare: "Compare", section: "Revision comparison", visuals: "Visual sources", current: "Current saved slide", failed: "Could not load the comparison." }
    : { compare: "Comparar", section: "Comparación de revisiones", visuals: "Procedencia de los visuales", current: "Diapositiva guardada actual", failed: "No se ha podido cargar la comparación." };
  const compare = async revision => {
    if (comparison?.before.revision === revision) {
      setComparison(null);
      return;
    }
    const result = await run(t("busy_loading"), async () => {
      const base = `/api/decks/${encodeURIComponent(deckId)}/slides/${encodeURIComponent(slide.id)}`;
      const response = await fetch(`${base}/revisions/${revision}/compare`);
      if (!response.ok) throw new Error(labels.failed);
      return response.json();
    });
    if (result) setComparison(result);
  };
  const load = async () => {
    const res = await run(t("busy_loading"), () => api.slideRevisions(deckId, slide.id));
    if (res) setItems((res.items || []).slice().sort((a, b) => b.revision - a.revision));
  };
  const revert = async (revision) => {
    await run(t("busy_saving"), async () => { await api.slideRevert(deckId, slide.id, revision); await reload(); return true; });
  };
  return (
    <details onToggle={(e) => { if (e.currentTarget.open && items === null) load(); }}>
      <summary className="cursor-pointer text-[13px] font-semibold">{t("revisions")}</summary>
      <div className="mt-2">
        {items === null && <p className="help">{t("loading")}</p>}
        {items && items.length === 0 && <p className="help">{t("revisions_empty")}</p>}
        <ul className="space-y-1.5">
          {(items || []).map((r) => (
            <li key={r.revision} className="flex flex-wrap items-center gap-2 text-[12px]">
              <span className="chip num">{t("revision_n", { n: r.revision })}</span>
              <span>{t(`reason_${r.reason}`)}</span>
              <span className="help">{clock(r.created_at, lang)}</span>
              <span className="ml-auto flex flex-wrap gap-2">
                {r.revision === slide.revision ? (
                  <span className="chip chip-ok">{t("revision_current")}</span>
                ) : (
                  <>
                    <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={!!busy}
                            aria-label={`${labels.compare} ${t("revision_n", { n: r.revision })}`}
                            aria-pressed={comparison?.before.revision === r.revision}
                            onClick={() => compare(r.revision)}>{labels.compare}</button>
                    <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={!!busy}
                            onClick={() => revert(r.revision)}
                            aria-label={t("revision_restore_n", { n: r.revision })}>{t("revision_restore")}</button>
                  </>
                )}
              </span>
            </li>
          ))}
        </ul>
        {comparison && <section className="mt-4 grid gap-3 md:grid-cols-2" aria-label={labels.section}>
          {[comparison.before, comparison.current].map((version, index) => {
            const title = index === 0 ? t("revision_n", { n: version.revision }) : labels.current;
            return (
              <div key={version.revision} className="min-w-0 space-y-2">
                <h3 className="font-semibold">{title}</h3>
                <SlideFrame key={version.preview_url} deckId={deckId} slide={version} theme={deck.theme}
                            title={title} src={version.preview_url} />
                <FamilyLinks className="help whitespace-pre-wrap [overflow-wrap:anywhere]" lang={lang}>
                  {version.notes || t("notes_empty")}
                </FamilyLinks>
                {version.family_figures?.length > 0 && <ul aria-label={labels.visuals} className="space-y-1">
                  {version.family_figures.map(({ block_id, asset: { file } }) => {
                    const address = file.locator ? file.uri.split('#')[0] + '#' + encodeURIComponent(file.locator) : file.uri;
                    return <li key={block_id} className="help [overflow-wrap:anywhere]">
                      <FamilyLinks className="help" lang={lang}>{address}</FamilyLinks>
                      <span title={file.revision}>{file.revision}</span>
                    </li>;
                  })}
                </ul>}
              </div>
            );
          })}
        </section>}
      </div>
    </details>
  );
}

const CANVAS_WORDS = {
  es: { press: "Pulsa cualquier texto de la diapositiva para escribirlo ahí.", free: "Colocar a mano", smaller: "Texto más pequeño", larger: "Texto más grande", auto: "Ajustar el tamaño solo",
    up: "Subir", down: "Bajar", remove: "Quitar bloque", fields: "Sus campos", label: "Diapositiva, para escribir en ella" },
  en: { press: "Press any text on the slide to write it there.", free: "Place by hand", smaller: "Smaller text", larger: "Larger text", auto: "Fit the size by itself",
    up: "Move up", down: "Move down", remove: "Take out the block", fields: "Its fields", label: "Slide, to write on it" },
};

export default function SlideEditor({ slide, stage, onDeleted, onDuplicated }) {
  const { t, lang, notify } = useApp();
  const { deckId, deck, reload, run, busy, noteGenerator, query } = useDeck();
  const cw = CANVAS_WORDS[lang] || CANVAS_WORDS.es;
  const canvas = useRef(null);
  const [chosen, setChosen] = useState(null);
  const initialKey = JSON.stringify(toDraft(slide));
  const initial = useMemo(() => JSON.parse(initialKey), [initialKey]);
  const { draft, setDraft, reset, undo, redo, canUndo, canRedo } = useDraft(initial);
  const titleField = useRef(null);
  const blockEditors = useRef([]);
  const [feedback, setFeedback] = useState("");
  const [chartReceipts, setChartReceipts] = useState(0);
  const reviewSlideId = query?.get('chart_review');
  const onChartArchive = () => setChartReceipts(current => current + 1);
  const [blockType, setBlockType] = useState("bullets");
  const [variants,setVariants]=useState(null);
  useEffect(() => reset(initial), [initial, reset]);
  useEffect(() => rememberSlide(deckId, slide.id), [deckId, slide.id]);
  const dirty = JSON.stringify(tidy(draft)) !== initialKey;
  // Leaving the slide keeps what was written: asked by whoever moves (save), or on the way out by any other door.
  const written = useRef("");
  const out = useRef(null);
  useDirty(dirty, () => out.current.save());
  useEffect(() => () => { out.current.go(); }, []);
  // What could not be saved the last time comes back over what the slide has now, still to be saved.
  const [cameBack, setCameBack] = useState(false);
  useEffect(() => {
    const bring = () => {
      const entries = takeKept(deckId, slide.id);
      for (const entry of entries) setDraft((now) => rebase(entry, now));
      if (entries.length) setCameBack(true);
    };
    bring();
    window.addEventListener("cicero:kept", bring);
    return () => window.removeEventListener("cicero:kept", bring);
  }, [deckId, slide.id, setDraft]);
  useEffect(() => {
    const context = event => {
      if (event.detail.deckId === deckId) event.detail.slideEditor = {
        slide_id: slide.id, saved_revision: slide.revision, unsaved_changes: dirty,
        ...(dirty ? { draft: tidy(draft) } : {}),
      };
    };
    window.addEventListener('cicero:context-request', context);
    return () => window.removeEventListener('cicero:context-request', context);
  }, [deckId, slide.id, slide.revision, dirty, draft]);
  const off = !!busy;
  const approved = slide.status === "approved";
  const hasImage = draft.layout === "image_text" || draft.blocks.some((b) => b.type === "image");
  const set = (key) => (event) => setDraft({ ...draft, [key]: event.target.value });

  const setBlock = (i, block) => setDraft(current => ({ ...current, blocks: current.blocks.map((b, n) => (n === i ? block : b)) }));
  const moveBlock = (i, d) => {
    const j = i + d;
    if (!draft.blocks[j]) return;
    const blocks = draft.blocks.slice();
    [blocks[i], blocks[j]] = [blocks[j], blocks[i]];
    setDraft({ ...draft, blocks });
    if (chosen === i) setChosen(j);
  };
  const block = chosen !== null ? draft.blocks[chosen] : null;
  const removeBlock = (i) => { setDraft(current => ({ ...current, blocks: current.blocks.filter((_, n) => n !== i) })); setChosen(null); };
  const size = (by) => setBlock(chosen, { ...block, font_size: by === 0 ? undefined : Math.min(96, Math.max(14, (block.font_size || 28) + by)) });
  const placeByHand = () => {
    const frames = canvas.current.frames();
    setDraft((d) => ({ ...d, layout: "freeform", blocks: d.blocks.map((b, i) => ({ ...b, frame: frames[i] })) }));
    if (chosen === null && draft.blocks.length) setChosen(0);
  };
  const showFields = () => { const node = blockEditors.current[chosen]; node?.scrollIntoView({ block: "center" }); node?.focus({ preventScroll: true }); };

  const patchBody = () => {
    const patch = {}, own = tidy(draft);
    for (const key of Object.keys(initial)) {
      if (JSON.stringify(own[key]) !== JSON.stringify(initial[key])) {
        patch[key] = key === 'blocks' ? own.blocks.map((b, i) => blockToApi(b, t, i + 1)) : own[key];
      }
    }
    // Notes-only saves do not resend stale visuals from a live data feed.
    if (['blocks', 'sources', 'layout', 'title'].some(key => key in patch)) patch.expected_revision = slide.revision;
    return patch;
  };
  const saveDraft = async () => {
    const key = JSON.stringify(tidy(draft));
    try {
      const saved = await api.slideUpdate(deckId, slide.id, patchBody());
      written.current = key;
      return saved;
    } catch (error) {
      if (error.code === "conflict") {
        keep(deckId, slide.id, initial, tidy(draft));
        written.current = key;
        await reload();
        throw new Error(t("slide_changed_elsewhere"));
      }
      const made = await rescue(error);
      if (!made) throw error;
      written.current = key;
      await reload();
      onDuplicated(made.id);
      throw new Error(t("slide_deleted_elsewhere"));
    }
  };
  // The slide was deleted in another window: what was written goes to a new one, at the end.
  const rescue = async (error) => {
    if (error.status !== 404) return null;
    try {
      const { after_id: gone, ...body } = duplicateSlideBody(slide.id, tidy(draft), t);
      const made = await api.slideAdd(deckId, body);
      return made.slide || made;
    } catch { return null; }
  };
  const saveInner = async () => { await saveDraft(); await reload(); };

  const prepareSections = body => ({
    ...body,
    request_id: body.request_id && body.request_id + ':append:' + slide.id,
    payload: { ...body.payload, target: { uri: 'hoard://cicero/deck/' + deckId }, after_slide_id: slide.id },
  });

  const openReceivedSection = event => {
    if (!dirty || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const destination = event.currentTarget.hash;
    event.preventDefault();
    void run(t("busy_saving"), async () => {
      await saveDraft();
      await reload();
      window.location.hash = destination;
    });
  };

  const citePassage = (passage, copy) => run(copy.citing, async () => {
    let saved = slide;
    let cited = false;
    try {
      if (dirty) saved = await saveDraft();
      const url = '/api/decks/' + encodeURIComponent(deckId) + '/slides/' + encodeURIComponent(slide.id) + '/family-citations';
      const response = await fetch(url, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...passage, expected_revision: saved.revision }),
      });
      if (!response.ok) throw new Error(copy.citeError);
      cited = true;
    } finally {
      if (cited || saved !== slide) await reload();
    }
    notify(copy.cited);
    return true;
  });

  const save = () => run(t("busy_saving"), async () => { await saveInner(); notify(t("saved")); return true; });
  out.current = {
    save,
    go: () => {
      if (!dirty || written.current === JSON.stringify(tidy(draft))) return;
      const id = keep(deckId, slide.id, initial, tidy(draft), { saving: true });
      const failed = async (error) => {
        const made = await rescue(error);
        if (made) forget(id); else land(id);
        if (made) await reload();
        notify(made ? t("slide_deleted_elsewhere") : error.code === "conflict" ? t("slide_kept_conflict") : `${t("slide_kept")} ${error.code === "network" ? t("network_error") : error.message}`);
      };
      let body;
      try { body = patchBody(); } catch (error) { void failed(error); return; }
      api.slideUpdate(deckId, slide.id, body).then(() => { forget(id); notify(t("saved")); return reload(); }, failed);
    },
  };
  const duplicate = async () => {
    const created = await run(t("busy_adding"), async () => {
      const res = await api.slideAdd(deckId, duplicateSlideBody(slide.id, tidy(draft), t));
      await reload();
      return res.slide || res;
    });
    if (created?.id) {
      onDuplicated(created.id);
      notify(t("slide_duplicated"));
    }
  };
  const approve = () => run(t("busy_saving"), async () => {
    await (approved ? api.slideUnapprove(deckId, slide.id) : api.slideApprove(deckId, slide.id));
    await reload();
    return true;
  });
  const regenerate = () => run(t("busy_regenerate"), async () => {
    const res = await api.slideRegenerate(deckId, slide.id, feedback.trim());
    await reload();
    noteGenerator(res, t("what_slide"), deck.model_used);
    setFeedback("");
    return true;
  });
  const generateImage = () => run(t("busy_image"), async () => {
    if (dirty) await saveInner();
    await api.slideImage(deckId, slide.id, draft.image_prompt.trim());
    await reload();
    notify(t("image_generated"));
    return true;
  });
  const remove = async () => {
    const done = await run(t("busy_deleting"), async () => { await api.slideDelete(deckId, slide.id); written.current = JSON.stringify(tidy(draft)); await reload(); return true; });
    if (done) onDeleted();
  };

  // A thing of another app: a new block, the same block brought again, or the block cut loose from it.
  const embed = (thing, blockId = "") => run(t("busy_saving"), async () => {
    if (dirty) await saveDraft();
    await api.slideEmbed(deckId, slide.id, { embed: thing, block_id: blockId });
    await reload();
    return true;
  });
  const bringAgain = (b) => run(t("busy_saving"), async () => {
    if (dirty) await saveDraft();
    const made = await api.embedMake({ uri: b.embed.uri, part: b.embed.part || "", mode: b.embed.mode || "live", host: `hoard://cicero/deck/${deckId}`, title: b.embed.title || "" });
    await api.slideEmbed(deckId, slide.id, { embed: made.embed, block_id: b.id });
    await reload();
    return true;
  });

  // Ctrl Z and Ctrl Y (or Ctrl Shift Z). A field being typed in keeps its own.
  const history = (event) => {
    const key = event.key.toLowerCase();
    if (!(event.ctrlKey || event.metaKey) || (key !== "z" && key !== "y")) return false;
    event.preventDefault();
    if (key === "y" || event.shiftKey) redo(); else undo();
    setChosen(null);
    return true;
  };
  const typed = useRef(history);
  typed.current = history;
  useEffect(() => {
    const press = (event) => { if (!event.defaultPrevented && !event.target.closest?.("input, textarea, select, [contenteditable]")) typed.current(event); };
    window.addEventListener("keydown", press);
    return () => window.removeEventListener("keydown", press);
  }, []);
  const undoWords = lang === "en" ? ["Undo", "Redo"] : ["Deshacer", "Rehacer"];
  // Keys while something of the slide is chosen and nothing is being typed.
  const keys = (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") { event.preventDefault(); if (dirty) void save(); return; }
    if (history(event)) return;
    if (event.key === "Delete" && chosen !== null) { event.preventDefault(); removeBlock(chosen); }
    else if (event.key === "Escape") setChosen(null);
  };
  const onCanvas = !!stage && !deck.template;
  const sheet = onCanvas && createPortal(<div className="space-y-2">
    <SlideCanvas deckId={deckId} slideId={slide.id} draft={draft} chosen={chosen} handle={canvas} onChoose={(at) => setChosen(at)} onDraft={setDraft} onKey={keys} label={cw.label} />
    <div className="flex flex-wrap items-center gap-2" role="toolbar" aria-label={block ? t(`block_${block.type}`) : cw.label}>
      {block ? <>
        <span className="text-[12px] font-semibold">{t(`block_${block.type}`)} {chosen + 1}</span>
        {!["image", "video", "audio", "scene3d", "poll"].includes(block.type) && <>
          <button type="button" className="btn btn-sm" title={cw.smaller} aria-label={cw.smaller} disabled={off} onClick={() => size(-2)}>A−</button>
          <button type="button" className="btn btn-sm" title={cw.larger} aria-label={cw.larger} disabled={off} onClick={() => size(2)}>A+</button>
          {block.font_size && <button type="button" className="btn btn-sm" title={cw.auto} disabled={off} onClick={() => size(0)}>{block.font_size} px</button>}
        </>}
        {draft.blocks.length > 1 && draft.layout !== "freeform" && <>
          <button type="button" className="btn btn-sm" title={cw.up} aria-label={cw.up} disabled={off || chosen === 0} onClick={() => moveBlock(chosen, -1)}>↑</button>
          <button type="button" className="btn btn-sm" title={cw.down} aria-label={cw.down} disabled={off || chosen === draft.blocks.length - 1} onClick={() => moveBlock(chosen, 1)}>↓</button>
        </>}
        <button type="button" className="btn btn-sm" disabled={off} onClick={showFields}>{cw.fields}</button>
        <button type="button" className="btn btn-sm" disabled={off} onClick={() => removeBlock(chosen)}>{cw.remove}</button>
      </> : <span className="help">{cw.press}</span>}
      <span className="ml-auto flex flex-wrap gap-2">
        {draft.layout !== "freeform" && draft.blocks.length > 0 && <button type="button" className="btn btn-sm" disabled={off} onClick={placeByHand}>{cw.free}</button>}
        {dirty && <>
          <button type="button" className="btn btn-sm btn-primary" disabled={off} onClick={save}>{t("save")}</button>
          <button type="button" className="btn btn-sm" disabled={off} onClick={() => { setDraft(initial); setChosen(null); }}>{t("discard")}</button>
        </>}
      </span>
    </div>
  </div>, stage);

  return (
    <div className="space-y-3">
      {sheet}
      <div className="flex flex-wrap items-center gap-2">
        <a className="btn" href={`/#/presenter/${encodeURIComponent(deckId)}`} target="_blank" rel="noreferrer"><Play size={16}/>{t('present_live')}</a>
        <button type="button" className="btn btn-primary" disabled={off || !dirty} onClick={save}>{t("save")}</button>
        <button type="button" className="btn" disabled={off || !dirty} onClick={() => setDraft(initial)}>{t("discard")}</button>
        <button type="button" className="btn btn-icon" title={`${undoWords[0]} (Ctrl Z)`} aria-label={undoWords[0]} disabled={off || !canUndo} onClick={() => { undo(); setChosen(null); }}><Undo2 size={16} /></button>
        <button type="button" className="btn btn-icon" title={`${undoWords[1]} (Ctrl Y)`} aria-label={undoWords[1]} disabled={off || !canRedo} onClick={() => { redo(); setChosen(null); }}><Redo2 size={16} /></button>
        <button type="button" className={approved ? "btn" : "btn btn-active"} disabled={off || dirty} onClick={approve} title={dirty ? t("save_first") : undefined}>
          {approved ? t("unapprove") : t("approve")}
        </button>
        {dirty && <span className="help" role="status">{cameBack ? t("slide_came_back") : t("unsaved")}</span>}
      </div>

      <div className="space-y-1.5">
        <button type="button" className="btn" disabled={off} onClick={duplicate} aria-describedby="slide-duplicate-help">{t("slide_duplicate")}</button>
        <p id="slide-duplicate-help" className="help">{t("slide_duplicate_help")}</p>
      </div>

      {(reviewSlideId || slide.blocks.some(block => block.type === 'table')) &&
        <React.Suspense fallback={reviewSlideId ? <p className="help" role="status">{t("loading")}</p> : null}>
          <ChartReviewOrigin key={reviewSlideId || slide.id} deckId={deckId} slideId={slide.id}
            reviewSlideId={reviewSlideId} onArchive={onChartArchive} />
        </React.Suspense>}
      <Section title={t("slide_content")}>
        <button type="button" className="btn btn-sm mb-3" disabled={off||dirty} onClick={async()=>{const result=await run(t('busy_loading'),()=>api.slideVariants(deckId,slide.id));if(result)setVariants(result.variants)}}>{t('composition_options')}</button>
        {variants&&<div className="mb-3 flex flex-wrap gap-2">{variants.map(v=><div key={v.layout} className="flex gap-1"><button type="button" className="btn btn-sm" disabled={off} onClick={()=>setDraft({...draft,layout:v.layout})}>{t(`layout_${v.layout}`)}</button><a className="btn btn-icon" href={v.preview_url} target="_blank" rel="noreferrer" title={t('preview')} aria-label={`${t('preview')}: ${t(`layout_${v.layout}`)}`}><Eye size={16}/></a></div>)}</div>}
        <div className="space-y-3">
          <Field label={t("layout")}>
            <select className="field" value={draft.layout} disabled={off} onChange={set("layout")}>
              {LAYOUTS.map((l) => <option key={l} value={l}>{t(`layout_${l}`)}</option>)}
            </select>
          </Field>
          <Field label={t("slide_title")}><input ref={titleField} className="field" value={draft.title} disabled={off} onChange={set("title")} /></Field>
          <Field label={t("slide_subtitle")}><input className="field" value={draft.subtitle} disabled={off} onChange={set("subtitle")} /></Field>
        </div>
      </Section>

      <Section title={t("blocks")}>
        <div className="space-y-2.5">
          {draft.blocks.length === 0 && <p className="help">{t("blocks_empty")}</p>}
          {draft.blocks.map((block, i) => (
            <div key={i} tabIndex={-1} ref={node => { blockEditors.current[i] = node; }} onFocusCapture={() => setChosen(i)}
              style={chosen === i ? { outline: "1.5px solid var(--accent)", outlineOffset: 2, borderRadius: 8 } : undefined}>
              {block.embed && block.id && <EmbedLine embed={block.embed} disabled={off} onUpdate={() => bringAgain(block)}
                onUnlink={() => setBlock(i, { ...block, embed: undefined })} />}
              <BlockEditor
                block={block}
                index={i}
                count={draft.blocks.length}
                disabled={off}
                canvas={draft.layout==='freeform'}
                onChange={(b) => setBlock(i, b)}
                onMove={(d) => moveBlock(i, d)}
                onRemove={() => removeBlock(i)}
              />
            </div>
          ))}
          <div className="flex flex-wrap items-end gap-2">
            <Field label={t("block_add_type")}>
              <select className="field" value={blockType} disabled={off} onChange={(e) => setBlockType(e.target.value)}>
                {BLOCK_TYPES.map((b) => <option key={b} value={b}>{t(`block_${b}`)}</option>)}
              </select>
            </Field>
            <button type="button" className="btn" disabled={off} onClick={() => setDraft({ ...draft, blocks: [...draft.blocks, newBlock(blockType, t)] })}>+ {t("block_add")}</button>
            <EmbedPicker deckId={deckId} disabled={off || draft.blocks.length >= 8} onPick={embed} />
          </div>
        </div>
      </Section>

      {hasImage && (
        <Section title={t("image_section")}>
          <Field label={t("image_prompt")} help={t("image_prompt_help")}>
            <textarea className="field" rows={2} value={draft.image_prompt} disabled={off} onChange={set("image_prompt")} />
          </Field>
          <button type="button" className="btn mt-2" disabled={off} onClick={generateImage}>{t("image_generate")}</button>
          <p className="help mt-1">{t("image_generate_help")}</p>
        </Section>
      )}

      <details className="border-t pt-3" style={{borderColor:'var(--line)'}}><summary>{t('data_section')}</summary><div className="mt-3"><DataPanel disabled={off||draft.blocks.length>=8} onInsert={result=>setDraft(prev=>({...prev,blocks:[...prev.blocks,blockToDraft(result.block)],sources:[...new Set([...prev.sources,...result.source_ids])]}))}/></div></details>

      <Section title={t("notes")}>
        <textarea className="field" rows={5} value={draft.notes} disabled={off} aria-label={t("notes")} onChange={set("notes")} placeholder={t("notes_ph")} />
        <FamilyLinksOf text={draft.notes} label={t("family_links_in_notes")} />
      </Section>
      <LinkedData slide={slide} disabled={off||dirty}/>
      <SlideEvidence slide={slide} sourceIds={draft.sources} dirty={dirty} onCite={citePassage}
                     onTitle={title => {
                       setDraft(current => ({ ...current, title }));
                       titleField.current?.focus();
                     }}
                     onChart={position => blockEditors.current[position - 1]?.focus()}
                     onSources={sources => setDraft(current => ({ ...current, sources }))} />
      <React.Suspense fallback={<p className="help" role="status">{t("loading")}</p>}>
        <SlideFamilySends deckId={deckId} slide={slide} hasDraft={dirty} chartReceipts={chartReceipts} />
      </React.Suspense>
      <React.Suspense fallback={<p className="help" role="status">{t("loading")}</p>}>
        <FamilyFigure key={slide.id} slide={slide} dirty={dirty} save={saveDraft} onArchive={onChartArchive} />
      </React.Suspense>
      <FamilyReceiptForm action={appendSectionLabels} prepare={prepareSections} onReceived={reload} onOpen={openReceivedSection}
        url={'/api/decks/' + encodeURIComponent(deckId) + '/family-sections'} />

      <Section title={t("regenerate")}>
        <Field label={t("regenerate_feedback")} help={dirty ? t("regenerate_dirty") : t("regenerate_help")}>
          <textarea className="field" rows={3} value={feedback} disabled={off} onChange={(e) => setFeedback(e.target.value)} placeholder={t("regenerate_ph")} />
        </Field>
        <button type="button" className="btn mt-2" disabled={off || dirty} onClick={regenerate}>{t("regenerate_go")}</button>
      </Section>

      <section className="panel space-y-3">
        <Revisions slide={slide} />
        <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-3" style={{ borderColor: "var(--line)" }}>
          <span className="help">{t("revision_n", { n: slide.revision })}</span>
          <ConfirmButton t={t} disabled={off} label={t("slide_delete")} confirmLabel={t("slide_delete_confirm")} onConfirm={remove} />
        </div>
      </section>
    </div>
  );
}
