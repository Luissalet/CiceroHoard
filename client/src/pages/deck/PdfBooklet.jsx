import React, { useEffect, useState } from "react";
import { useApp } from "../../App.jsx";
import { useDeck } from "../../components/deckContext.js";
import { Field } from "../../components/ui.jsx";

const labels = {
  es: { title: "Cuadernillo plegable", flip: "Volteo a doble cara", short: "Borde corto", long: "Borde largo", export: "Preparar cuadernillo",
    exporting: "Preparando PDF…", download: "Descargar cuadernillo", failure: "No se ha podido preparar el PDF.",
    unavailable: "El motor de PDF no está disponible.",
    binding: "Encuadernación", left: "Izquierda", right: "Derecha", order: "Páginas en orden de lectura",
    all: "Todas", example: "Deja el campo vacío para incluir todas o escribe una selección, por ejemplo 3, 1, 2.",
    invalid: "Escribe números de diapositiva válidos, separados por comas y sin repetir.",
    sheet: "Hoja", front: "Anverso", back: "Reverso", blank: "En blanco", loading: "Calculando pliegos…",
    print: edge => `Imprime en A4 horizontal a doble cara. Volteo por el ${edge.toLowerCase()}. Coloca la primera hoja por fuera y dobla por el centro.` },
  en: { title: "Foldable booklet", flip: "Double-sided flip", short: "Short edge", long: "Long edge", export: "Prepare booklet",
    exporting: "Preparing PDF…", download: "Download booklet", failure: "Could not prepare the PDF.",
    unavailable: "The PDF renderer is unavailable.",
    binding: "Binding", left: "Left", right: "Right", order: "Pages in reading order",
    all: "All", example: "Leave empty for all slides or enter a selection such as 3, 1, 2.",
    invalid: "Use valid slide numbers separated by commas, without duplicates.",
    sheet: "Sheet", front: "Front", back: "Back", blank: "Blank", loading: "Planning sheets…",
    print: edge => `Print double-sided on A4 landscape, flipping on the ${edge.toLowerCase()}. Place the first sheet outside and fold down the middle.` },
};

function SheetPreview({ copy, sheets, slides, flip }) {
  const [index, setIndex] = useState(0);
  const pos = Math.min(index, sheets.length - 1);
  return (
    <div data-testid="booklet-plan" className="space-y-2 rounded-md border p-3" style={{ borderColor: "var(--line)" }}>
      <div className="flex items-center justify-between gap-2">
        <strong className="text-sm">{copy.sheet} {pos + 1} / {sheets.length}</strong>
        {sheets.length > 1 && <div className="flex gap-2">
          {[ -1, 1 ].map(d => <button key={d} type="button" className="btn btn-sm min-h-11 sm:min-h-0"
            aria-label={copy.sheet + " " + (pos + d + 1)} disabled={!sheets[pos + d]}
            onClick={() => setIndex(pos + d)}>{d < 0 ? "←" : "→"}</button>)}
        </div>}
      </div>
      <div className="grid gap-3 sm:grid-cols-2" aria-live="polite">
        {["front", "back"].map(side => <div key={side} data-face={side}>
          <div className="help mb-1">{copy[side]}</div>
          <div className="grid grid-cols-2 rounded border" style={{borderColor:"var(--line)"}}>
            {sheets[pos][side].map((n, k) => {
              const slide = n && slides[n - 1];
              return <div key={k} className="min-w-0 p-2 text-xs" style={{borderLeft:k ? "1px dashed var(--line)" : undefined}}>
                {slide ? <><b className="text-lg">{slide.number}</b>
                  <div className="line-clamp-2 break-words" title={slide.title}>{slide.title}</div></>
                  : <span className="help italic">{copy.blank}</span>}
              </div>;
            })}
          </div>
        </div>)}
      </div>
      <p className="help">{copy.print(copy[flip])}</p>
    </div>
  );
}

export default function PdfBooklet({ onExported }) {
  const { lang } = useApp();
  const { deckId, deck, run, busy } = useDeck();
  const copy = labels[lang] || labels.es;
  const [flip, setFlip] = useState("short");
  const [binding, setBinding] = useState("left");
  const [order, setOrder] = useState("");
  const [plan, setPlan] = useState(null);
  const [file, setFile] = useState(null);
  const numbers = order.trim() ? order.split(",").map(n => /^\d+$/.test(n.trim()) ? Number(n) : 0)
    : deck.slides.map((_, i) => i + 1);
  const valid = numbers.length > 0 && new Set(numbers).size === numbers.length &&
    numbers.every(n => n > 0 && n <= deck.slides.length);
  const selected = valid ? numbers.map(number => ({...deck.slides[number - 1], number})) : [];
  const url = `/api/decks/${encodeURIComponent(deckId)}/export/booklet`;
  const body = JSON.stringify({ flip, binding, slide_ids: selected.map(s => s.id) });
  const preview = valid ? body : null;
  const ready = preview && plan?.key === preview ? plan : null;

  useEffect(() => {
    if (!preview) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const response = await fetch(url + "/preview", { method: "POST", headers: { "Content-Type": "application/json" },
          signal: controller.signal, body: preview });
        const result = await response.json();
        if (!response.ok || !result.booklet?.sheets?.length) throw new Error();
        if (!controller.signal.aborted) setPlan({ key: preview, sheets: result.booklet.sheets });
      } catch {
        if (!controller.signal.aborted) setPlan({ key: preview, error: true });
      }
    }, 180);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [url, preview]);

  const prepare = async event => {
    event.preventDefault();
    if (busy || !ready?.sheets) return;
    setFile(null);
    const result = await run(copy.exporting, async () => {
      const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body });
      const result = await response.json();
      if (!response.ok) throw new Error(result.code === "pdf_unavailable" ? copy.unavailable : copy.failure);
      return result;
    });
    if (result) {
      setFile({ ...result, key: body });
      onExported();
    }
  };

  return (
    <form className="mt-4 space-y-3 border-t border-[var(--line)] pt-3" aria-label={copy.title} onSubmit={prepare}>
      <h4 className="text-sm font-semibold">{copy.title}</h4>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={copy.binding}>
          <select className="field min-h-11 sm:min-h-0" disabled={!!busy} value={binding}
            onChange={e => { setBinding(e.target.value); setFile(null); }}>
            <option value="left">{copy.left}</option><option value="right">{copy.right}</option>
          </select>
        </Field>
        <Field label={copy.flip}>
          <select className="field min-h-11 sm:min-h-0" disabled={!!busy} value={flip}
            onChange={e => { setFlip(e.target.value); setFile(null); }}>
            <option value="short">{copy.short}</option><option value="long">{copy.long}</option>
          </select>
        </Field>
      </div>
      <>
        <Field label={copy.order}>
          <input className="field" placeholder={copy.all} value={order} disabled={!!busy}
            onChange={e => { setOrder(e.target.value); setFile(null); }} />
        </Field>
        <p className="help">{copy.example}</p>
        {!valid ? <p role="alert">{copy.invalid}</p> : ready?.error ? <p role="alert">{copy.failure}</p>
          : ready ? <SheetPreview key={preview} copy={copy} sheets={ready.sheets} slides={selected} flip={flip} />
          : <p role="status">{copy.loading}</p>}
      </>
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn min-h-11 sm:min-h-0" disabled={!!busy || !deck.slides.length || !ready?.sheets}>
          {busy === copy.exporting ? copy.exporting : copy.export}
        </button>
        {file?.key === body && <a className="btn btn-sm min-h-11 sm:min-h-0" href={file.url} download={file.filename}>{copy.download}</a>}
      </div>
    </form>
  );
}
