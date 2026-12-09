import React, { useState } from 'react';
import { useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';
import { Field } from '../../components/ui.jsx';
import { EXPORT_FORMATS } from '../../format.js';

const labels = {
  es: { title: 'Exportar diapositivas seleccionadas', format: 'Formato de la selección',
    create: 'Exportar selección', busy: 'Exportando selección…', failure: 'No se ha podido exportar la selección.',
    download: 'Descargar selección' },
  en: { title: 'Export selected slides', format: 'Selection format',
    create: 'Export selection', busy: 'Exporting selection…', failure: 'Could not export the selection.',
    download: 'Download selection' },
};

export default function ExportSelection({ slides }) {
  const { lang, t } = useApp();
  const { deckId, busy, run } = useDeck();
  const copy = labels[lang] || labels.es;
  const [format, setFormat] = useState('pptx');
  const [file, setFile] = useState(null);

  async function create(event) {
    event.preventDefault();
    setFile(null);
    const result = await run(copy.busy, async () => {
      const response = await fetch('/api/decks/' + encodeURIComponent(deckId) + '/export', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ format, slide_ids: slides }),
      });
      if (!response.ok) throw new Error(copy.failure);
      return response.json();
    });
    if (result) setFile(result);
  }

  return <details className="mt-3">
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    <form className="mt-2 space-y-2" onSubmit={create}>
      <Field label={copy.format}>
        <select className="field" disabled={!!busy} value={format} onChange={event => {
          setFormat(event.target.value);
          setFile(null);
        }}>
          {EXPORT_FORMATS.map(item => <option value={item} key={item}>{t('format_' + item)}</option>)}
        </select>
      </Field>
      <button type="submit" className="btn btn-primary min-h-11 sm:min-h-0" disabled={!!busy}>
        {busy === copy.busy ? copy.busy : copy.create}
      </button>
    </form>
    {file && <a className="btn mt-2 min-h-11 sm:min-h-0" href={file.url} download={file.filename}>{copy.download}</a>}
  </details>;
}
