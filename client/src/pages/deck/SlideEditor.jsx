import React, { useEffect, useMemo, useRef, useState } from "react";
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

export default function SlideEditor({ slide, onDeleted, onDuplicated }) {
  const { t, notify } = useApp();
  const { deckId, deck, reload, run, busy, noteGenerator, query } = useDeck();
  const initialKey = JSON.stringify(toDraft(slide));
  const initial = useMemo(() => JSON.parse(initialKey), [initialKey]);
  const [draft, setDraft] = useState(initial);
  const titleField = useRef(null);
  const blockEditors = useRef([]);
  const [feedback, setFeedback] = useState("");
  const [chartReceipts, setChartReceipts] = useState(0);
  const reviewSlideId = query?.get('chart_review');
  const onChartArchive = () => setChartReceipts(current => current + 1);
  const [blockType, setBlockType] = useState("bullets");
  const [variants,setVariants]=useState(null);
  useEffect(() => setDraft(initial), [initial]);
  useEffect(() => rememberSlide(deckId, slide.id), [deckId, slide.id]);
  const dirty = JSON.stringify(draft) !== initialKey;
  useDirty(dirty);
  useEffect(() => {
    const context = event => {
      if (event.detail.deckId === deckId) event.detail.slideEditor = {
        slide_id: slide.id, saved_revision: slide.revision, unsaved_changes: dirty,
        ...(dirty ? { draft: structuredClone(draft) } : {}),
      };
    };
    window.addEventListener('cicero:context-request', context);
    return () => window.removeEventListener('cicero:context-request', context);
  }, [deckId, slide.id, slide.revision, dirty, draft]);
  const off = !!busy;
  const place = (field) => ({ "data-proposal-path": `slides/${slide.id}/${field}` });      // what is proposed for a field shows beside it
  const approved = slide.status === "approved";
  const hasImage = draft.layout === "image_text" || draft.blocks.some((b) => b.type === "image");
  const set = (key) => (event) => setDraft({ ...draft, [key]: event.target.value });

  const setBlock = (i, block) => setDraft(current => ({ ...current, blocks: current.blocks.map((b, n) => (n === i ? block : b)) }));
  const moveBlock = (i, d) => {
    const j = i + d;
    const blocks = draft.blocks.slice();
    [blocks[i], blocks[j]] = [blocks[j], blocks[i]];
    setDraft({ ...draft, blocks });
  };

  const patchBody = () => {
    const patch = {};
    for (const key of Object.keys(initial)) {
      if (JSON.stringify(draft[key]) !== JSON.stringify(initial[key])) {
        patch[key] = key === 'blocks' ? draft.blocks.map((b, i) => blockToApi(b, t, i + 1)) : draft[key];
      }
    }
    // Notes-only saves do not resend stale visuals from a live data feed.
    if (['blocks', 'sources', 'layout', 'title'].some(key => key in patch)) patch.expected_revision = slide.revision;
    return patch;
  };
  const saveDraft = () => api.slideUpdate(deckId, slide.id, patchBody());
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
  const duplicate = async () => {
    const created = await run(t("busy_adding"), async () => {
      const res = await api.slideAdd(deckId, duplicateSlideBody(slide.id, draft, t));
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
    const done = await run(t("busy_deleting"), async () => { await api.slideDelete(deckId, slide.id); await reload(); return true; });
    if (done) onDeleted();
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <a className="btn" href={`/#/presenter/${encodeURIComponent(deckId)}`} target="_blank" rel="noreferrer"><Play size={16}/>{t('present_live')}</a>
        <button type="button" className="btn btn-primary" disabled={off || !dirty} onClick={save}>{t("save")}</button>
        <button type="button" className="btn" disabled={off || !dirty} onClick={() => setDraft(initial)}>{t("discard")}</button>
        <button type="button" className={approved ? "btn" : "btn btn-active"} disabled={off || dirty} onClick={approve} title={dirty ? t("save_first") : undefined}>
          {approved ? t("unapprove") : t("approve")}
        </button>
        {dirty && <span className="help" role="status">{t("unsaved")}</span>}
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
            <select className="field" {...place("layout")} value={draft.layout} disabled={off} onChange={set("layout")}>
              {LAYOUTS.map((l) => <option key={l} value={l}>{t(`layout_${l}`)}</option>)}
            </select>
          </Field>
          <Field label={t("slide_title")}><input ref={titleField} className="field" {...place("title")} value={draft.title} disabled={off} onChange={set("title")} /></Field>
          <Field label={t("slide_subtitle")}><input className="field" {...place("subtitle")} value={draft.subtitle} disabled={off} onChange={set("subtitle")} /></Field>
        </div>
      </Section>

      <Section title={t("blocks")}>
        <div className="space-y-2.5" {...place("blocks")}>
          {draft.blocks.length === 0 && <p className="help">{t("blocks_empty")}</p>}
          {draft.blocks.map((block, i) => (
            <div key={i} tabIndex={-1} {...place(`blocks/${block.id || `_${i}`}`)} ref={node => { blockEditors.current[i] = node; }}>
              <BlockEditor
                block={block}
                index={i}
                count={draft.blocks.length}
                disabled={off}
                canvas={draft.layout==='freeform'}
                onChange={(b) => setBlock(i, b)}
                onMove={(d) => moveBlock(i, d)}
                onRemove={() => setDraft({ ...draft, blocks: draft.blocks.filter((_, n) => n !== i) })}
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
          </div>
        </div>
      </Section>

      {hasImage && (
        <Section title={t("image_section")}>
          <Field label={t("image_prompt")} help={t("image_prompt_help")}>
            <textarea className="field" {...place("image_prompt")} rows={2} value={draft.image_prompt} disabled={off} onChange={set("image_prompt")} />
          </Field>
          <button type="button" className="btn mt-2" disabled={off} onClick={generateImage}>{t("image_generate")}</button>
          <p className="help mt-1">{t("image_generate_help")}</p>
        </Section>
      )}

      <details className="border-t pt-3" style={{borderColor:'var(--line)'}}><summary>{t('data_section')}</summary><div className="mt-3"><DataPanel disabled={off||draft.blocks.length>=8} onInsert={result=>setDraft(prev=>({...prev,blocks:[...prev.blocks,blockToDraft(result.block)],sources:[...new Set([...prev.sources,...result.source_ids])]}))}/></div></details>

      <Section title={t("notes")}>
        <textarea className="field" {...place("notes")} rows={5} value={draft.notes} disabled={off} aria-label={t("notes")} onChange={set("notes")} placeholder={t("notes_ph")} />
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
