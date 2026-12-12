import React, { useState } from 'react';
import { useApp } from '../../App.jsx';
import { Busy, useAsync } from '../../components/ui.jsx';

const labels = {
  es: { title: 'Procedencia por diapositiva', loading: 'Buscando en las fuentes citadas…', error: 'No se ha podido cargar la procedencia.',
    empty: 'Las cifras tienen coincidencia en sus citas y los visuales tienen un archivo de origen.',
    none: 'Aún no hay diapositivas.', filter: 'Mostrar solo las que tienen algo pendiente',
    numbers: 'Cifras sin coincidencia en sus citas', visuals: 'Visuales sin archivo de origen', matches: 'Cifras con coincidencia',
    recorded: 'Visuales con archivo de origen', open: 'Abrir procedencia',
    conflict: 'Revisa la tendencia del título', reversed: 'La tendencia se ha invertido' },
  en: { title: 'Source coverage', loading: 'Checking cited sources…', error: 'Could not load the source coverage.',
    empty: 'Figures match the cited text and visuals have recorded source files.',
    none: 'There are no slides yet.', filter: 'Only show slides with pending checks',
    numbers: 'Figures without a match in their citations', visuals: 'Visuals without a source file', matches: 'Figures with a match',
    recorded: 'Visuals with a source file', open: 'Open sources',
    conflict: 'Check the trend in the title', reversed: 'The trend has reversed' },
};

export default function DeckEvidence({ deckId, version }) {
  const { lang } = useApp();
  const copy = labels[lang] || labels.es;
  const [open, setOpen] = useState(false);
  return <details className="panel" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    {open && <Coverage deckId={deckId} version={version} copy={copy} />}
  </details>;
}

function Coverage({ deckId, version, copy }) {
  const { t } = useApp();
  const [missingOnly, setMissingOnly] = useState(true);
  const review = useAsync(async () => {
    const response = await fetch('/api/decks/' + encodeURIComponent(deckId) + '/evidence');
    if (!response.ok) throw new Error();
    return response.json();
  }, [deckId, version]);

  if (review.loading) return <Busy label={copy.loading} />;
  if (review.error) return <div className="mt-2 space-y-2">
    <p className="help" role="alert">{copy.error}</p>
    <button className="btn btn-sm" type="button" onClick={review.reload}>{t('retry')}</button>
  </div>;
  const items = review.data.items;
  const displayed = missingOnly ? items.filter(slide => slide.title_conflict || slide.missing_numbers.length || slide.missing_visuals.length) : items;
  return <div className="mt-3 space-y-2">
    <label className="flex items-center gap-2">
      <input type="checkbox" checked={missingOnly} onChange={event => setMissingOnly(event.target.checked)} />
      <span>{copy.filter}</span>
    </label>
    {displayed.length === 0 && <p className="help" role="status">{items.length ? copy.empty : copy.none}</p>}
    <ul className="divide-y">
      {displayed.map(slide => <li key={slide.slide_id} className="space-y-1 py-2 [overflow-wrap:anywhere]">
        <h3 className="font-semibold">{slide.position}. {slide.title || t('untitled')}</h3>
        {slide.title_conflict && <p className="font-semibold">
          {slide.title_conflict.reversed ? copy.reversed : copy.conflict} · {slide.title_conflict.series}{' '}
          <span className="num">{slide.title_conflict.current.first.value} → {slide.title_conflict.current.last.value} {slide.title_conflict.unit}</span>
        </p>}
        {slide.missing_numbers.length > 0 && <p className="help">{copy.numbers} · {slide.missing_numbers.join(', ')}</p>}
        {slide.missing_visuals.length > 0 && <p className="help">{copy.visuals} · {slide.missing_visuals.map(
          visual => visual.label || t('block_' + visual.kind) + ' ' + visual.position).join(', ')}</p>}
        {!missingOnly && <>
          <p className="help">{copy.matches} {slide.number_count - slide.missing_numbers.length}/{slide.number_count}</p>
          <p className="help">{copy.recorded} {slide.visual_count - slide.missing_visuals.length}/{slide.visual_count}</p>
        </>}
        <a className="btn btn-sm min-h-11 sm:min-h-0"
          href={'#/deck/' + encodeURIComponent(deckId) + '/slides?slide=' + encodeURIComponent(slide.slide_id) + '&evidence=1'}>
          {copy.open}
        </a>
      </li>)}
    </ul>
  </div>;
}
