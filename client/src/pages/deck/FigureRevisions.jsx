import React, { useState } from 'react';
import { useApp } from '../../App.jsx';
import { Busy, useAsync } from '../../components/ui.jsx';

const labels = {
  es: { title: 'Revisiones de las figuras', loading: 'Consultando las revisiones en Atlas…',
    error: 'No se han podido consultar las figuras.', empty: 'Aún no hay figuras con procedencia de Atlas.',
    current: 'Las figuras usan las revisiones vigentes en Atlas.', unavailable: 'No se ha podido consultar este archivo.',
    saved: 'Revisión guardada', latest: 'Revisión vigente', open: 'Abrir figura', refresh: 'Volver a consultar' },
  en: { title: 'Figure revisions', loading: 'Checking Atlas revisions…',
    error: 'Could not check the figures.', empty: 'There are no figures with an Atlas source yet.',
    current: 'The figures use the current Atlas revisions.', unavailable: 'Could not check this file.',
    saved: 'Saved revision', latest: 'Current revision', open: 'Open figure', refresh: 'Check again' },
};

export default function FigureRevisions({ deckId, version }) {
  const { lang } = useApp();
  const copy = labels[lang] || labels.es;
  const [open, setOpen] = useState(false);
  return <details className="panel" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    {open && <Revisions deckId={deckId} version={version} copy={copy} />}
  </details>;
}

function Revisions({ deckId, version, copy }) {
  const { t } = useApp();
  const path = '/api/decks/' + encodeURIComponent(deckId) + '/figure-revisions';
  const review = useAsync(async () => {
    const response = await fetch(path);
    if (!response.ok) throw new Error();
    return response.json();
  }, [path, version]);
  if (review.loading) return <Busy label={copy.loading} />;
  if (review.error) return <p className="mt-2 help" role="alert">{copy.error}{' '}
    <button className="btn-link" type="button" onClick={review.reload}>{t('retry')}</button>
  </p>;

  const items = review.data.items;
  const pending = items.filter(item => item.current_revision !== item.source.revision);
  return <div className="mt-3 space-y-3">
    {!pending.length && <p className="help" role="status">{items.length ? copy.current : copy.empty}</p>}
    <ul className="divide-y">
      {pending.map(item => {
        const query = new URLSearchParams({ slide: item.slide_id, figure: item.block_id });
        if (item.current_revision) query.set('fileRevision', item.current_revision);
        const href = '#/deck/' + encodeURIComponent(deckId) + '/slides?' + query;
        const figure = item.label || t('block_' + item.kind) + ' ' + item.block_position;
        return <li key={item.slide_id + '/' + item.block_id} className="space-y-1 py-2 [overflow-wrap:anywhere]">
          <h3 className="font-semibold">{item.slide_position}. {item.slide_title || t('untitled')} · {figure}</h3>
          <p className="help">{copy.saved} · {item.source.revision}</p>
          <p className="help">{item.current_revision ? copy.latest + ' · ' + item.current_revision : copy.unavailable}</p>
          <a className="btn btn-sm min-h-11 sm:min-h-0" href={href}>{copy.open}</a>
        </li>;
      })}
    </ul>
    {items.length > 0 && <button className="btn btn-sm" type="button" onClick={review.reload}>{copy.refresh}</button>}
  </div>;
}
