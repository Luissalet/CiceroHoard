import React from "react";
import { useApp } from "../App.jsx";
import { Ic, Menu } from "./ui.jsx";

/** The window of every page: bar, up to three columns and the line of state. On a phone, `view` brings a side column to the front. */
export default function Shell({ title, bar, tabs, menu = [], side, sideLabel, inspector, inspectorLabel, status, view, onView, children }) {
  const { t, lang, switchLang, shade, dark, error, refresh } = useApp();
  const missing = [!side && "lateral", !inspector && "inspector"].filter(Boolean).join(" ");
  return (
    <div className={tabs ? "h-app con-tabs" : "h-app"} data-sin={missing} data-ve={view || undefined}>
      <header className="h-barra h-arriba">
        {view && <button type="button" className="h-btn h-btn-0 h-btn-i movil" aria-label={t("back")} onClick={() => onView(null)}><Ic d="back" /></button>}
        {!view && side && <button type="button" className="h-btn h-btn-0 h-btn-i movil" aria-label={sideLabel} onClick={() => onView("lateral")}><Ic d="list" /></button>}
        <a className="marca" href="#/decks" aria-label="Cicero"><i className="h-canal" /><b>Cicero</b></a>
        {title}
        <span className="h-crece" />
        {bar}
        {!view && inspector && <button type="button" className="h-btn h-btn-0 h-btn-i movil" aria-label={inspectorLabel} onClick={() => onView("inspector")}><Ic d="sliders" /></button>}
        <Menu label={t("more")} items={[
          ...menu,
          menu.length > 0 && "-",
          { label: t("nav_settings"), run: () => { window.location.hash = "#/settings"; } },
          { label: dark ? t("look_light") : t("look_dark"), run: shade },
          { label: lang === "es" ? "English" : "Español", run: switchLang },
        ]} />
      </header>
      {tabs}
      {side && <aside className="h-lateral h-panel" aria-label={sideLabel}>{side}</aside>}
      <main id="main" tabIndex={-1} className="h-centro">
        {error && (
          <div className="h-aviso" role="alert">
            <span className="h-crece">{t("unreachable")}: {error}</span>
            <button type="button" className="h-btn h-btn-0 h-btn-s" onClick={refresh}>{t("retry")}</button>
          </div>
        )}
        {children}
      </main>
      {inspector && <aside className="h-inspector h-panel" aria-label={inspectorLabel}>{inspector}</aside>}
      {status && <footer className="h-estado h-barra h-abajo">{status}</footer>}
    </div>
  );
}
