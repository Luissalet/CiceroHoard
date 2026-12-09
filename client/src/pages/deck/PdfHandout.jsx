import React, { useState } from "react";
import { useApp } from "../../App.jsx";
import { useDeck } from "../../components/deckContext.js";
import { Field } from "../../components/ui.jsx";

const labels = {
  es: { title: "PDF para imprimir", layout: "Diapositivas por página", export: "Preparar PDF",
    exporting: "Preparando PDF…", download: "Descargar PDF para imprimir", failure: "No se ha podido preparar el PDF.",
    unavailable: "El motor de PDF no está disponible." },
  en: { title: "Print handout PDF", layout: "Slides per page", export: "Prepare PDF",
    exporting: "Preparing PDF…", download: "Download handout PDF", failure: "Could not prepare the PDF.",
    unavailable: "The PDF renderer is unavailable." },
};

export default function PdfHandout({ onExported }) {
  const { lang } = useApp();
  const { deckId, deck, run, busy } = useDeck();
  const copy = labels[lang] || labels.es;
  const [layout, setLayout] = useState(2);
  const [file, setFile] = useState(null);

  const prepare = async event => {
    event.preventDefault();
    setFile(null);
    const result = await run(copy.exporting, async () => {
      const response = await fetch(`/api/decks/${encodeURIComponent(deckId)}/export/handout`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ slides_per_page: layout }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.code === "pdf_unavailable" ? copy.unavailable : copy.failure);
      }
      return result;
    });
    if (result) {
      setFile(result);
      onExported();
    }
  };

  return (
    <form className="mt-4 space-y-2 border-t border-[var(--line)] pt-3" aria-label={copy.title} onSubmit={prepare}>
      <h4 className="text-sm font-semibold">{copy.title}</h4>
      <div className="flex flex-wrap items-end gap-2">
        <Field label={copy.layout}>
          <select className="field min-h-11 sm:min-h-0" value={layout} disabled={!!busy}
                  onChange={event => { setLayout(Number(event.target.value)); setFile(null); }}>
            <option value="2">2</option>
            <option value="4">4</option>
          </select>
        </Field>
        <button type="submit" className="btn min-h-11 sm:min-h-0" disabled={!!busy || !deck.slides.length}>
          {busy === copy.exporting ? copy.exporting : copy.export}
        </button>
      </div>
      {file && <a className="btn btn-sm min-h-11 sm:min-h-0" href={file.url} download={file.filename}>{copy.download}</a>}
    </form>
  );
}
