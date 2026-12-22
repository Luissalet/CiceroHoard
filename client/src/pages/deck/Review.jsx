import React from "react";
import { api } from "../../api.js";
import { goReplace, useApp } from "../../App.jsx";
import { useDeck } from "../../components/deckContext.js";
import SlideFrame from "../../components/SlideFrame.jsx";
import { Empty, useAsync } from "../../components/ui.jsx";
import { approvedCount } from "../../format.js";
import VisualReview from "./VisualReview.jsx";
import DesignAudit, { AuditIssue } from "./DesignAudit.jsx";
import ConclusionTitles from "./ConclusionTitles.jsx";
import SlideSelection from "./SlideSelection.jsx";
const DeckEvidence = React.lazy(() => import("./DeckEvidence.jsx"));
const DataStatus = React.lazy(() => import("./DataStatus.jsx"));
const FigureRevisions = React.lazy(() => import("./FigureRevisions.jsx"));
const PendingFamilySends = React.lazy(() => import("./PendingFamilySends.jsx"));

export default function Review() {
  const { t, lang } = useApp();
  const { deckId, deck, run, busy, setDeck, query } = useDeck();
  const check = useAsync(() => api.check(deckId), [deckId, deck.updated_at]);
  const saved = useAsync(() => api.designAudit(deckId, lang), [deckId, deck.updated_at, deck.theme, lang]);
  const [fresh, setFresh] = React.useState(null);
  React.useEffect(() => setFresh(null), [deckId, saved.data]);
  const audit = fresh || saved.data?.audit || null;
  const slides = (deck.slides || []).slice().sort((a, b) => a.position - b.position);
  const issues = check.data?.issues || [];
  const design = (audit?.issues || []).filter((i) => i.scope !== "page");
  const pending = slides.length - approvedCount(deck);

  const groups = [];
  const general = [...issues.filter((i) => !i.slide_id), ...design.filter((i) => !i.slide_id)];
  if (general.length) groups.push({ key: "deck", title: t("review_general"), issues: general });
  slides.forEach((s, n) => {
    const own = [...issues.filter((i) => i.slide_id === s.id), ...design.filter((i) => i.slide_id === s.id)];
    if (own.length) groups.push({ key: s.id, slide: s, n: n + 1, title: s.title || t("untitled"), issues: own });
  });
  const warnings = issues.filter((i) => i.severity === "warning").length;

  const applyApproval = async (approved, slideIds) => {
    const result = await run(t("busy_saving"), async () => {
      const response = await fetch(`/api/decks/${encodeURIComponent(deckId)}/slides/approval`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ approved, slide_ids: slideIds }),
      });
      if (!response.ok) {
        throw new Error(lang === "es" ? "No se ha podido actualizar la revisión." : "Could not update the review.");
      }
      return response.json();
    });
    if (result) setDeck(result.deck);
  };
  const approveAll = () => applyApproval(true, slides.filter(slide => slide.status !== "approved").map(slide => slide.id));

  return (
    <div className="dos">
      <div className="min-w-0">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <button type="button" className="btn" disabled={!!busy || check.loading} onClick={check.reload}>{t("review_refresh")}</button>
        <button type="button" className="btn" disabled={!!busy || pending === 0} onClick={approveAll}>{t("approve_all", { n: pending })}</button>
        {!check.loading && !check.error && (
          <span className="help" role="status">{t("review_summary", { w: warnings, i: issues.length - warnings })}</span>
        )}
        {slides.length > 0 && <span className="help" role="status">{t("slides_approved", { a: slides.length - pending, n: slides.length })}</span>}
      </div>
      {check.error && <Empty>{check.error.message}</Empty>}
      {check.loading && !check.data && <div className="help" role="status">{t("loading")}</div>}
      {!check.loading && !check.error && issues.length === 0 && <Empty><b>{t("review_clean")}</b></Empty>}
      <ul className="repaso">
        {groups.map((g) => (
          <li key={g.key}>
            {g.slide ? <button type="button" className="block w-full cursor-pointer border-0 bg-transparent p-0" aria-label={`${t("review_go")}: ${g.n}. ${g.title}`}
              onClick={() => goReplace(`deck/${deckId}/slides?slide=${encodeURIComponent(g.slide.id)}`)}><SlideFrame inert deckId={deckId} slide={g.slide} theme={deck.theme} /></button> : <span />}
            <div className="min-w-0">
              <div className="mb-1.5 flex items-start justify-between gap-2">
                <h2 className="[overflow-wrap:anywhere]">{g.slide ? `${g.n}. ${g.title}` : g.title}</h2>
                {g.slide && <button type="button" className="h-btn h-btn-0 h-btn-s" onClick={() => goReplace(`deck/${deckId}/slides?slide=${encodeURIComponent(g.slide.id)}`)}>{t("review_go")}</button>}
              </div>
              <ul className="list-none space-y-1.5 p-0">
                {g.issues.map((issue, n) => issue.source === "design" ? <AuditIssue key={n} issue={issue} /> : (
                  <li key={n} className="flex items-start gap-2">
                    <span className={issue.severity === "warning" ? "chip chip-amber" : "chip"}>{t(`severity_${issue.severity}`)}</span>
                    <span className="min-w-0 [overflow-wrap:anywhere]">{issue.message}</span>
                  </li>
                ))}
              </ul>
            </div>
          </li>
        ))}
      </ul>
      </div>
      <div className="al-lado min-w-0">
      <React.Suspense fallback={<p className="help" role="status">{t("loading")}</p>}>
        <PendingFamilySends key={deckId} deckId={deckId} focus={query?.has("pending")} />
      </React.Suspense>
      {slides.length > 0 && <>
        <React.Suspense fallback={<p className="help" role="status">{t("loading")}</p>}>
          <DataStatus key={`data-${deckId}`} deckId={deckId} version={deck.updated_at} focus={query?.has("data")} />
          <DeckEvidence deckId={deckId} version={deck.updated_at} />
          <FigureRevisions key={deckId} deckId={deckId} version={deck.updated_at} />
        </React.Suspense>
        <SlideSelection key={deckId} slides={slides} onApproval={applyApproval} />
      </>}
      <ConclusionTitles onChanged={check.reload} />
      <DesignAudit deckId={deckId} audit={audit} setAudit={setFresh} loading={saved.loading} />
      <VisualReview />
      </div>
    </div>
  );
}
