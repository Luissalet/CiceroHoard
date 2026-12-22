import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api } from "./api.js";
import { initialLang, makeT, saveLang } from "./i18n.js";
import { useAsync } from "./components/ui.jsx";
import { FamilyRouteError } from "./components/FamilyArrival.jsx";
import Shell from "./components/Shell.jsx";
import Decks from "./pages/Decks.jsx";
import Deck from "./pages/Deck.jsx";
import Preview from "./pages/Preview.jsx";
import Settings from "./pages/Settings.jsx";
import ThemeDetail from "./pages/deck/ThemeDetail.jsx";
import Presenter from './pages/Presenter.jsx';
import FaustusCopilot from './components/FaustusCopilot.jsx';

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
  return <div className="h-toast h-suelto aviso-flotante" role="status" onClick={onClose}>{message}</div>;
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

const LOOK = "hoard.theme";
function readLook() {
  try { return window.localStorage.getItem(LOOK) || "dark"; } catch { return "dark"; }
}

export default function App() {
  const route = useHashRoute();
  const [lang, setLang] = useState(initialLang);
  const t = useMemo(() => makeT(lang), [lang]);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState(null);
  const [look, setLook] = useState(readLook);

  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  useEffect(() => { document.documentElement.dataset.theme = look; }, [look]);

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
    const timer = setInterval(() => { if (!document.hidden) refresh(); }, 20000);
    return () => clearInterval(timer);
  }, [refresh]);

  const notify = useCallback((message) => setToast(String(message)), []);
  const switchLang = useCallback(() => setLang((now) => { const next = now === "es" ? "en" : "es"; saveLang(next); return next; }), []);
  const shade = useCallback(() => setLook((now) => {
    const next = now === "light" ? "dark" : "light";
    try { window.localStorage.setItem(LOOK, next); } catch { /* a private window */ }
    return next;
  }), []);
  const value = useMemo(() => ({ health, refresh, notify, t, lang, error, switchLang, shade, dark: look !== "light" }),
    [health, refresh, notify, t, lang, error, switchLang, shade, look]);

  const plain = (title, body) => <Shell title={title && <h1 className="nombre">{title}</h1>}><div className="h-rueda hoja-ancha">{body}</div></Shell>;
  let body;
  if (route.page === "deck" && route.id) body = <Deck key={route.id} deckId={route.id} tab={route.tab} query={route.query} />;
  else if (route.page === "preview" && route.id) body = <Preview key={route.id} deckId={route.id} query={route.query} />;
  else if (["source", "slide"].includes(route.page) && route.id) body = plain(null, <DeckItemJump key={`${route.page}/${route.id}`} kind={route.page} id={route.id} query={route.query} />);
  else if (route.page === "theme" && route.id) body = plain(t("tab_theme"), <ThemeDetail key={route.id} id={route.id} />);
  else if (route.page === "settings") body = plain(t("nav_settings"), <Settings />);
  else if (route.page === 'presenter' && route.id) body = <Presenter key={route.id} deckId={route.id} query={route.query} />;
  else body = <Decks query={route.query} />;

  return (
    <AppContext.Provider value={value}>
      <a href="#main" className="skip-link" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}>{t("skip_to_content")}</a>
      {body}
      <Toast message={toast} onClose={() => setToast(null)} />
      {route.page !== 'presenter' && <FaustusCopilot deckId={route.page === 'deck' ? route.id : null} lang={lang} onChanged={refresh} />}
    </AppContext.Provider>
  );
}
