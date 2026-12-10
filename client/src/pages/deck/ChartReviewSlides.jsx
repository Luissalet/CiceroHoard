import React, { useState } from 'react';

const labels = {
  es: { add: 'Añadir diapositivas de revisión', adding: 'Añadiendo diapositivas…',
    open: 'Abrir primera diapositiva de revisión', done: 'Diapositivas de revisión disponibles.',
    error: 'No se han podido añadir las diapositivas.' },
  en: { add: 'Add review slides', adding: 'Adding slides…',
    open: 'Open first review slide', done: 'Review slides are ready.',
    error: 'Could not add the review slides.' },
};

export default function ChartReviewSlides({ lang, disabled, create }) {
  const copy = labels[lang] || labels.es;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const [url, setUrl] = useState('');

  async function add() {
    setBusy(true);
    setError(false);
    try {
      const result = await create();
      setUrl(result.open_url);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  return <div className="flex flex-wrap items-center gap-2">
    <button className="btn btn-sm min-h-11 sm:min-h-0" type="button" disabled={disabled || busy}
      onClick={add}>{busy ? copy.adding : copy.add}</button>
    {url && <a className="btn btn-sm min-h-11 sm:min-h-0" href={url} target="_blank" rel="noreferrer">{copy.open}</a>}
    {url && <p className="sr-only" role="status">{copy.done}</p>}
    {error && <p className="help" role="alert">{copy.error}</p>}
  </div>;
}
