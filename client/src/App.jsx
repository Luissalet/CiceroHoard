import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api } from "./api.js";
import { initialLang, makeT, saveLang } from "./i18n.js";
import { Icon, useAsync } from "./components/ui.jsx";
import { FamilyRouteError } from "./components/FamilyArrival.jsx";
import Decks from "./pages/Decks.jsx";
import Deck from "./pages/Deck.jsx";
import Preview from "./pages/Preview.jsx";
import Settings from "./pages/Settings.jsx";
import ThemeDetail from "./pages/deck/ThemeDetail.jsx";
import Presenter from './pages/Presenter.jsx';
import FaustusCopilot from './components/FaustusCopilot.jsx';

const NAV = [
  { path: "decks", key: "nav_decks", icon: "M3 5h18v11H3zM8 20h8M12 16v4" },
  { path: "settings", key: "nav_settings", icon: "M12 15a3 3 0 100-6 3 3 0 000 6zM19 12l2-1-1-3-2 .3-1.4-1.4.3-2-3-1-1 2h-2l-1-2-3 1 .3 2L6.8 7.3 5 7 4 10l2 1v2l-2 1 1 3 2-.3 1.4 1.4-.3 2 3 1 1-2h2l1 2 3-1-.3-2 1.4-1.4 2 .3 1-3-2-1z" },
];

const AppContext = createContext(null);
export const useApp = () => useContext(AppContext);

function useHashRoute() {
  const read = () => {
    const [path, query] = window.location.hash.replace(/^#\/?/, "").split("?");
    const parts = path.split("/");
    return { page: parts[0] || "decks", id: parts[1] || null, tab: parts[2] || null, query: new URLSearchParams(query || "") };
  };
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const onChange = () => setRoute(read());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

export const go = (path) => { window.location.hash = `#/${path}`; };
// Same as go() but without adding a history entry (slide selection, jumps).
export const goReplace = (path) => { window.location.replace(`${window.location.pathname}${window.location.search}#/${path}`); };

export function Toast({ message, onClose }) {
  useEffect(() => {
    if (!message) return undefined;
    const timer = setTimeout(onClose, 5000);
    return () => clearTimeout(timer);
  }, [message, onClose]);
  if (!message) return null;
  return <div className="toast" role="status" onClick={onClose}>{message}</div>;
}

function DeckItemJump({ kind, id, query }) {
  const { t } = useApp();
  const lookup = useAsync(() => kind === "source" ? api.sourceDeck(id) : api.slideDeck(id), [kind, id]);
  useEffect(() => {
    if (!lookup.data) return;
    const { deck_id, source_id, slide_id } = lookup.data;
    const next = new URLSearchParams({ family: "1", [kind]: String(source_id ?? slide_id) });
    if (kind === "source") for (const key of ["from", "to", "rows"]) if (query.has(key)) next.set(key, query.get(key));
    goReplace(`deck/${encodeURIComponent(deck_id)}/${kind === "source" ? "brief" : "slides"}?${next}`);
  }, [kind, lookup.data, query]);
  return lookup.error ? <FamilyRouteError error={lookup.error} retry={lookup.reload} />
    : <p className="help" role="status">{t("loading")}</p>;
}

export default function App() {
  const route = useHashRoute();
  const [lang, setLang] = useState(initialLang);
  const t = useMemo(() => makeT(lang), [lang]);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState(null);

  useEffect(() => { document.documentElement.lang = lang; }, [lang]);

  const refresh = useCallback(async () => {
    try {
      setHealth(await api.health());
      setError(null);
    } catch (e) {
      setError(e.code === "network" ? t("network_error") : e.message);
    }
  }, [t]);
  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 20000);
    return () => clearInterval(timer);
  }, [refresh]);

  const notify = useCallback((message) => setToast(String(message)), []);
  const value = useMemo(() => ({ health, refresh, notify, t, lang }), [health, refresh, notify, t, lang]);

  const switchLang = () => {
    const next = lang === "es" ? "en" : "es";
    saveLang(next);
    setLang(next);
  };
  const activeNav = ["deck", "preview", "source", "slide", "theme"].includes(route.page) ? "decks" : route.page;

  let body;
  if (route.page === "deck" && route.id) body = <Deck key={route.id} deckId={route.id} tab={route.tab} query={route.query} />;
  else if (route.page === "preview" && route.id) body = <Preview key={route.id} deckId={route.id} query={route.query} />;
  else if (["source", "slide"].includes(route.page) && route.id) body = <DeckItemJump key={`${route.page}/${route.id}`} kind={route.page} id={route.id} query={route.query} />;
  else if (route.page === "theme" && route.id) body = <ThemeDetail key={route.id} id={route.id} />;
  else if (route.page === "settings") body = <Settings />;
  else body = <Decks />;

  if(route.page==='presenter'&&route.id)return <AppContext.Provider value={value}><Presenter key={route.id} deckId={route.id} query={route.query}/><Toast message={toast} onClose={()=>setToast(null)}/></AppContext.Provider>;

  return (
    <AppContext.Provider value={value}>
      <a href="#main" className="skip-link" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}>{t("skip_to_content")}</a>
      <div className="min-h-dvh md:grid md:grid-cols-[208px_minmax(0,1fr)]">
        <aside className="sticky top-0 z-10 border-b md:h-dvh md:self-start md:border-b-0 md:border-r" style={{ background: "var(--sidebar)", borderColor: "var(--line)" }}>
          <div className="flex items-center gap-3 px-4 py-3 md:px-5 md:py-5">
            <img src="/icon-192.png" alt="" width="34" height="34" className="rounded-lg" onError={(e) => { e.currentTarget.style.visibility = "hidden"; }} />
            <div className="text-[15px] font-semibold leading-tight">Cicero's Hoard</div>
          </div>
          <nav aria-label={t("sections")} className="flex gap-1 overflow-x-auto px-3 pb-2 md:flex-col">
            {NAV.map((p) => (
              <a key={p.path} href={`#/${p.path}`} className="nav-link shrink-0 text-[13px]" aria-current={p.path === activeNav ? "page" : undefined}>
                <Icon d={p.icon} />
                {t(p.key)}
              </a>
            ))}
          </nav>
          <div className="hidden px-5 pt-4 md:block">
            {health && (
              <div className="help text-[11px]">
                {t("decks_word")}: {health.counts?.decks ?? 0}
              </div>
            )}
            <button type="button" className="btn btn-sm mt-4" onClick={switchLang}>{t("language")}</button>
          </div>
        </aside>
        <main id="main" tabIndex={-1} className="min-w-0 px-4 py-4 outline-none md:px-7 md:py-6">
          {error && (
            <div className="mb-4 rounded-md border p-3 text-[13px]" style={{ background: "var(--danger-bg)", borderColor: "#e5534b66" }} role="alert">
              {t("unreachable")}: {error}. <button type="button" className="btn-link" onClick={refresh}>{t("retry")}</button>
            </div>
          )}
          {body}
          <div className="mt-8 md:hidden">
            <button type="button" className="btn btn-sm" onClick={switchLang}>{t("language")}</button>
          </div>
        </main>
      </div>
      <Toast message={toast} onClose={() => setToast(null)} />
      <FaustusCopilot deckId={route.page === 'deck' ? route.id : null} lang={lang} onChanged={refresh} />
    </AppContext.Provider>
  );
}
