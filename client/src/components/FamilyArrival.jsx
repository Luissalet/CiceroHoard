import React from "react";
import { useEffect, useRef } from "react";
import { useApp } from "../App.jsx";

export function familyAddress(kind, id) {
  return `hoard://cicero/${kind}/${encodeURIComponent(id)}`;
}

export function CopyFamilyAddress({ kind, id, locator }) {
  const { t, notify } = useApp();
  const copy = async (event) => {
    event.preventDefault();
    try {
      await navigator.clipboard.writeText(familyAddress(kind, id) + (locator ? `#${locator}` : ""));
      notify(t("family_address_copied"));
    } catch {
      notify(t("family_copy_error"));
    }
  };
  return <button className="btn btn-sm" type="button" onClick={copy}>{t("family_copy_address")}</button>;
}

export function useFamilyArrival(ref, arrival, title) {
  const { t, notify } = useApp();
  const announcement = useRef("");
  announcement.current = t("family_arrived", { title });

  useEffect(() => {
    if (!arrival || !title || !ref.current) return;
    const target = ref.current;
    let timer;
    const frame = requestAnimationFrame(() => {
      target.dataset.hoardArrived = "";
      target.focus({ preventScroll: true });
      target.scrollIntoView({
        block: "center",
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
      });
      notify(announcement.current);
      timer = setTimeout(() => delete target.dataset.hoardArrived, 4000);
    });
    return () => {
      cancelAnimationFrame(frame);
      clearTimeout(timer);
      delete target.dataset.hoardArrived;
    };
  }, [ref, arrival, title, notify]);
}

export function FamilyRouteError({ error, retry, back = "#/decks" }) {
  const { t } = useApp();
  const missing = !error || [400, 404, 422].includes(error.status);
  return <div className="space-y-3">
    <p role="alert">{t(missing ? "family_missing" : "family_load_error")}</p>
    <div className="flex flex-wrap gap-2">
      {!missing && retry && <button className="btn" type="button" onClick={retry}>{t("retry")}</button>}
      <a className="btn" href={back}>{t("back_to_decks")}</a>
    </div>
  </div>;
}
