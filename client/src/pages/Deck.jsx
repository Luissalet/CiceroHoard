import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { go, useApp } from "../App.jsx";
import { DeckContext } from "../components/deckContext.js";
import { CopyFamilyAddress, FamilyRouteError, useFamilyArrival, familyAddress } from "../components/FamilyArrival.jsx";
import { Busy, Empty, Tabs, panelId, tabId } from "../components/ui.jsx";
import { STATUS_CHIP } from "../format.js";
import Brief from "./deck/Brief.jsx";
import Outline from "./deck/Outline.jsx";
import Slides from "./deck/Slides.jsx";
import Review from "./deck/Review.jsx";
import Theme from "./deck/Theme.jsx";
import Export from "./deck/Export.jsx";
import VisualLab from './deck/VisualLab.jsx';
import Versions, { countOf, versionWords } from './deck/Versions.jsx';
import ProposalPanel, { slideOf, useProposals } from '../components/Proposals.jsx';
import Rehearsal from './deck/Rehearsal.jsx';

const TAB_COMPONENTS = { brief: Brief, outline: Outline, slides: Slides, review: Review, rehearsal: Rehearsal, theme: Theme, versions: Versions, export: Export,lab:VisualLab };
const TAB_KEYS = Object.keys(TAB_COMPONENTS);

export default function Deck({ deckId, tab, query }) {
  const { t, lang, notify, refresh } = useApp();
  const [deck, setDeck] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [generator, setGenerator] = useState(null);
  const [rehearsalOptions, setRehearsalOptions] = useState(null);
  const busyRef = useRef(null);
  const dirtyRef = useRef(false);
  const saveRef = useRef(null);
  const discardedRef = useRef(false);
  const headingRef = useRef(null);
  const arrival = query.has("family") && !query.has("source") && !query.has("slide") ? query : null;
  useFamilyArrival(headingRef, arrival, deck?.title);

  const reload = useCallback(async () => {
    try {
      const data = await api.deck(deckId);
      setDeck(data.deck || data);
      setLoadError(null);
    } catch (e) {
      setLoadError(e);
    }
  }, [deckId]);
  useEffect(() => { reload(); }, [reload]);
  useEffect(() => {
    const context = event => {
      if (event.detail.deckId === deckId) event.detail.editor = { unsaved_changes: dirtyRef.current };
    };
    window.addEventListener('cicero:context-request', context);
    return () => window.removeEventListener('cicero:context-request', context);
  }, [deckId]);
  useEffect(() => {
    const changed = () => {
      if (!dirtyRef.current) void reload();
      else notify(t('copilot_saved_changes'));
    };
    window.addEventListener('cicero:copilot-updated', changed);
    return () => window.removeEventListener('cicero:copilot-updated', changed);
  }, [reload, notify, t]);

  // One long operation at a time: buttons read `busy` and disable themselves.
  const run = useCallback(async (label, fn) => {
    if (busyRef.current) return undefined;
    busyRef.current = label;
    setBusy(label);
    setError(null);
    try {
      return await fn();
    } catch (e) {
      setError({ message: e.code === "network" ? t("network_error") : e.message, code: e.code });
      return undefined;
    } finally {
      busyRef.current = null;
      setBusy(null);
    }
  }, [t]);

  // Generation answers carry `generator` ("fallback" when no model was reachable) and the deck's `model_used`.
  const noteGenerator = useCallback((res, what, modelUsed) => {
    const fallback = res?.generator === "fallback" || (res?.generator === undefined && !modelUsed);
    const model = res?.model_used || modelUsed || (res?.generator && res.generator !== "fallback" && res.generator !== "model" ? res.generator : null);
    setGenerator({ fallback, model, what });
    notify(fallback ? t("gen_done_fallback", { what }) : t("gen_done_model", { what, model: model || "" }));
  }, [notify, t]);

  useEffect(() => {
    const onBefore = (event) => {
      if (dirtyRef.current) { event.preventDefault(); event.returnValue = ""; }
    };
    window.addEventListener("beforeunload", onBefore);
    return () => window.removeEventListener("beforeunload", onBefore);
  }, []);

  // what an assistant proposes; ?proposal= brings the person to it, decided or not
  const wanted = query.get("proposal");
  const proposals = useProposals(deckId, wanted);
  const proposalsRef = useRef(null);
  const reached = useRef("");
  useEffect(() => {
    if (!wanted || reached.current === wanted || !proposalsRef.current || !deck) return;
    reached.current = wanted;
    proposalsRef.current.scrollIntoView({ block: "start" });
    proposalsRef.current.focus({ preventScroll: true });
  });
  // the versions of this presentation, or what is new in the one it follows; asked again when it is saved and on coming back
  const [versions, setVersions] = useState(null);
  const reloadVersions = useCallback(() => { api.versions(deckId).then(setVersions, () => {}); }, [deckId]);
  const undecided = proposals.pending.length;
  useEffect(() => { reloadVersions(); }, [reloadVersions, deck?.updated_at, undecided]);
  useEffect(() => {
    window.addEventListener("focus", reloadVersions);
    return () => window.removeEventListener("focus", reloadVersions);
  }, [reloadVersions]);

  const active = TAB_KEYS.includes(tab) ? tab : "brief";
  useEffect(() => { if (!wanted) window.scrollTo(0, 0); }, [active]);

  const confirmDiscard = useCallback(() => !dirtyRef.current || (discardedRef.current = window.confirm(t("discard_confirm"))), [t]);
  // Before going elsewhere: what can be saved is saved (staying if it cannot), and the rest asks.
  const leave = useCallback(async () => {
    if (!dirtyRef.current) return true;
    if (saveRef.current) return (await saveRef.current()) === true;
    return (discardedRef.current = window.confirm(t("discard_confirm")));
  }, [t]);
  const changeTab = async (key) => { if (await leave()) go(`deck/${deckId}/${key}`); };

  // F5 opens the presenter console in its own window, as in other slide editors.
  const slideCount = deck?.slides?.length || 0;
  useEffect(() => {
    if (!slideCount) return;
    const key = async (event) => {
      if (event.key !== "F5" || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (await leave()) window.open(`/#/presenter/${encodeURIComponent(deckId)}`, "_blank", "noopener");
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [deckId, slideCount, leave]);

  const value = useMemo(() => ({
    deckId, deck, setDeck, reload, run, busy, error, setError, dirtyRef, saveRef, discardedRef, leave, query, noteGenerator, confirmDiscard,
    rehearsalOptions, setRehearsalOptions, proposals, versions, reloadVersions,
  }), [deckId, deck, reload, run, busy, error, query, noteGenerator, confirmDiscard, leave, rehearsalOptions, proposals, versions, reloadVersions]);

  const Body = TAB_COMPONENTS[active];
  const following = versions?.version_of;
  const w = versionWords[lang] || versionWords.es;
  const bringChanges = async () => {
    if (!(await leave())) return;
    void run(t("loading"), async () => {
      const made = await api.versionUpdate(deckId, { direction: "from_original" });
      reloadVersions();
      await proposals.reload();
      if (made.proposal) go(`deck/${deckId}/slides?proposal=${made.proposal.id}`); else notify(w.nothing);
      return true;
    });
  };
  const seeChange = async (change) => { if (await leave()) go(`deck/${deckId}/slides?slide=${encodeURIComponent(slideOf(change))}${wanted ? `&proposal=${wanted}` : ""}`); };
  const applied = async () => { if (!dirtyRef.current) await reload(); else notify(t("copilot_saved_changes")); reloadVersions(); refresh(); };

  if (loadError) return query.has("family") ? <FamilyRouteError error={loadError} retry={reload} />
    : <Empty>{loadError.code === "network" ? t("network_error") : loadError.message} <a href="#/decks">{t("back_to_decks")}</a></Empty>;
  if (!deck) return <div className="help" role="status">{t("loading")}</div>;

  const slides = deck.slides || [];
  const tabs = [
    { key: "brief", label: t("tab_brief"), badge: (deck.sources || []).length || null },
    { key: "outline", label: t("tab_outline"), badge: (deck.outline || []).length || null },
    { key: "slides", label: t("tab_slides"), badge: slides.length || null },
    { key: "review", label: t("tab_review") },
    { key: "rehearsal", label: t("tab_rehearsal") },
    { key: "theme", label: t("tab_theme") },
    { key: "versions", label: w.tab, badge: versions?.versions?.length || null },
    { key: "export", label: t("tab_export") },
    { key: "lab", label: t("tab_lab") },
  ];
  const noModel = !deck.model_used && (deck.outline || []).length > 0;

  return (
    <DeckContext.Provider value={value}>
      <div className="space-y-4">
        <div>
          <a href="#/decks" className="help">← {t("nav_decks")}</a>
          <div className="mt-1 flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <h1 ref={headingRef} tabIndex={-1} className="text-[22px] font-semibold [overflow-wrap:anywhere]" data-hoard-thing={familyAddress("deck", deckId)} data-hoard-type="deck" data-hoard-title={deck.title} data-hoard-drag="off">{deck.title}</h1>
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <span className={STATUS_CHIP[deck.status] || "chip"}>{t(`status_${deck.status}`)}</span>
                <span className="chip">{deck.language === "en" ? t("lang_en") : t("lang_es")}</span>
                <span className="chip num">{t("slides_count", { n: slides.length })}</span>
                {deck.model_used && <span className="chip chip-accent" title={t("model_used_help")}>{t("model_chip", { model: deck.model_used })}</span>}
                {noModel && <span className="chip chip-amber" title={t("fallback_help")}>{t("fallback_chip")}</span>}
              </div>
              {generator && <p className="help mt-1" role="status">{generator.fallback ? t("gen_done_fallback", { what: generator.what }) : t("gen_done_model", { what: generator.what, model: generator.model || "" })}</p>}
            </div>
            <div className="flex flex-wrap gap-2">
              <CopyFamilyAddress kind="deck" id={deckId} />
              <a
              className="btn"
              href={slides.length ? `#/preview/${deckId}` : undefined}
              aria-disabled={slides.length ? undefined : "true"}
              onClick={async (e) => { e.preventDefault(); if (slides.length && await leave()) go(`preview/${deckId}`); }}
            >
              {t("preview_deck")}
              </a>
            </div>
          </div>
        </div>
        <Tabs tabs={tabs} active={active} onChange={changeTab} label={t("deck_sections")} />
        {deck.template && active !== "theme" && active !== "export" && <p className="help">{t("template_preview_help")}</p>}
        <Busy label={busy} />
        {error && (
          <div className="flex items-start justify-between gap-3 rounded-md border p-3 text-[13px]" style={{ background: "var(--danger-bg)", borderColor: "#e5534b66" }} role="alert">
            <span>{error.message}</span>
            <button type="button" className="btn-link shrink-0" onClick={() => setError(null)}>{t("dismiss")}</button>
          </div>
        )}
        {following && !following.lost && active !== "versions" && following.waiting === 0 && (following.behind > 0 || following.theme_changed) && (
          <div className="panel flex flex-wrap items-center gap-2" role="status">
            <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">{w.bar}: {following.title}{following.behind > 0 && `, ${countOf(w, "behind", following.behind)}`}</span>
            <button type="button" className="btn btn-sm" disabled={!!busy} onClick={bringChanges}>{w.bring}</button>
          </div>
        )}
        <ProposalPanel deckId={deckId} proposals={proposals} onSee={seeChange} onApplied={applied} sectionRef={proposalsRef} />
        <div role="tabpanel" id={panelId(active)} aria-labelledby={tabId(active)} tabIndex={-1} className="pt-1 outline-none">
          <Body />
        </div>
      </div>
    </DeckContext.Provider>
  );
}
