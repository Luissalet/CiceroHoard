import React, { useEffect, useRef, useState } from "react";

// What agents propose to change in this presentation, kept or discarded one by one. The list, the marks beside each field and
// the keyboard are the family's shared script, served by this app's own server at /api/family/proposals.js
// (hoard_link.fam_proposals); this file only tells it which presentation it is. Without the script (an old server) nothing shows.
const SCRIPT = "/api/family/proposals.js";
let loading = null;

function load() {
  if (window.hoardProposals) return Promise.resolve(window.hoardProposals);
  loading ??= import(/* @vite-ignore */ SCRIPT).then(() => window.hoardProposals || null).catch(() => { loading = null; return null; });
  return loading;
}

export const deckUri = (deckId) => `hoard://cicero/deck/${deckId}`;

/** The slide a change is about ("" for the presentation itself). */
export const slideOf = (change) => (change?.path?.startsWith("slides/") ? decodeURIComponent(change.path.split("/")[1]) : "");

/** `{ changes, pending, current, proposals }` of the presentation, kept up to date; null when there is nothing proposed. */
export function useProposals(deckId) {
  const [state, setState] = useState(null);
  useEffect(() => {
    let off = null;
    let live = true;
    setState(null);
    void load().then((shared) => {
      if (!live || !shared) return;
      const store = shared.store(deckUri(deckId));
      const read = () => setState(store.changes.length ? { changes: store.changes, pending: store.pending, current: store.current, proposals: store.proposals } : null);
      off = store.subscribe(read);
      read();
    });
    return () => { live = false; off?.(); };
  }, [deckId]);
  return state;
}

/** Read them again now: this page has just asked for a proposal. */
export async function refreshProposals(deckId) {
  const shared = await load();
  await shared?.store(deckUri(deckId)).refresh();
}

/** Mark every [data-proposal-path] inside `ref` with what is proposed for it. */
export function useProposalMarks(ref, deckId, lang) {
  useEffect(() => {
    let handle = null;
    let live = true;
    void load().then((shared) => { if (live && shared && ref.current) handle = shared.watch(ref.current, { uri: deckUri(deckId), lang }); });
    return () => { live = false; handle?.disconnect(); };
  }, [ref, deckId, lang]);
}

/** Runs `fn(detail)` when a change is chosen ("select") or written or taken back ("applied") in this presentation. */
export function useProposalEvent(name, deckId, fn) {
  const latest = useRef(fn);
  latest.current = fn;
  useEffect(() => {
    const heard = (event) => { if (event.detail?.uri === deckUri(deckId)) latest.current(event.detail); };
    document.addEventListener(`hoard-proposal-${name}`, heard);
    return () => document.removeEventListener(`hoard-proposal-${name}`, heard);
  }, [name, deckId]);
}

export function ProposalList({ deckId, lang }) {
  return <hoard-proposal uri={deckUri(deckId)} lang={lang} />;
}
