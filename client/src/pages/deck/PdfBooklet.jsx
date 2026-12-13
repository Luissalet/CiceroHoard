import React, { useState } from "react";
import { useApp } from "../../App.jsx";
import { useDeck } from "../../components/deckContext.js";
import { Field } from "../../components/ui.jsx";

const labels = {
  es: { title: "Cuadernillo plegable", binding: "Encuadernación", left: "Izquierda (se lee de izquierda a derecha)",
    right: "Derecha (se lee de derecha a izquierda)", flip: "Volteo a doble cara", short: "Borde corto", long: "Borde largo",
    export: "Preparar cuadernillo", exporting: "Preparando cuadernillo…", download: "Descargar cuadernillo",
    failure: "No se ha podido preparar el cuadernillo.", unavailable: "El motor de PDF no está disponible.",
    sheet: "Hoja", front: "Anverso", back: "Reverso", blank: "en blanco",
    summary: (p, s, b) => `${p} páginas en ${s} hojas${b ? `, ${b} en blanco al final` : ""}. Imprime a doble cara, dobla por la mitad y grapa.` },
  en: { title: "Foldable booklet", binding: "Binding", left: "Left (reads left to right)", right: "Right (reads right to left)",
    flip: "Double-sided flip", short: "Short edge", long: "Long edge", export: "Prepare booklet",
    exporting: "Preparing booklet…", download: "Download booklet", failure: "Could not prepare the booklet.",
    unavailable: "The PDF renderer is unavailable.", sheet: "Sheet", front: "Front", back: "Back", blank: "blank",
    summary: (p, s, b) => `${p} pages on ${s} sheets${b ? `, ${b} blank at the end` : ""}. Print double-sided, fold in half and staple.` },
};

function Half({ number, title, copy }) {
  return (
    <div className="flex min-h-14 flex-1 flex-col justify-center rounded border border-[var(--line)] px-2 py-1 text-xs">
      {number ? <><span className="font-semibold">{number}</span><span className="truncate opacity-75" title={title || ""}>{title}</span></>
        : <span className="opacity-60">{copy.blank}</span>}
    </div>
  );
}

export default function PdfBooklet({ onExported }) {
  const { lang } = useApp();
  const { deckId, deck, run, busy } = useDeck();
  const copy = labels[lang] || labels.es;
  const [binding, setBinding] = useState("left");
  const [flip, setFlip] = useState("short");
  const [file, setFile] = useState(null);

  const prepare = async event => {
    event.preventDefault();
    setFile(null);
    const result = await run(copy.exporting, async () => {
      const response = await fetch(`/api/decks/${encodeURIComponent(deckId)}/export/booklet`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ binding, flip }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.code === "pdf_unavailable" ? copy.unavailable : copy.failure);
      return result;
    });
    if (result) {
      setFile(result);
      onExported();
    }
  };
  const plan = file?.booklet;

  return (
    <form className="mt-4 space-y-2 border-t border-[var(--line)] pt-3" aria-label={copy.title} onSubmit={prepare}>
      <h4 className="text-sm font-semibold">{copy.title}</h4>
      <div className="flex flex-wrap items-end gap-2">
        <Field label={copy.binding}>
          <select className="field min-h-11 sm:min-h-0" value={binding} disabled={!!busy}
                  onChange={event => { setBinding(event.target.value); setFile(null); }}>
            <option value="left">{copy.left}</option>
            <option value="right">{copy.right}</option>
          </select>
        </Field>
        <Field label={copy.flip}>
          <select className="field min-h-11 sm:min-h-0" value={flip} disabled={!!busy}
                  onChange={event => { setFlip(event.target.value); setFile(null); }}>
            <option value="short">{copy.short}</option>
            <option value="long">{copy.long}</option>
          </select>
        </Field>
        <button type="submit" className="btn min-h-11 sm:min-h-0" disabled={!!busy || !deck.slides.length}>
          {busy === copy.exporting ? copy.exporting : copy.export}
        </button>
      </div>
      {file && <a className="btn btn-sm min-h-11 sm:min-h-0" href={file.url} download={file.filename}>{copy.download}</a>}
      {plan && (
        <div className="space-y-2" data-testid="booklet-plan">
          <p className="text-xs opacity-80">{copy.summary(plan.pages, plan.sheets.length, plan.blanks)}</p>
          <ol className="space-y-2">
            {plan.sheets.map(sheet => (
              <li key={sheet.sheet} className="space-y-1">
                <div className="text-xs font-semibold">{copy.sheet} {sheet.sheet}</div>
                {["front", "back"].map(side => (
                  <div key={side} className="flex items-stretch gap-1" aria-label={`${copy.sheet} ${sheet.sheet} · ${copy[side]}`}>
                    <span className="w-16 shrink-0 self-center text-xs opacity-75">{copy[side]}</span>
                    {sheet[side].map((number, slot) => (
                      <Half key={slot} number={number} title={sheet[side + "_titles"]?.[slot]} copy={copy} />
                    ))}
                  </div>
                ))}
              </li>
            ))}
          </ol>
        </div>
      )}
    </form>
  );
}
