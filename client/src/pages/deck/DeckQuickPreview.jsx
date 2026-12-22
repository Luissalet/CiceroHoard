import React, { useState } from 'react';
import { Busy, Ic, useAsync } from '../../components/ui.jsx';
import SlideFrame from '../../components/SlideFrame.jsx';

const labels = {
  es: { title: 'Vista previa rápida', loading: 'Cargando la vista previa…',
    empty: 'Esta presentación aún no tiene diapositivas.', error: 'No se ha podido cargar la vista previa.',
    retry: 'Reintentar', edit: 'Editar esta diapositiva', slide: 'Diapositiva', of: 'de',
    previous: 'Diapositiva anterior', next: 'Diapositiva siguiente' },
  en: { title: 'Quick preview', loading: 'Loading preview…',
    empty: 'This presentation has no slides yet.', error: 'Could not load the preview.',
    retry: 'Retry', edit: 'Edit this slide', slide: 'Slide', of: 'of',
    previous: 'Previous slide', next: 'Next slide' },
};

export function quickPreviewLabel(lang) {
  return (labels[lang] || labels.es).title;
}

export default function DeckQuickPreview({ deckId, slideId, lang }) {
  const copy = labels[lang] || labels.es;
  const [target, setTarget] = useState(slideId);
  const preview = useAsync(async () => {
    const query = target ? '?' + new URLSearchParams({ slide_id: target }) : '';
    const response = await fetch('/api/decks/' + encodeURIComponent(deckId) + '/quick-preview' + query);
    if (!response.ok) throw new Error();
    return response.json();
  }, [deckId, target]);
  const slide = preview.data?.slide;
  const navigation = preview.data?.navigation;

  return (
    <section className="mt-3 min-w-0 space-y-2" aria-label={copy.title}>
      {preview.loading && !slide && <Busy label={copy.loading} />}
      {!preview.loading && preview.error && (
        <div className="flex flex-wrap items-center gap-2">
          <p className="help" role="alert">{copy.error}</p>
          <button type="button" className="btn btn-sm" onClick={preview.reload}>{copy.retry}</button>
        </div>
      )}
      {!preview.loading && preview.data && !slide && <p className="help" role="status">{copy.empty}</p>}
      {slide && !preview.error && (
        <>
          <SlideFrame src={preview.data.preview_url} title={slide.title || copy.title} />
          <div className="flex items-center gap-1">
            {navigation?.total > 1 && <>
              <button type="button" className="h-btn h-btn-0 h-btn-i" title={copy.previous} aria-label={copy.previous}
                      disabled={preview.loading || !navigation.previous_id}
                      onClick={() => setTarget(navigation.previous_id)}><Ic d="back" /></button>
              <span className="help num">{slide.position} {copy.of} {navigation.total}</span>
              <button type="button" className="h-btn h-btn-0 h-btn-i" title={copy.next} aria-label={copy.next}
                      disabled={preview.loading || !navigation.next_id}
                      onClick={() => setTarget(navigation.next_id)}><Ic d="next" /></button>
            </>}
            <span className="h-crece" />
            <a className="h-btn h-btn-0 h-btn-s" href={preview.data.editor_url}>{copy.edit}</a>
          </div>
        </>
      )}
    </section>
  );
}
