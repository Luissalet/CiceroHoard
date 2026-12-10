import React, { useEffect, useRef, useState } from "react";
import { useApp } from "../App.jsx";
import { loadUriLinks } from "./FamilyLinks.jsx";

// «Related across the family»: the family's shared <hoard-related> element, served by this app's own server at
// /api/family/related.js (hoard_link.fam_related). The server fixes the scope of every question; the page only says
// what is on screen. Loaded once, on demand: without the route (an old server) the element stays an empty tag.
const SCRIPT = "/api/family/related.js";
let loading = null;

export function loadRelatedElement() {
  if (typeof window === "undefined" || !window.customElements || window.customElements.get("hoard-related")) return;
  if (!loading) loading = import(/* @vite-ignore */ SCRIPT).catch(() => { loading = null; });
}

export default function FamilyRelated({ uri, title, lang, onCount }) {
  const { t } = useApp();
  const element = useRef(null);
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const widget = element.current;
    let timer;
    let active = true;
    let links;
    const update = () => {
      clearTimeout(timer);
      setSlow(false);
      onCount(widget.state === "ready" ? widget.data?.items?.length || 0 : 0);
      if (widget.state === "loading") timer = setTimeout(() => setSlow(true), 1500);
      if (widget.state === "unavailable") {
        const note = widget.shadowRoot?.querySelector("#hr-body .note");
        if (note) note.textContent = t(widget.data?.reason === "memory_unavailable" ? "family_memory_stopped" : "family_memory_error");
      }
    };
    const open = (event) => {
      if (!links?.open || (event.type === "auxclick" ? event.button !== 1 : event.button !== 0)) return;
      const link = event.composedPath().find((node) => node.matches?.("a[data-uri]"));
      if (!link) return;
      const item = widget.data?.items?.find(({ uri }) => uri === link.dataset.uri);
      if (!item) return;
      event.preventDefault();
      event.stopPropagation();
      link.dataset.hoardUri = item.uri;
      if (item.locator) link.dataset.hoardLocator = item.locator;
      links.open(link, { tab: event.button === 1 || event.ctrlKey || event.metaKey });
    };
    // Both text links and associated items use the same opener and stopped-app dialog.
    loadUriLinks().then((shared) => {
      if (active && shared) links = shared.enhance(widget, { lang, describe: false, observe: false });
    });
    loadRelatedElement();
    widget.addEventListener("hoard-related-state", update);
    widget.addEventListener("click", open, true);
    widget.addEventListener("auxclick", open, true);
    update();
    return () => {
      active = false;
      links?.disconnect();
      clearTimeout(timer);
      widget.removeEventListener("hoard-related-state", update);
      widget.removeEventListener("click", open, true);
      widget.removeEventListener("auxclick", open, true);
    };
  }, [lang, onCount, t]);
  return (
    <>
      <hoard-related ref={element} uri={uri} item-title={title} lang={lang} limit="6" />
      {slow && <p className="help mt-1" role="status">{t("family_still_looking")}</p>}
    </>
  );
}
