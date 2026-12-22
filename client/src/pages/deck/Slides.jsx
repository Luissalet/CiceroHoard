import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "../../api.js";
import { goReplace, useApp } from "../../App.jsx";
import { useDeck } from "../../components/deckContext.js";
import { FamilyRouteError, useFamilyArrival } from "../../components/FamilyArrival.jsx";
import { slideOf, useProposalEvent } from "../../components/Proposals.jsx";
import SlideFrame from "../../components/SlideFrame.jsx";
import { Empty, Ic, Menu } from "../../components/ui.jsx";
import { LAYOUTS } from "../../format.js";
import SlideEditor from "./SlideEditor.jsx";
import { useOriginals } from "../../components/Embeds.jsx";

export const selectSlide = (deckId, slideId) => goReplace(`deck/${deckId}/slides${slideId ? `?slide=${encodeURIComponent(slideId)}` : ""}`);

export default function Slides() {
  const { t } = useApp();
  const { deckId, deck, setDeck, reload, run, busy, query, leave, noteGenerator, proposals, sideBox, setView } = useDeck();
  const [changed, setChanged] = useState(true);        // the preview shows the slide with its proposed changes
  const [ghost, setGhost] = useState(null);             // a proposed new slide that is being looked at
  const slides = (deck.slides || []).slice().sort((a, b) => a.position - b.position);
  const wanted = query.get("slide");
  const exactIndex = slides.findIndex((s) => s.id === wanted);
  const index = Math.max(0, exactIndex);
  const slide = slides[index];
  const arrival = query.has("family") && wanted ? query : null;
  const previewRef = useRef(null);
  useFamilyArrival(previewRef, exactIndex < 0 ? null : arrival, slide?.title || t("untitled"));
  useOriginals(deckId, slides.some((s) => s.blocks?.some((b) => b.embed)));
  const off = !!busy;

  const strip = useRef(null);
  const [drop, setDrop] = useState(null);               // { id, side } while a slide is being moved in the strip
  const select = async (id) => { setGhost(null); if (slide && id && id !== slide.id && await leave()) selectSlide(deckId, id); };
  const step = (d) => select(slides[index + d]?.id);
  useEffect(() => { strip.current?.querySelector('[aria-current="true"]')?.scrollIntoView({ block: "nearest" }); }, [slide?.id, sideBox]);

  // choosing a change opens its slide; a slide that is only proposed is shown as it would be
  useProposalEvent("select", deckId, ({ change }) => {
    const id = slideOf(change);
    if (!id) return;
    if (slides.some((s) => s.id === id)) select(id);
    else if (change.op === "insert") { setGhost(change); setChanged(true); }
  });
  const ofGhost = ghost && proposals?.pending.find((c) => c.id === ghost.id);
  useEffect(() => { if (ghost && proposals && !ofGhost) setGhost(null); }, [ghost, proposals, ofGhost]);
  const proposalOf = (id) => proposals?.proposals.find((p) => p.changes.some((c) => c.status === "pending" && slideOf(c) === id));
  const branch = proposalOf(ofGhost ? slideOf(ofGhost) : slide?.id);
  const seen = branch ? `${branch.updated_at}.${branch.counts.pending}.${slide?.revision ?? 0}` : "";

  const place = async (id, at) => {
    if (!await leave()) return;
    const order = slides.map((s) => s.id).filter((one) => one !== id);
    order.splice(at, 0, id);
    if (order.every((one, i) => one === slides[i].id)) return;
    await run(t("busy_saving"), async () => {
      const res = await api.slidesReorder(deckId, order);
      setDeck(res.deck || res);
      return true;
    });
  };
  const add = async (layout) => {
    if (!await leave()) return;
    const created = await run(t("busy_adding"), async () => {
      const res = await api.slideAdd(deckId, { after_id: slide ? slide.id : null, layout });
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
      <Empty>
        <b>{t("slides_empty")}</b>
        <div className="flex flex-wrap gap-2">
          {hasOutline && <button type="button" className="btn btn-primary" disabled={off} onClick={generateFromOutline}>{t("slides_generate")}</button>}
          <Menu label={t("slide_add")} text={t("slide_add")} icon="plus" className="h-btn" disabled={off} items={LAYOUTS.map((l) => ({ label: t(`layout_${l}`), run: () => add(l) }))} />
          <a className="btn" href={`#/deck/${deckId}/outline`}>{t("tab_outline")}</a>
        </div>
      </Empty>
    );
  }

  const approvedLabel = (s) => (s.status === "approved" ? t("slide_status_approved") : t("slide_status_draft"));
  const onStrip = (event) => {
    const d = { ArrowDown: 1, ArrowUp: -1, PageDown: 1, PageUp: -1 }[event.key];
    if (!d) return;
    event.preventDefault();
    if (event.altKey) void place(slide.id, Math.max(0, index + d)); else void step(d);
  };
  const over = (event, id) => {
    if (!event.dataTransfer.types.includes("application/x-cicero-slide")) return;
    event.preventDefault();
    const r = event.currentTarget.getBoundingClientRect();
    const side = event.clientY < r.top + r.height / 2 ? "before" : "after";
    if (drop?.id !== id || drop.side !== side) setDrop({ id, side });
  };
  const dropped = (event) => {
    const id = event.dataTransfer.getData("application/x-cicero-slide");
    if (!id || !drop) return;
    event.preventDefault();
    const rest = slides.filter((s) => s.id !== id);
    const at = rest.findIndex((s) => s.id === drop.id);
    setDrop(null);
    if (at >= 0) void place(id, at + (drop.side === "after" ? 1 : 0));
  };
  const strips = (
    <nav aria-label={t("slides_strip")} ref={strip}>
      <ol className="tira" onKeyDown={onStrip}>
        {slides.map((s, i) => (
          <li key={s.id} data-proposal-path={`slides/${s.id}`} draggable={!off} data-drop={drop?.id === s.id ? drop.side : undefined}
            onDragStart={(e) => { e.dataTransfer.setData("application/x-cicero-slide", s.id); e.dataTransfer.effectAllowed = "move"; }}
            onDragOver={(e) => over(e, s.id)} onDrop={dropped} onDragEnd={() => setDrop(null)}>
            <span aria-hidden="true">{i + 1}{s.status === "approved" && <Ic d="ok" />}</span>
            <SlideFrame inert deckId={deckId} slide={s} theme={deck.theme} />
            <button type="button" tabIndex={s.id === slide.id ? 0 : -1} aria-current={s.id === slide.id ? "true" : undefined} title={s.title || t("untitled")}
              aria-label={t("slide_go", { n: i + 1, title: s.title || t("untitled"), status: approvedLabel(s) })} onClick={() => { void select(s.id); setView(null); }} />
          </li>
        ))}
      </ol>
      <Menu label={t("slide_add_after")} text={t("slide_add")} icon="plus" className="h-fila" disabled={off} items={LAYOUTS.map((l) => ({ label: t(`layout_${l}`), run: () => add(l) }))} />
    </nav>
  );
  const proposal = branch && {
    ghost: !!ofGhost, changed, setChanged, back: () => setGhost(null),
    src: ofGhost || changed ? api.slideProposalUrl(deckId, ofGhost ? slideOf(ofGhost) : slide.id, branch.id, seen) : null,
  };
  return <>
    {sideBox && createPortal(strips, sideBox)}
    <SlideEditor key={slide.id} slide={slide} index={index} total={slides.length} deskRef={previewRef} proposal={proposal} onStep={step} onPlace={(at) => place(slide.id, at)}
      onDeleted={afterDelete} onDuplicated={(id) => selectSlide(deckId, id)} />
  </>;
}
