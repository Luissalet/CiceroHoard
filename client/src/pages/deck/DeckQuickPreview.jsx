import React from 'react';
import { Busy, useAsync } from '../../components/ui.jsx';
import SlideFrame from '../../components/SlideFrame.jsx';

const labels = {
  es: { title: 'Vista previa rápida', loading: 'Cargando la vista previa…',
    empty: 'Esta presentación aún no tiene diapositivas.', error: 'No se ha podido cargar la vista previa.',
    retry: 'Reintentar', edit: 'Editar esta diapositiva', slide: 'Diapositiva' },
  en: { title: 'Quick preview', loading: 'Loading preview…',
    empty: 'This presentation has no slides yet.', error: 'Could not load the preview.',
    retry: 'Retry', edit: 'Edit this slide', slide: 'Slide' },
};

export function quickPreviewLabel(lang) {
  return (labels[lang] || labels.es).title;
}

export default function DeckQuickPreview({ deckId, slideId, lang }) {
  const copy = labels[lang] || labels.es;
  const preview = useAsync(async () => {
    const query = slideId ? '?' + new URLSearchParams({ slide_id: slideId }) : '';
    const response = await fetch('/api/decks/' + encodeURIComponent(deckId) + '/quick-preview' + query);
    if (!response.ok) throw new Error();
    return response.json();
  }, [deckId, slideId]);
  const slide = preview.data?.slide;

  return (
    <section className="mt-3 min-w-0 space-y-2" aria-label={copy.title}>
      {preview.loading && <Busy label={copy.loading} />}
      {!preview.loading && preview.error && (
        <div className="flex flex-wrap items-center gap-2">
          <p className="help" role="alert">{copy.error}</p>
          <button type="button" className="btn btn-sm" onClick={preview.reload}>{copy.retry}</button>
        </div>
      )}
      {!preview.loading && preview.data && !slide && <p className="help" role="status">{copy.empty}</p>}
      {slide && (
        <>
          <p className="help [overflow-wrap:anywhere]">
            {copy.slide} {slide.position}{slide.title && (' · ' + slide.title)}
          </p>
          <SlideFrame src={preview.data.preview_url} title={slide.title || copy.title} />
          <a className="btn btn-sm min-h-11 sm:min-h-0" href={preview.data.editor_url}>{copy.edit}</a>
        </>
      )}
    </section>
  );
}
