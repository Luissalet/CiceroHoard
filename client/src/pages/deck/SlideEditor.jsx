import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "../../api.js";
import { useApp } from "../../App.jsx";
import { useDeck, useDirty } from "../../components/deckContext.js";
import { CopyFamilyAddress } from "../../components/FamilyArrival.jsx";
import { ProposalList, deckUri, useProposalEvent } from "../../components/Proposals.jsx";
import { ConfirmButton, Field, Ic, Menu, Section, Tabs, Whole } from "../../components/ui.jsx";
import { BLOCK_TYPES, LAYOUTS, clock } from "../../format.js";
import BlockEditor from "./BlockEditor.jsx";
import FamilyLinks, { FamilyLinksOf } from "../../components/FamilyLinks.jsx";
import SlideFrame from "../../components/SlideFrame.jsx";
import { blockToApi, blockToDraft, duplicateSlideBody, newBlock } from "./blocks.js";
import SlideCanvas from './SlideCanvas.jsx';
import { clean, tidy } from './fields.js';
import DataPanel from './DataPanel.jsx';
import LinkedData from './LinkedData.jsx';
import FamilyReceiptForm, { appendSectionLabels } from './FamilyReceiptForm.jsx';
import SlideEvidence from './SlideEvidence.jsx';
import { rememberSlide } from './deckVisit.js';
import { loadEmbeds, useEmbeds } from '../../components/Embeds.jsx';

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

const WORDS = {
  es: { block: "Bloque", slide: "Diapositiva", data: "Datos", family: "Familia", history: "Historial", parts: "Bloques de la diapositiva", press: "Pulsa algo de la diapositiva para cambiarlo.",
    others: "Esta diapositiva ha cambiado en otra ventana. Se ha guardado lo tuyo; lo otro está en Historial, revisión {n}.",
    undo: "Deshacer", redo: "Rehacer", saved: "Guardado", smaller: "Texto más pequeño", larger: "Texto más grande", up: "Subir", down: "Bajar", remove: "Quitar", free: "Colocar a mano", time: "{t} al decirlo", noTime: "sin notas",
    before: "Llevar antes", after: "Llevar después", fresh: "Ajustar el tamaño solo", canvas: "Diapositiva {n} de {total}: {title}", resize: "Arrastra para cambiar el alto de las notas" },
  en: { block: "Block", slide: "Slide", data: "Data", family: "Family", history: "History", parts: "Blocks of the slide", press: "Press something on the slide to change it.",
    others: "This slide was changed in another window. Yours is saved; theirs is in History, revision {n}.",
    undo: "Undo", redo: "Redo", saved: "Saved", smaller: "Smaller text", larger: "Larger text", up: "Move up", down: "Move down", remove: "Take out", free: "Place by hand", time: "{t} to say", noTime: "no notes",
    before: "Move before", after: "Move after", fresh: "Fit the size by itself", canvas: "Slide {n} of {total}: {title}", resize: "Drag to change the height of the notes" },
};

/** The draft of a slide with its own undo. Changes with the same key, close together, are one step. */
function useDraft(initial) {
  const [draft, show] = useState(initial);
  const now = useRef(initial);
  const steps = useRef({ past: [], future: [], key: "", at: 0 });
  const set = useCallback((value) => { now.current = value; show(value); }, []);
  const change = useCallback((next, key = "") => {
    const value = typeof next === "function" ? next(now.current) : next;
    if (value === now.current) return;
    const own = steps.current, at = Date.now();
    if (!key || key !== own.key || at - own.at > 1500) own.past = [...own.past.slice(-79), now.current];
    own.future = [];
    own.key = key;
    own.at = at;
    set(value);
  }, [set]);
  const travel = useCallback((from, to) => {
    const own = steps.current;
    if (!own[from].length) return;
    own[to] = [...own[to], now.current];
    const value = own[from].at(-1);
    own[from] = own[from].slice(0, -1);
    own.key = "";
    set(value);
  }, [set]);
  return { draft, now, set, change, undo: () => travel("past", "future"), redo: () => travel("future", "past"), canUndo: steps.current.past.length > 0, canRedo: steps.current.future.length > 0 };
}

const spoken = (notes) => Math.round(((notes || "").match(/\S+/g) || []).length / 130 * 60);
const minutes = (seconds) => (seconds < 60 ? `${seconds} s` : `${Math.floor(seconds / 60)} min${seconds % 60 ? ` ${seconds % 60} s` : ""}`);
const firstWords = (block) => clean({ bullets: block.items?.[0], text: block.text, quote: block.text, columns: block.left_title || block.left?.[0], chart: block.title || block.categories?.join(", "),
  metrics: block.items?.map((item) => item.value).join(", "), table: block.headers?.join(", "), timeline: block.items?.map((item) => item.label).join(", "), diagram: block.nodes?.map((node) => node.label).join(", ") }[block.type] || block.caption || block.question || "");
const TALL = "cicero-notes-height";

export default function SlideEditor({ slide, index, total, deskRef, proposal, onStep, onPlace, onDeleted, onDuplicated }) {
  const { t, lang, notify } = useApp();
  const { deckId, deck, reload, run, busy, noteGenerator, query, inspectorBox, setView } = useDeck();
  const w = WORDS[lang] || WORDS.es;
  const initialKey = JSON.stringify(toDraft(slide));
  const initial = useMemo(() => JSON.parse(initialKey), [initialKey]);
  const { draft, now, set: setSaved, change: setDraft, undo, redo, canUndo, canRedo } = useDraft(initial);
  const sent = useRef(null);
  const titleField = useRef(null);
  const canvas = useRef(null);
  const [chosen, setChosen] = useState(null);
  const [panel, setPanel] = useState(() => (query?.has("chart_review") || query?.has("evidence") ? "data" : query?.has("figure") || query?.has("receipt") ? "family" : "slide"));
  const [feedback, setFeedback] = useState("");
  const [chartReceipts, setChartReceipts] = useState(0);
  const reviewSlideId = query?.get('chart_review');
  const onChartArchive = () => setChartReceipts(current => current + 1);
  const [variants,setVariants]=useState(null);
  // What the server gives back after saving takes the place of the draft, unless something was typed meanwhile.
  useEffect(() => {
    if (sent.current && JSON.stringify(now.current) !== sent.current) { sent.current = null; return; }
    sent.current = null;
    setSaved(initial);
  }, [initial, now, setSaved]);
  useEffect(() => rememberSlide(deckId, slide.id), [deckId, slide.id]);
  useEffect(() => { setVariants(null); }, [slide.revision]);
  const dirty = JSON.stringify(draft) !== initialKey;
  const saving = busy === t("busy_saving");
  const off = !!busy && !saving;
  const block = chosen !== null ? draft.blocks[chosen] : null;
  useEffect(() => { if (chosen !== null && !draft.blocks[chosen]) setChosen(null); }, [chosen, draft.blocks]);
  useEffect(() => {
    const context = event => {
      if (event.detail.deckId === deckId) event.detail.slideEditor = {
        slide_id: slide.id, saved_revision: slide.revision, unsaved_changes: dirty,
        ...(dirty ? { draft: structuredClone(tidy(draft)) } : {}),
      };
    };
    window.addEventListener('cicero:context-request', context);
    return () => window.removeEventListener('cicero:context-request', context);
  }, [deckId, slide.id, slide.revision, dirty, draft]);
  useProposalEvent("select", deckId, ({ change }) => {
    const [, id, field, at] = (change?.path || "").split("/").map(decodeURIComponent);
    if (id !== slide.id) return;
    if (field === "blocks" && at) {
      const place = at.startsWith("_") ? Number(at.slice(1)) : draft.blocks.findIndex((b) => b.id === at);
      if (draft.blocks[place]) setChosen(place);
      setPanel("block");
    } else if (field && field !== "notes") setPanel("slide");
  });
  const place = (field) => ({ "data-proposal-path": `slides/${slide.id}/${field}` });      // what is proposed for a field shows beside it
  const approved = slide.status === "approved";
  const hasImage = draft.layout === "image_text" || draft.blocks.some((b) => b.type === "image");
  const set = (key) => (event) => { const { value } = event.target; setDraft((d) => ({ ...d, [key]: value }), key); };

  const setBlock = (i, next) => setDraft(current => ({ ...current, blocks: current.blocks.map((b, n) => (n === i ? next : b)) }), `block/${i}`);
  const moveBlock = (i, d) => {
    const j = i + d;
    if (!draft.blocks[j]) return;
    setDraft((current) => {
      const blocks = current.blocks.slice();
      [blocks[i], blocks[j]] = [blocks[j], blocks[i]];
      return { ...current, blocks };
    });
    setChosen(j);
  };
  const removeBlock = (i) => { setDraft((d) => ({ ...d, blocks: d.blocks.filter((_, n) => n !== i) })); setChosen(null); };
  const addBlock = (type) => {
    const at = draft.blocks.length;
    setDraft((d) => ({ ...d, blocks: [...d.blocks, newBlock(type, t)] }));
    setChosen(at);
    setPanel("block");
    const field = { bullets: "items/0", text: "text/0", quote: "text", columns: "left/0" }[type];
    if (field) requestAnimationFrame(() => canvas.current?.write(at, field));
  };
  const size = (by) => {
    const next = by === 0 ? undefined : Math.min(96, Math.max(14, (block.font_size || 28) + by));
    setBlock(chosen, { ...block, font_size: next });
  };
  const placeByHand = () => {
    const frames = canvas.current.frames();
    setDraft((d) => ({ ...d, layout: "freeform", blocks: d.blocks.map((b, i) => ({ ...b, frame: frames[i] })) }));
    if (chosen === null && draft.blocks.length) setChosen(0);
  };

  const patchBody = () => {
    const patch = {}, own = tidy(now.current);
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
    const body = patchBody();
    if (!Object.keys(body).length) { setSaved(initial); return slide; }           // only an empty line was opened and closed
    sent.current = JSON.stringify(now.current);
    try {
      return await api.slideUpdate(deckId, slide.id, body).catch(async (e) => {
        // Another window or an agent wrote on this slide meanwhile: what was written here goes on top, and theirs is in the history.
        if (e.code !== "conflict") throw e;
        const got = await api.slide(deckId, slide.id), latest = got.slide || got, theirs = tidy(toDraft(latest));
        const saved = await api.slideUpdate(deckId, slide.id, { ...body, expected_revision: latest.revision });
        if (Object.keys(body).some((key) => key in initial && JSON.stringify(theirs[key]) !== JSON.stringify(initial[key]))) notify(w.others.replace("{n}", latest.revision));
        return saved;
      });
    } catch (e) { sent.current = null; throw e; }
  };
  const saveInner = async () => { await saveDraft(); await reload(); };
  const save = async () => (!dirty ? true : await run(t("busy_saving"), async () => { await saveInner(); return true; }) === true);
  const latestSave = useRef(save);
  latestSave.current = save;
  const saveNow = useCallback(() => latestSave.current(), []);
  useDirty(dirty, saveNow);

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
    if (dirty) await saveDraft();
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
  // a thing of another app: a new block, another part of it in its place, or the block taken out
  const embed = async (thing, blockId = "") => {
    const done = await run(t("busy_saving"), async () => {
      const saved = dirty ? await saveDraft() : slide;
      const made = thing ? await api.slideEmbed(deckId, slide.id, { embed: thing, block_id: blockId })
        : { slide: await api.slideUpdate(deckId, slide.id, { blocks: (saved.blocks || slide.blocks).filter((b) => b.id !== blockId) }) };
      await reload();
      return made;
    });
    if (done?.block_id) arrived.current = done.block_id;
    else if (done) setChosen(null);
  };
  const arrived = useRef("");
  useEffect(() => {                                    // chosen as soon as the slide has it
    const at = arrived.current ? draft.blocks.findIndex((b) => b.id === arrived.current) : -1;
    if (at < 0) return;
    arrived.current = "";
    setChosen(at);
    setPanel("block");
  });
  useEmbeds(deskRef, deckId, { insert: embed, change: (thing, before) => {
    const put = slide.blocks.findLast((b) => b.embed?.uri === before.uri && b.embed.seen === before.seen);
    if (put) void embed(thing, put.id);
  } });
  const pickEmbed = async () => {
    const picked = await (await loadEmbeds())?.choose({ host: deckUri(deckId) });
    if (picked) await embed(picked.embed);
  };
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
  const compare = () => run(t('busy_loading'), async () => {
    if (dirty) await saveInner();
    setVariants((await api.slideVariants(deckId, slide.id)).variants);
    return true;
  });

  // The keyboard of the page. A field keeps its own undo and its own arrows.
  const keys = (event) => {
    if (event.defaultPrevented) return;
    const typing = event.target.closest?.("input, textarea, select, [contenteditable]");
    const command = event.ctrlKey || event.metaKey;
    const key = event.key.toLowerCase();
    if (command && key === "s") { event.preventDefault(); void save(); return; }
    if (typing || document.querySelector('[aria-modal="true"], [role="menu"]')) return;
    if (command && key === "z") { event.preventDefault(); if (event.shiftKey) redo(); else undo(); }
    else if (command && key === "y") { event.preventDefault(); redo(); }
    else if (command || event.altKey || event.target.closest?.("button, a, summary, [role='tab']")) return;
    else if (["ArrowRight", "ArrowDown", "PageDown"].includes(event.key)) { event.preventDefault(); void onStep(1); }
    else if (["ArrowLeft", "ArrowUp", "PageUp"].includes(event.key)) { event.preventDefault(); void onStep(-1); }
    else if (event.key === "Delete" && chosen !== null) { event.preventDefault(); removeBlock(chosen); }
    else if (event.key === "Escape") setChosen(null);
  };
  const latestKeys = useRef(keys);
  latestKeys.current = keys;
  useEffect(() => {
    const heard = (event) => latestKeys.current(event);
    window.addEventListener("keydown", heard);
    return () => window.removeEventListener("keydown", heard);
  }, []);

  const choose = (at) => { setChosen(at); if (at !== null) setPanel("block"); else setPanel((p) => (p === "block" ? "slide" : p)); };
  const notes = useRef(null);
  const tall = (event) => {
    const box = notes.current, start = box.offsetHeight, from = event.clientY, bar = event.currentTarget;
    bar.setPointerCapture(event.pointerId);
    const move = (e) => box.style.setProperty("--alto-notas", `${Math.min(window.innerHeight * .6, Math.max(64, start + from - e.clientY))}px`);
    const stop = () => {
      bar.removeEventListener("pointermove", move);
      try { window.localStorage.setItem(TALL, box.style.getPropertyValue("--alto-notas")); } catch { /* a private window */ }
    };
    bar.addEventListener("pointermove", move);
    bar.addEventListener("pointerup", stop, { once: true });
    bar.addEventListener("pointercancel", stop, { once: true });
  };
  const [height] = useState(() => { try { return window.localStorage.getItem(TALL) || undefined; } catch { return undefined; } });
  const seconds = spoken(draft.notes);
  const fresh = `${slide.id}:${slide.revision}`;        // these panels read the saved slide, so they start again when it changes
  const tabs = ["block", "slide", "data", "family", "history"].map((name) => ({ key: name, label: w[name] }));

  const parts = <ul className="partes" aria-label={w.parts}>
    {draft.blocks.map((b, i) => (
      <li key={i}><button type="button" className="h-fila" aria-pressed={i === chosen} onClick={() => choose(i)}>
        <span className="flex-none">{t(`block_${b.type}`)}</span><span className="h-crece"><small>{firstWords(b)}</small></span>
      </button></li>
    ))}
  </ul>;
  const inspector = <>
    <Tabs tabs={tabs} active={panel} onChange={setPanel} label={w.slide} />
    <div className="h-rueda">
      <ProposalList deckId={deckId} lang={lang} />
      <div className="inspector-cuerpo">
        <div hidden={panel !== "block"} role="tabpanel" aria-labelledby="tab-block" {...place("blocks")}>
          {draft.blocks.length === 0 && <p className="help">{t("blocks_empty")}</p>}
          {draft.blocks.length > 0 && !block && <p className="help mb-2">{w.press}</p>}
          {(draft.blocks.length > 1 || !block) && parts}
          <div className="my-2 flex flex-wrap items-start gap-2"><Menu label={t("block_add")} text={t("block_add")} icon="plus" className="h-btn" disabled={off || draft.blocks.length >= 8} items={BLOCK_TYPES.map((type) => ({ label: t(`block_${type}`), run: () => addBlock(type) }))} /><button type="button" className="h-btn" disabled={off || draft.blocks.length >= 8} onClick={pickEmbed}>{t("embed_thing")}</button></div>
          {block && <div key={chosen} className="panel" {...place(`blocks/${block.id || `_${chosen}`}`)}>
            <BlockEditor block={block} index={chosen} count={draft.blocks.length} disabled={off} canvas={draft.layout==='freeform'}
              onChange={(b) => setBlock(chosen, b)} onMove={(d) => moveBlock(chosen, d)} onRemove={() => removeBlock(chosen)} onEmbed={(thing) => embed(thing, block.id)} />
          </div>}
        </div>

        <div hidden={panel !== "slide"} role="tabpanel" aria-labelledby="tab-slide" className="space-y-3">
          <Field label={t("slide_title")}><textarea ref={titleField} className="field" rows={2} {...place("title")} value={draft.title} disabled={off} onChange={set("title")} /></Field>
          <Field label={t("slide_subtitle")}><input className="field" {...place("subtitle")} value={draft.subtitle} disabled={off} onChange={set("subtitle")} /></Field>
          <div>
            <button type="button" className="btn" disabled={off} onClick={variants ? () => setVariants(null) : compare} aria-expanded={!!variants}>{t('composition_options')}</button>
            {variants && <div className="composiciones">{variants.map(v => <button key={v.layout} type="button" aria-pressed={draft.layout === v.layout} disabled={off} onClick={() => setDraft((d) => ({ ...d, layout: v.layout }))}>
              <SlideFrame inert src={v.preview_url} />{t(`layout_${v.layout}`)}
            </button>)}</div>}
          </div>
          {hasImage && (
            <Section title={t("image_section")}>
              <Field label={t("image_prompt")} help={t("image_prompt_help")}>
                <textarea className="field" {...place("image_prompt")} rows={2} value={draft.image_prompt} disabled={off} onChange={set("image_prompt")} />
              </Field>
              <button type="button" className="btn mt-2" disabled={off} onClick={generateImage}>{t("image_generate")}</button>
              <p className="help mt-1">{t("image_generate_help")}</p>
            </Section>
          )}
          <Section title={t("regenerate")}>
            <Field label={t("regenerate_feedback")} help={dirty ? t("regenerate_dirty") : t("regenerate_help")}>
              <textarea className="field" rows={3} value={feedback} disabled={off} onChange={(e) => setFeedback(e.target.value)} placeholder={t("regenerate_ph")} />
            </Field>
            <button type="button" className="btn mt-2" disabled={off || dirty} onClick={regenerate}>{t("regenerate_go")}</button>
          </Section>
        </div>

        <div key={`data-${fresh}`} hidden={panel !== "data"} role="tabpanel" aria-labelledby="tab-data">
          {(reviewSlideId || slide.blocks.some(b => b.type === 'table')) &&
            <React.Suspense fallback={reviewSlideId ? <p className="help" role="status">{t("loading")}</p> : null}>
              <ChartReviewOrigin key={reviewSlideId || slide.id} deckId={deckId} slideId={slide.id}
                reviewSlideId={reviewSlideId} onArchive={onChartArchive} />
            </React.Suspense>}
          <SlideEvidence slide={slide} sourceIds={draft.sources} dirty={dirty} onCite={citePassage}
                         onTitle={title => {
                           setDraft(current => ({ ...current, title }));
                           setPanel("slide");
                           requestAnimationFrame(() => titleField.current?.focus());
                         }}
                         onChart={position => choose(position - 1)}
                         onSources={sources => setDraft(current => ({ ...current, sources }))} />
          <LinkedData slide={slide} disabled={off||dirty}/>
          <details className="panel"><summary>{t('data_section')}</summary><div className="mt-3"><DataPanel disabled={off||draft.blocks.length>=8} onInsert={result=>setDraft(prev=>({...prev,blocks:[...prev.blocks,blockToDraft(result.block)],sources:[...new Set([...prev.sources,...result.source_ids])]}))}/></div></details>
        </div>

        <div key={`family-${fresh}`} hidden={panel !== "family"} role="tabpanel" aria-labelledby="tab-family">
          <React.Suspense fallback={<p className="help" role="status">{t("loading")}</p>}>
            <FamilyFigure key={slide.id} slide={slide} dirty={dirty} save={saveDraft} onArchive={onChartArchive} />
          </React.Suspense>
          <React.Suspense fallback={<p className="help" role="status">{t("loading")}</p>}>
            <SlideFamilySends deckId={deckId} slide={slide} hasDraft={dirty} chartReceipts={chartReceipts} />
          </React.Suspense>
          <FamilyReceiptForm action={appendSectionLabels} prepare={prepareSections} onReceived={reload} onOpen={openReceivedSection}
            url={'/api/decks/' + encodeURIComponent(deckId) + '/family-sections'} />
          <div className="panel"><CopyFamilyAddress kind="slide" id={slide.id} /></div>
        </div>

        <div key={`history-${fresh}`} hidden={panel !== "history"} role="tabpanel" aria-labelledby="tab-history" className="space-y-3">
          {panel === "history" && <Whole><Revisions slide={slide} /></Whole>}
          <div className="panel"><ConfirmButton t={t} className="btn btn-danger" disabled={off} label={t("slide_delete")} confirmLabel={t("slide_delete_confirm")} onConfirm={remove} /></div>
        </div>
      </div>
    </div>
  </>;

  return <>
    <div className="h-herr">
      <button type="button" className="h-btn h-btn-0 h-btn-i no-movil" title={`${w.undo} (Ctrl Z)`} aria-label={w.undo} disabled={!canUndo || off} onClick={undo}><Ic d="undo" /></button>
      <button type="button" className="h-btn h-btn-0 h-btn-i no-movil" title={`${w.redo} (Ctrl Y)`} aria-label={w.redo} disabled={!canRedo || off} onClick={redo}><Ic d="redo" /></button>
      <select className="h-sel" style={{ width: "auto", minWidth: 0, maxWidth: 180 }} aria-label={t("layout")} title={t("layout")} {...place("layout")} value={draft.layout} disabled={off} onChange={set("layout")}>
        {LAYOUTS.map((l) => <option key={l} value={l}>{t(`layout_${l}`)}</option>)}
      </select>
      {draft.layout !== "freeform" && draft.blocks.length > 0 && !proposal?.src && <button type="button" className="h-btn h-btn-0 no-movil" disabled={off} onClick={placeByHand}>{w.free}</button>}
      <span className="h-crece" />
      {proposal && (proposal.ghost
        ? <button type="button" className="h-btn" onClick={proposal.back}>{t("proposal_back")}</button>
        : <div className="h-seg" role="group" aria-label={t("proposal_view")}>
          <button type="button" aria-pressed={!proposal.changed} onClick={() => proposal.setChanged(false)}>{t("proposal_view_saved")}</button>
          <button type="button" aria-pressed={proposal.changed} onClick={() => proposal.setChanged(true)}>{t("proposal_view_changed")}</button>
        </div>)}
      <button type="button" className="h-btn" aria-pressed={approved} disabled={off} title={approved ? t("unapprove") : undefined} onClick={approve}>{approved ? <><Ic d="ok" />{t("slide_status_approved")}</> : t("approve")}</button>
      <button type="button" className={dirty ? "h-btn h-btn-1" : "h-btn"} disabled={off || !dirty} aria-busy={saving || undefined} title="Ctrl S" onClick={save}>{dirty || saving ? t("save") : w.saved}</button>
      <Menu label={t("more")} disabled={off} items={[
        { label: t("slide_duplicate"), run: duplicate },
        { label: w.before, detail: "Alt ↑", disabled: index === 0, run: () => onPlace(index - 1) },
        { label: w.after, detail: "Alt ↓", disabled: index === total - 1, run: () => onPlace(index + 1) },
        { label: t("discard"), disabled: !dirty, run: () => setDraft(initial) },
        { label: w.history, run: () => { setPanel("history"); if (window.innerWidth <= 760) setView("inspector"); } },
      ]} />
    </div>
    {busy && !saving && <div className="h-aviso" role="status"><span className="h-carga h-crece">{busy}</span></div>}
    <div ref={deskRef} tabIndex={-1} data-slide-id={slide.id} className="mesa" onPointerDown={(e) => { if (e.target === e.currentTarget) choose(null); }}>
      {proposal?.src || deck.template
        ? <div className="lienzo"><SlideFrame deckId={deckId} slide={slide} theme={deck.theme} src={proposal?.src || undefined}
            title={proposal?.ghost ? t("proposal_new_slide") : t("slide_preview_title", { n: index + 1, title: slide.title || t("untitled") })} /></div>
        : <SlideCanvas deckId={deckId} slideId={slide.id} draft={draft} chosen={chosen} handle={canvas} onChoose={choose} onDraft={setDraft} onKey={(event) => latestKeys.current(event)}
            label={w.canvas.replace("{n}", index + 1).replace("{total}", total).replace("{title}", clean(draft.title) || t("untitled"))} />}
      {block && !proposal?.src && !deck.template && <div className="h-flot h-suelto" role="toolbar" aria-label={t(`block_${block.type}`)}>
        <b>{t(`block_${block.type}`)}</b>
        {!["image", "video", "audio", "scene3d", "poll"].includes(block.type) && <>
          <button type="button" className="h-btn h-btn-0 h-btn-i" title={w.smaller} aria-label={w.smaller} onClick={() => size(-2)}>A−</button>
          <button type="button" className="h-btn h-btn-0 h-btn-i" title={w.larger} aria-label={w.larger} onClick={() => size(2)}>A+</button>
          {block.font_size && <button type="button" className="h-btn h-btn-0" title={w.fresh} onClick={() => size(0)}>{block.font_size} px</button>}
        </>}
        {draft.blocks.length > 1 && draft.layout !== "freeform" && <>
          <button type="button" className="h-btn h-btn-0 h-btn-i" title={w.up} aria-label={w.up} disabled={chosen === 0} onClick={() => moveBlock(chosen, -1)}><Ic d="up" /></button>
          <button type="button" className="h-btn h-btn-0 h-btn-i" title={w.down} aria-label={w.down} disabled={chosen === draft.blocks.length - 1} onClick={() => moveBlock(chosen, 1)}><Ic d="down" /></button>
        </>}
        <button type="button" className="h-btn h-btn-0 h-btn-i" title={`${w.remove} (Supr)`} aria-label={w.remove} onClick={() => removeBlock(chosen)}><Ic d="trash" /></button>
      </div>}
    </div>
    <section ref={notes} className="notas" aria-label={t("notes")} style={height ? { "--alto-notas": height } : undefined}>
      <div className="tirador" title={w.resize} onPointerDown={tall} />
      <header>{t("notes")}<small>{seconds ? w.time.replace("{t}", minutes(seconds)) : w.noTime}</small></header>
      <textarea {...place("notes")} value={draft.notes} disabled={off} aria-label={t("notes")} onChange={set("notes")} placeholder={t("notes_ph")} />
      <FamilyLinksOf text={draft.notes} label={t("family_links_in_notes")} />
    </section>
    {inspectorBox && createPortal(inspector, inspectorBox)}
  </>;
}
