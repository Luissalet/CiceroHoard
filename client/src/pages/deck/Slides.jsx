import React, { useRef, useState } from "react";
import { api } from "../../api.js";
import { goReplace, useApp } from "../../App.jsx";
import { useDeck } from "../../components/deckContext.js";
import { CopyFamilyAddress, FamilyRouteError, useFamilyArrival } from "../../components/FamilyArrival.jsx";
import SlideFrame from "../../components/SlideFrame.jsx";
import { Empty } from "../../components/ui.jsx";
import { LAYOUTS } from "../../format.js";
import SlideEditor from "./SlideEditor.jsx";
import { useOriginals } from "../../components/Embeds.jsx";
import { slideOf } from "../../components/Proposals.jsx";

export const selectSlide = (deckId, slideId) => goReplace(`deck/${deckId}/slides${slideId ? `?slide=${encodeURIComponent(slideId)}` : ""}`);

export default function Slides() {
  const { t, lang } = useApp();
  const { deckId, deck, setDeck, reload, run, busy, query, leave, noteGenerator, proposals } = useDeck();
  const [stage, setStage] = useState(null);
  const [withChanges, setWithChanges] = useState(false);
  const [newLayout, setNewLayout] = useState("bullets");
  const slides = (deck.slides || []).slice().sort((a, b) => a.position - b.position);
  const wanted = query.get("slide");
  const exactIndex = slides.findIndex((s) => s.id === wanted);
  const index = Math.max(0, exactIndex);
  const slide = slides[index];
  const arrival = query.has("family") && wanted ? query : null;
  const previewRef = useRef(null);
  useFamilyArrival(previewRef, exactIndex < 0 ? null : arrival, slide?.title || t("untitled"));
  const off = !!busy;
  useOriginals(deckId, slides.some((s) => (s.blocks || []).some((b) => b.embed && b.embed.mode !== "fixed")), proposals.reload);
  // the changes that wait for this slide: it can be seen with them in place before deciding
  const waiting = slide ? proposals.pending.filter((c) => slideOf(c) === slide.id && c.op === "set") : [];
  const proposed = withChanges && waiting.length > 0;
  const views = lang === "en" ? { saved: "Saved", changed: "With the changes" } : { saved: "Guardada", changed: "Con los cambios" };

  const select = async (id) => { if (slide && id !== slide.id && await leave()) selectSlide(deckId, id); };

  const move = async (d) => {
    if (!(await leave())) return;
    const order = slides.map((s) => s.id);
    const j = index + d;
    [order[index], order[j]] = [order[j], order[index]];
    await run(t("busy_saving"), async () => {
      const res = await api.slidesReorder(deckId, order);
      setDeck(res.deck || res);
      return true;
    });
  };
  // Drag a thumbnail to another place, or Alt+arrows on the focused one.
  const [drop, setDrop] = useState(null);
  const place = async (id, at) => {
    const order = slides.map((s) => s.id).filter((one) => one !== id);
    order.splice(at, 0, id);
    if (order.every((one, i) => one === slides[i].id) || off || !(await leave())) return;
    await run(t("busy_saving"), async () => {
      const res = await api.slidesReorder(deckId, order);
      setDeck(res.deck || res);
      return true;
    });
  };
  const over = (event, id) => {
    if (!event.dataTransfer.types.includes("application/x-cicero-slide")) return;
    event.preventDefault();
    const r = event.currentTarget.getBoundingClientRect();
    const across = getComputedStyle(event.currentTarget.parentElement).flexDirection === "row";
    const side = (across ? event.clientX < r.left + r.width / 2 : event.clientY < r.top + r.height / 2) ? "before" : "after";
    if (drop?.id !== id || drop.side !== side) setDrop({ id, side });
  };
  const dropped = (event) => {
    const id = event.dataTransfer.getData("application/x-cicero-slide");
    if (!id || !drop) return;
    event.preventDefault();
    const at = slides.filter((s) => s.id !== id).findIndex((s) => s.id === drop.id);
    setDrop(null);
    if (at >= 0) void place(id, at + (drop.side === "after" ? 1 : 0));
  };
  const onStrip = (event, i) => {
    const d = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[event.key];
    if (!d || !event.altKey) return;
    event.preventDefault();
    const list = event.currentTarget.closest("ol");
    const id = slides[i].id;
    void place(id, Math.max(0, Math.min(slides.length - 1, i + d))).then(() => requestAnimationFrame(() => list?.querySelector(`[data-thumb="${CSS.escape(id)}"] .thumb-hit`)?.focus()));
  };
  const add = async () => {
    if (!(await leave())) return;
    const created = await run(t("busy_adding"), async () => {
      const res = await api.slideAdd(deckId, { after_id: slide ? slide.id : null, layout: newLayout });
      await reload();
      return res.slide || res;
    });
    if (created?.id) selectSlide(deckId, created.id);
  };
  const afterDelete = () => {
    const next = slides[index + 1] || slides[index - 1];
    selectSlide(deckId, next ? next.id : null);
  };

  const generateFromOutline = () => run(t("busy_slides"), async () => {
    const res = await api.slidesGenerate(deckId, false);
    const next = res.deck || res;
    setDeck(next);
    noteGenerator(res, t("what_slides"), next.model_used);
    return true;
  });

  if (arrival && exactIndex < 0) return <FamilyRouteError back={`#/deck/${deckId}/slides`} />;
  if (!slide) {
    const hasOutline = (deck.outline || []).length > 0;
    return (
      <div className="max-w-2xl space-y-3">
        <Empty>{t("slides_empty")}</Empty>
        {hasOutline && (
          <button type="button" className="btn btn-primary" disabled={off} onClick={generateFromOutline}>{t("slides_generate")}</button>
        )}
        <div className="flex flex-wrap items-end gap-2">
          <label className="block">
            <span className="label">{t("layout")}</span>
            <select className="field" value={newLayout} onChange={(e) => setNewLayout(e.target.value)}>
              {LAYOUTS.map((l) => <option key={l} value={l}>{t(`layout_${l}`)}</option>)}
            </select>
          </label>
          <button type="button" className={hasOutline ? "btn" : "btn btn-primary"} disabled={off} onClick={add}>{t("slide_add")}</button>
          <a className="btn" href={`#/deck/${deckId}/outline`}>{t("tab_outline")}</a>
        </div>
      </div>
    );
  }

  const approvedLabel = (s) => (s.status === "approved" ? t("slide_status_approved") : t("slide_status_draft"));
  return (
    <div className="slides-grid">
      <nav aria-label={t("slides_strip")} className="slides-nav">
        <ol className="thumb-strip">
          {slides.map((s, i) => (
            <li key={s.id} className="thumb" data-thumb={s.id} draggable={!off} data-drop={drop?.id === s.id ? drop.side : undefined}
              onDragStart={(e) => { e.dataTransfer.setData("application/x-cicero-slide", s.id); e.dataTransfer.effectAllowed = "move"; }}
              onDragOver={(e) => over(e, s.id)} onDrop={dropped} onDragEnd={() => setDrop(null)}>
              <SlideFrame inert deckId={deckId} slide={s} theme={deck.theme} />
              <div className="thumb-meta" aria-hidden="true">
                <span className="thumb-title"><span className="num">{i + 1}</span> · {s.title || t("untitled")}</span>
                <span className={s.status === "approved" ? "chip chip-ok" : "chip"}>{approvedLabel(s)}</span>
              </div>
              <button type="button" className="thumb-hit" aria-current={s.id === slide.id ? "true" : undefined} aria-label={t("slide_go", { n: i + 1, title: s.title || t("untitled"), status: approvedLabel(s) })} onClick={() => select(s.id)} onKeyDown={(e) => onStrip(e, i)} />
            </li>
          ))}
        </ol>
      </nav>

      <div ref={previewRef} tabIndex={-1} data-slide-id={slide.id} className="slides-preview min-w-0 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[13px] font-semibold num">{t("slide_of", { n: index + 1, total: slides.length })}</span>
          <span className={slide.status === "approved" ? "chip chip-ok" : "chip"}>{approvedLabel(slide)}</span>
          <CopyFamilyAddress kind="slide" id={slide.id} />
          <span className="ml-auto inline-flex gap-1">
            <button type="button" className="btn btn-sm" disabled={off || index === 0} onClick={() => move(-1)}>↑ {t("move_before")}</button>
            <button type="button" className="btn btn-sm" disabled={off || index === slides.length - 1} onClick={() => move(1)}>↓ {t("move_after")}</button>
          </span>
        </div>
        {waiting.length > 0 && <div className="flex flex-wrap gap-2">
          <button type="button" className={proposed ? "btn btn-sm" : "btn btn-sm btn-active"} aria-pressed={!proposed} onClick={() => setWithChanges(false)}>{views.saved}</button>
          <button type="button" className={proposed ? "btn btn-sm btn-active" : "btn btn-sm"} aria-pressed={proposed} onClick={() => setWithChanges(true)}>{views.changed}</button>
        </div>}
        {(deck.template || proposed) && <SlideFrame deckId={deckId} slide={slide} theme={deck.theme} title={t("slide_preview_title", { n: index + 1, title: slide.title || t("untitled") })}
          src={proposed ? api.slideProposalUrl(deckId, slide.id, waiting[0].proposal, waiting.length) : undefined} />}
        {!deck.template && <div ref={setStage} hidden={proposed} />}
        {deck.template && <p className="help">{t("preview_saved_note")}</p>}
        <div className="flex flex-wrap items-end gap-2">
          <label className="block">
            <span className="label">{t("layout")}</span>
            <select className="field" value={newLayout} disabled={off} onChange={(e) => setNewLayout(e.target.value)}>
              {LAYOUTS.map((l) => <option key={l} value={l}>{t(`layout_${l}`)}</option>)}
            </select>
          </label>
          <button type="button" className="btn" disabled={off} onClick={add}>+ {t("slide_add_after")}</button>
        </div>
      </div>

      <div className="slides-editor min-w-0">
        <SlideEditor key={`${slide.id}:${slide.revision}`} slide={slide} stage={stage} onDeleted={afterDelete} onDuplicated={(id) => selectSlide(deckId, id)} />
      </div>
    </div>
  );
}
