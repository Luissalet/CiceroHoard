import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

export function Icon({ d, size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={d} />
    </svg>
  );
}

const PATHS = {
  back: "M9.6 3.4L5 8l4.6 4.6", next: "M6.4 3.4L11 8l-4.6 4.6", more: "M3.5 8h.01M8 8h.01M12.5 8h.01", list: "M2.5 4h11M2.5 8h11M2.5 12h11",
  board: "M2.5 3h4.8v4H2.5zM8.7 3h4.8v4H8.7zM2.5 9h4.8v4H2.5zM8.7 9h4.8v4H8.7z", sliders: "M3 5h6M12 5h1M3 11h1M7 11h6M10.5 3.4v3.2M5.5 9.4v3.2",
  plus: "M8 3v10M3 8h10", close: "M4 4l8 8M12 4l-8 8", up: "M8 12.6V3.6M4.2 7.4L8 3.6l3.8 3.8", down: "M8 3.4v9M4.2 8.6L8 12.4l3.8-3.8",
  play: "M5 3.2v9.6l7.4-4.8z", undo: "M6 3.4L2.8 6.6 6 9.8M3 6.6h6.2a3.6 3.6 0 0 1 0 7.2H6.4", redo: "M10 3.4l3.2 3.2L10 9.8M13 6.6H6.8a3.6 3.6 0 0 0 0 7.2h2.8",
  ok: "M3.4 8.4l3 3 6.2-6.8", trash: "M3 4.5h10M6.2 4.2V2.8h3.6v1.4M4.4 4.6l.6 8.6h6l.6-8.6M6.8 7v4M9.2 7v4", pin: "M6 2.5h4M6.6 2.6v4L4.4 9h7.2L9.4 6.6v-4M8 9v4.6",
  move: "M8 2v12M2 8h12M6.4 3.6L8 2l1.6 1.6M6.4 12.4L8 14l1.6-1.6M3.6 6.4L2 8l1.6 1.6M12.4 6.4L14 8l-1.6 1.6",
};
/** A line icon of the family, 16 px. Only beside its name or inside a button that has one. */
export function Ic({ d }) {
  return <svg className="h-ic" viewBox="0 0 16 16" aria-hidden="true"><path d={PATHS[d] || d} /></svg>;
}

export function Empty({ children }) {
  return <div className="h-vacio">{children}</div>;
}

/** A button with a menu of `{ label, run, detail, disabled, danger, href }`; "-" draws a line. */
export function Menu({ label, icon = "more", text, items, className = "h-btn h-btn-0 h-btn-i", disabled }) {
  const [at, setAt] = useState(null);
  const button = useRef(null);
  const box = useRef(null);
  const shown = items.filter(Boolean);
  const close = (focus = true) => { setAt(null); if (focus) button.current?.focus(); };
  useEffect(() => {
    if (!at) return undefined;
    const rows = () => [...(box.current?.querySelectorAll('[role="menuitem"]:not([disabled])') || [])];
    rows()[0]?.focus();
    const out = (event) => { if (!box.current?.contains(event.target) && !button.current?.contains(event.target)) setAt(null); };
    const key = (event) => {
      const list = rows();
      const here = list.indexOf(document.activeElement);
      if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); close(); }
      else if (event.key === "ArrowDown") { event.preventDefault(); list[(here + 1) % list.length]?.focus(); }
      else if (event.key === "ArrowUp") { event.preventDefault(); list[(here - 1 + list.length) % list.length]?.focus(); }
      else if (event.key === "Tab") setAt(null);
    };
    const gone = () => setAt(null);
    document.addEventListener("pointerdown", out, true);
    document.addEventListener("keydown", key, true);
    window.addEventListener("resize", gone);
    window.addEventListener("blur", gone);
    return () => {
      document.removeEventListener("pointerdown", out, true);
      document.removeEventListener("keydown", key, true);
      window.removeEventListener("resize", gone);
      window.removeEventListener("blur", gone);
    };
  }, [at]);
  const open = () => {
    if (at) { close(); return; }
    const r = button.current.getBoundingClientRect();
    const low = r.bottom > window.innerHeight * 0.62;
    setAt({
      ...(r.left > window.innerWidth / 2 ? { right: Math.max(6, window.innerWidth - r.right) } : { left: Math.max(6, r.left) }),
      ...(low ? { bottom: window.innerHeight - r.top + 4 } : { top: r.bottom + 4 }),
    });
  };
  return <>
    <button ref={button} type="button" className={className} aria-haspopup="menu" aria-expanded={!!at} aria-label={text ? undefined : label}
      title={text ? undefined : label} disabled={disabled} onClick={open}>{icon && <Ic d={icon} />}{text}</button>
    {at && createPortal(
      <div ref={box} className="h-menu h-suelto" role="menu" aria-label={label} style={at}>
        {shown.map((item, i) => item === "-" ? <hr key={i} /> : (
          <button key={i} type="button" role="menuitem" className={item.danger ? "h-fila peligro" : "h-fila"} disabled={item.disabled}
            onClick={() => { close(); item.run(); }}><span className="h-crece">{item.label}</span>{item.detail && <small>{item.detail}</small>}</button>
        ))}
      </div>, document.body)}
  </>;
}

/** One of the family's own folds shown whole: opened when it comes and without its heading, because the page already says its name. */
export function Whole({ children }) {
  const box = useRef(null);
  useEffect(() => { const fold = box.current?.querySelector("details"); if (fold) fold.open = true; }, []);
  return <div ref={box} className="entero">{children}</div>;
}

export function ConfirmButton({ label, confirmLabel, onConfirm, t, disabled, className = "btn btn-sm btn-danger" }) {
  const [pending, setPending] = useState(false);
  if (pending) {
    return (
      <span className="inline-flex gap-1">
        <button type="button" className={className} disabled={disabled} onClick={() => { setPending(false); onConfirm(); }}>{confirmLabel || t("confirm")}</button>
        <button type="button" className="btn btn-sm" onClick={() => setPending(false)}>{t("cancel")}</button>
      </span>
    );
  }
  return <button type="button" className={className} disabled={disabled} onClick={() => setPending(true)}>{label || t("delete")}</button>;
}

// Tabs with the WAI-ARIA pattern: roving tabindex, arrow keys, Home/End. Panels are rendered by the caller with `panelProps`.
export const tabId = (key) => `tab-${key}`;
export const panelId = (key) => `panel-${key}`;

export function Tabs({ tabs, active, onChange, label, className = "h-tabs" }) {
  const refs = useRef({});
  const onKeyDown = (event) => {
    const index = tabs.findIndex((tab) => tab.key === active);
    let next = null;
    if (event.key === "ArrowRight") next = (index + 1) % tabs.length;
    else if (event.key === "ArrowLeft") next = (index - 1 + tabs.length) % tabs.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = tabs.length - 1;
    if (next === null) return;
    event.preventDefault();
    onChange(tabs[next].key);
    refs.current[tabs[next].key]?.focus();
  };
  return (
    <div role="tablist" aria-label={label} className={className} onKeyDown={onKeyDown}>
      {tabs.map((tab) => (
        <button
          key={tab.key}
          ref={(el) => { refs.current[tab.key] = el; }}
          type="button"
          role="tab"
          id={tabId(tab.key)}
          aria-controls={panelId(tab.key)}
          tabIndex={tab.key === active ? 0 : -1}
          aria-selected={tab.key === active}
          onClick={() => onChange(tab.key)}
        >
          {tab.label}
          {tab.badge !== undefined && tab.badge !== null && <small>{tab.badge}</small>}
        </button>
      ))}
    </div>
  );
}

export function Field({ label, children, help }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
      {help && <span className="help">{help}</span>}
    </label>
  );
}

export function Section({ title, right, children }) {
  return (
    <section className="panel">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-3">
        <h3>{title}</h3>
        {right}
      </div>
      {children}
    </section>
  );
}

export function Busy({ label }) {
  if (!label) return null;
  return (
    <div role="status" className="space-y-1">
      <div className="text-[12px]" style={{ color: "var(--muted)" }}>{label}</div>
      <div className="busy-bar" aria-hidden="true" />
    </div>
  );
}

// Ordered list of one-line strings with add / remove / move buttons. Enter adds a row after the current one.
export function ListEditor({ items, onChange, label, addLabel, placeholder, t, disabled }) {
  const inputs = useRef([]);
  const focusNext = useRef(null);
  useEffect(() => {
    if (focusNext.current !== null) {
      inputs.current[focusNext.current]?.focus();
      focusNext.current = null;
    }
  });
  const set = (i, value) => onChange(items.map((item, n) => (n === i ? value : item)));
  const remove = (i) => onChange(items.filter((_, n) => n !== i));
  const move = (i, d) => {
    const j = i + d;
    if (j < 0 || j >= items.length) return;
    const next = items.slice();
    [next[i], next[j]] = [next[j], next[i]];
    onChange(next);
  };
  const insertAfter = (i) => {
    const next = items.slice();
    next.splice(i + 1, 0, "");
    focusNext.current = i + 1;
    onChange(next);
  };
  return (
    <div>
      <ul className="space-y-1.5">
        {items.map((item, i) => (
          <li key={i} className="flex items-center gap-1">
            <input
              ref={(el) => { inputs.current[i] = el; }}
              className="field"
              value={item}
              disabled={disabled}
              placeholder={placeholder}
              aria-label={`${label} ${i + 1}`}
              onChange={(e) => set(i, e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); insertAfter(i); } }}
            />
            <button type="button" className="btn btn-icon" disabled={disabled || i === 0} onClick={() => move(i, -1)} aria-label={`${t("move_up")}: ${label} ${i + 1}`}>↑</button>
            <button type="button" className="btn btn-icon" disabled={disabled || i === items.length - 1} onClick={() => move(i, 1)} aria-label={`${t("move_down")}: ${label} ${i + 1}`}>↓</button>
            <button type="button" className="btn btn-icon" disabled={disabled} onClick={() => remove(i)} aria-label={`${t("remove")}: ${label} ${i + 1}`}>✕</button>
          </li>
        ))}
      </ul>
      <button type="button" className="btn btn-sm mt-2" disabled={disabled} onClick={() => { focusNext.current = items.length; onChange([...items, ""]); }}>+ {addLabel}</button>
    </div>
  );
}

export function useAsync(fn, deps) {
  const [state, setState] = useState({ loading: true, data: null, error: null });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, loading: true }));
    Promise.resolve()
      .then(fn)
      .then((data) => alive && setState({ loading: false, data, error: null }))
      .catch((error) => alive && setState({ loading: false, data: null, error }));
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  return { ...state, reload: () => setTick((n) => n + 1) };
}
