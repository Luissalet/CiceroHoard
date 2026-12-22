import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { go, useApp } from "../App.jsx";
import { DeckContext } from "../components/deckContext.js";
import { useDeckPlace } from "../components/deckPlace.js";
import Shell from "../components/Shell.jsx";
import { useGestures } from "../components/gestures.js";
import { FamilyRouteError, familyAddress, useFamilyArrival } from "../components/FamilyArrival.jsx";
import { refreshProposals, useProposalEvent, useProposalMarks, useProposals } from "../components/Proposals.jsx";
import { Busy, Empty, Ic, Tabs, panelId, tabId } from "../components/ui.jsx";
import { STATUS_CHIP, approvedCount } from "../format.js";
import Brief from "./deck/Brief.jsx";
import Outline from "./deck/Outline.jsx";
import Slides from "./deck/Slides.jsx";
import Review from "./deck/Review.jsx";
import Theme from "./deck/Theme.jsx";
import Export from "./deck/Export.jsx";
import Versions, { countOf, versionWords } from "./deck/Versions.jsx";
import VisualLab from './deck/VisualLab.jsx';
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
  const saveRef = useRef(null);                         // how the open editor saves, when it can do it without asking
  const [view, setView] = useState(null);               // on a phone, the side column that is on screen
  const [sideBox, setSideBox] = useState(null);
  const [inspectorBox, setInspectorBox] = useState(null);
  const headingRef = useRef(null);
  const bodyRef = useRef(null);
  const proposals = useProposals(deckId);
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
  // the versions of this presentation, or what is new in the one it follows; asked again when it is saved and on coming back
  const [versions, setVersions] = useState(null);
  const reloadVersions = useCallback(() => { api.versionState(deckId).then(setVersions, () => {}); }, [deckId]);
  const undecided = proposals?.pending.length || 0;
  useEffect(() => { reloadVersions(); }, [reloadVersions, deck?.updated_at, undecided]);
  useEffect(() => {
    window.addEventListener("focus", reloadVersions);
    return () => window.removeEventListener("focus", reloadVersions);
  }, [reloadVersions]);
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
  // A proposed change that is kept or taken back has already been written: read the presentation again.
  useProposalEvent("applied", deckId, () => { if (!dirtyRef.current) void reload(); else notify(t("copilot_saved_changes")); });
  useProposalMarks(bodyRef, deck ? deckId : "", lang);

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

  const active = TAB_KEYS.includes(tab) ? tab : "brief";
  useDeckPlace({ deckId, deck, tab, active, query, lang });
  useEffect(() => { setView(null); }, [active]);

  const confirmDiscard = useCallback(() => !dirtyRef.current || window.confirm(t("discard_confirm")), [t]);
  // Leaving a slide keeps what was written on it; what cannot be saved (a form, a slide that is gone, no server) asks first.
  const leave = useCallback(async () => {
    if (!dirtyRef.current) return true;
    if (busyRef.current) return false;
    return saveRef.current && await saveRef.current() === true || confirmDiscard();
  }, [confirmDiscard]);
  const changeTab = async (key) => { if (await leave()) go(`deck/${deckId}/${key}`); };

  const value = useMemo(() => ({
    deckId, deck, setDeck, reload, run, busy, error, setError, dirtyRef, query, noteGenerator, confirmDiscard,
    rehearsalOptions, setRehearsalOptions, proposals, leave, saveRef, sideBox, inspectorBox, setView, versions, reloadVersions,
  }), [deckId, deck, reload, run, busy, error, query, noteGenerator, confirmDiscard, rehearsalOptions, proposals, leave, sideBox, inspectorBox, versions, reloadVersions]);

  const say = (es, en) => (lang === "en" ? en : es);
  useGestures("deck", {
    actions: deck ? [
      ...TAB_KEYS.map((key) => ({ id: `cicero-tab-${key}`, title: t(`tab_${key}`), group: deck.title, icon: "go", when: (things) => !things.length || things[0].id === deckId, run: () => changeTab(key) })),
      { id: "cicero-present", title: t("present_live"), icon: "play", keys: "F5", when: (things) => !things.length || things[0].id === deckId, run: () => present() },
    ] : [],
  });
  const following = versions?.version_of;
  const w = versionWords[lang] || versionWords.es;
  const bringChanges = async () => {
    if (!await leave()) return;
    const made = await run(t("busy_loading"), () => api.versionUpdate(deckId, { direction: "from_original" }));
    if (!made) return;
    reloadVersions();
    await refreshProposals(deckId);
    const first = following?.changed[0]?.slide_id;
    if (made.proposal) go(`deck/${deckId}/slides${first ? `?slide=${encodeURIComponent(first)}` : ""}`); else notify(w.nothing);
  };
  const present = async () => { if (await leave()) window.open(`/#/presenter/${encodeURIComponent(deckId)}`, "_blank", "noopener"); };
  const latestPresent = useRef(present);
  latestPresent.current = present;
  useEffect(() => {
    const key = (event) => { if (event.key === "F5" && !event.ctrlKey && !event.shiftKey) { event.preventDefault(); void latestPresent.current(); } };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  const copyAddress = async () => {
    try { await navigator.clipboard.writeText(familyAddress("deck", deckId)); notify(t("family_address_copied")); } catch { notify(t("family_copy_error")); }
  };

  const Body = TAB_COMPONENTS[active];

  if (loadError) return <Shell>{query.has("family") ? <div className="hoja-ancha"><FamilyRouteError error={loadError} retry={reload} /></div>
    : <Empty><b>{loadError.code === "network" ? t("network_error") : loadError.message}</b><a className="btn" href="#/decks">{t("back_to_decks")}</a></Empty>}</Shell>;
  if (!deck) return <Shell><div className="help p-4" role="status">{t("loading")}</div></Shell>;

  const slides = deck.slides || [];
  const tabs = [
    { key: "brief", label: t("tab_brief"), badge: (deck.sources || []).length || null },
    { key: "outline", label: t("tab_outline"), badge: (deck.outline || []).length || null },
    { key: "slides", label: t("tab_slides"), badge: slides.length || null },
    { key: "review", label: t("tab_review") },
    { key: "rehearsal", label: t("tab_rehearsal") },
    { key: "theme", label: t("tab_theme") },
    { key: "versions", label: t("tab_versions"), badge: versions?.versions.length || null },
    { key: "export", label: t("tab_export") },
    { key: "lab", label: t("tab_lab") },
  ];
  const noModel = !deck.model_used && (deck.outline || []).length > 0;
  const proposed = proposals?.pending.length || 0;
  const whole = active === "slides" && slides.length > 0;      // the slides fill the window; the rest is a page that scrolls

  return (
    <DeckContext.Provider value={value}>
      <Shell view={view} onView={setView}
        title={<h1 ref={headingRef} tabIndex={-1} className="nombre" title={deck.title} data-hoard-thing={familyAddress("deck", deckId)} data-hoard-type="deck">{deck.title}</h1>}
        tabs={<Tabs className="h-tabs pestanas" tabs={tabs} active={active} onChange={changeTab} label={t("deck_sections")} />}
        bar={<>
          <button type="button" className="h-btn h-btn-0 no-movil" disabled={!slides.length} onClick={async () => { if (await leave()) go(`preview/${deckId}`); }}>{t("preview_deck")}</button>
          <button type="button" className="h-btn" disabled={!slides.length} onClick={present}><Ic d="play" />{t("present_live")}</button>
        </>}
        menu={[
          { label: t("preview_deck"), disabled: !slides.length, run: async () => { if (await leave()) go(`preview/${deckId}`); } },
          { label: t("family_copy_address"), run: copyAddress },
        ]}
        side={whole ? <div ref={setSideBox} className="contents" /> : null} sideLabel={t("slides_strip")}
        inspector={whole ? <div ref={setInspectorBox} className="contents" /> : null} inspectorLabel={say("Diapositiva", "Slide")}
        status={<>
          <span className={STATUS_CHIP[deck.status] || "chip"}>{t(`status_${deck.status}`)}</span>
          <span>{t("slides_approved", { a: approvedCount(deck), n: slides.length })}</span>
          <span>{deck.language === "en" ? t("lang_en") : t("lang_es")}</span>
          {deck.model_used && <span title={t("model_used_help")}>{t("model_chip", { model: deck.model_used })}</span>}
          {noModel && <span title={t("fallback_help")}>{t("fallback_chip")}</span>}
          {generator && <span role="status">{generator.fallback ? t("gen_done_fallback", { what: generator.what }) : t("gen_done_model", { what: generator.what, model: generator.model || "" })}</span>}
        </>}>
        {proposed > 0 && active !== "slides" && (
          <div className="h-aviso" role="status">
            <span className="h-crece">{proposed === 1 ? t("proposal_left_one") : t("proposal_left", { n: proposed })}</span>
            <button type="button" className="h-btn h-btn-0 h-btn-s" onClick={() => changeTab("slides")}>{t("proposal_see")}</button>
          </div>
        )}
        {following && !following.lost && active !== "versions" && following.waiting === 0 && (following.behind > 0 || following.theme_changed) && (
          <div className="h-aviso" role="status">
            <span className="h-crece">{w.bar}: {following.title}{following.behind > 0 && `, ${countOf(w, "behind", following.behind)}`}</span>
            <button type="button" className="h-btn h-btn-0 h-btn-s" disabled={!!busy} onClick={bringChanges}>{w.bring}</button>
          </div>
        )}
        {error && (
          <div className="h-aviso" style={{ background: "var(--hoard-peligro-velo)" }} role="alert">
            <span className="h-crece">{error.message}</span>
            <button type="button" className="h-btn h-btn-0 h-btn-s" onClick={() => setError(null)}>{t("dismiss")}</button>
          </div>
        )}
        <div ref={bodyRef} role="tabpanel" id={panelId(active)} aria-labelledby={tabId(active)} tabIndex={-1}
          className={whole ? "taller" : "h-rueda hoja-ancha"}>
          {!whole && deck.template && active !== "theme" && active !== "export" && <p className="help mb-2">{t("template_preview_help")}</p>}
          {!whole && <Busy label={busy} />}
          <Body />
        </div>
      </Shell>
    </DeckContext.Provider>
  );
}
