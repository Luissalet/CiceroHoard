import React, { useEffect } from "react";

// «Related across the family»: the family's shared <hoard-related> element, served by this app's own server at
// /api/family/related.js (hoard_link.fam_related). The server fixes the scope of every question; the page only says
// what is on screen. Loaded once, on demand: without the route (an old server) the element stays an empty tag.
const SCRIPT = "/api/family/related.js";
let loading = null;

export function loadRelatedElement() {
  if (typeof window === "undefined" || !window.customElements || window.customElements.get("hoard-related")) return;
  if (!loading) loading = import(/* @vite-ignore */ SCRIPT).catch(() => { loading = null; });
}

/** The element for one item: `uri` (its URI in the family memory), `title` (sent as item-title: `title` is also HTML's
 * tooltip), `textFrom` (selector of its excerpt), `lang`. `isPrivate` sets data-private, so nothing is asked; the
 * element watches that attribute and its own attributes, so one element serves every item (no remount). */
export default function FamilyRelated({ uri, title, textFrom, lang, isPrivate = false, limit = 6 }) {
  useEffect(loadRelatedElement, []);
  return (
    <hoard-related
      uri={uri || undefined}
      item-title={title || undefined}
      text-from={textFrom || undefined}
      lang={lang}
      limit={String(limit)}
      data-private={isPrivate ? "" : undefined}
    />
  );
}
