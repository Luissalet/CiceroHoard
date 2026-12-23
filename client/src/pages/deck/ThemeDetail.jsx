import React, { useRef } from "react";
import { api } from "../../api.js";
import { useApp } from "../../App.jsx";
import { CopyFamilyAddress, FamilyRouteError, useFamilyArrival } from "../../components/FamilyArrival.jsx";
import { useAsync } from "../../components/ui.jsx";
import { Mini } from "./Theme.jsx";

export default function ThemeDetail({ id }) {
  const { t } = useApp();
  const themes = useAsync(() => api.themes(), []);
  const theme = themes.data?.items.find((item) => item.id === id);
  const heading = useRef(null);
  useFamilyArrival(heading, id, theme?.name);

  if (themes.loading) return <p className="help" role="status">{t("loading")}</p>;
  if (!theme) return <FamilyRouteError error={themes.error} retry={themes.reload} />;
  return <section className="max-w-lg space-y-4">
    <a className="help" href="#/decks">← {t("nav_decks")}</a>
    <h1 ref={heading} tabIndex={-1} className="text-[22px] font-semibold [overflow-wrap:anywhere]" data-hoard-thing={`hoard://cicero/theme/${theme.id}`} data-hoard-type="style" data-hoard-title={theme.name} data-hoard-drag="off">{theme.name}</h1>
    <Mini theme={theme} title={theme.name} subtitle={t("tab_theme")} />
    <p className="help [overflow-wrap:anywhere]">{theme.fonts.heading} · {theme.fonts.body}</p>
    <CopyFamilyAddress kind="theme" id={theme.id} />
  </section>;
}
