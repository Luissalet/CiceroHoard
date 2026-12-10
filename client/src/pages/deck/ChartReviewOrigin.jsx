import React, { useEffect, useRef } from 'react';
import { useApp } from '../../App.jsx';
import { Busy, useAsync } from '../../components/ui.jsx';
import ChartDataPreview from './ChartDataPreview.jsx';

const labels = {
  es: { open: 'Abrir comparación de origen', title: 'Comparación de origen del gráfico', preview: 'Vista previa de los datos',
    previewLoading: 'Abriendo comparación…', error: 'No se ha podido abrir la comparación de origen.',
    revision_unavailable: 'La revisión de Atlas ya no está disponible.', unavailable: 'La diapositiva de origen ya no está disponible.' },
  en: { open: 'Open source comparison', title: 'Source chart comparison', preview: 'Preview chart data',
    previewLoading: 'Opening comparison…', error: 'Could not open the source comparison.',
    revision_unavailable: 'This Atlas revision is no longer available.', unavailable: 'The source slide is no longer available.' },
};

export default function ChartReviewOrigin({ deckId, slideId, reviewSlideId, onArchive }) {
  const { lang, t } = useApp();
  const copy = labels[lang] || labels.es;
  const panel = useRef(null);
  const path = '/api/decks/' + encodeURIComponent(deckId) + '/slides/' + encodeURIComponent(reviewSlideId || slideId);
  const state = useAsync(async () => {
    const response = await fetch(path + '/chart-review-origin');
    if (!response.ok) throw new Error();
    return response.json();
  }, [path]);

  useEffect(() => {
    if (!state.loading && reviewSlideId && panel.current) {
      panel.current.focus({ preventScroll: true });
      panel.current.scrollIntoView({ block: 'center' });
    }
  }, [state.loading, state.data, reviewSlideId]);

  if (state.loading) return reviewSlideId ? <Busy label={copy.previewLoading} /> : null;
  if (state.error) return reviewSlideId ? <p className="help" role="alert">{copy.error}{' '}
    <button className="btn-link" type="button" onClick={state.reload}>{t('retry')}</button>
  </p> : null;
  const { comparison, open_url: openUrl } = state.data;
  if (!reviewSlideId) {
    if (!comparison) return null;
    return openUrl ? <a className="btn btn-sm min-h-11 sm:min-h-0" href={openUrl} target="_blank" rel="noreferrer">{copy.open}</a> :
      <p className="help" role="status">{copy.unavailable}</p>;
  }
  if (!comparison || comparison.slide_id !== slideId) return <p className="help" role="alert">{copy.error}</p>;
  const source = comparison.source;
  const address = source.locator ? source.uri.split('#')[0] + '#' + encodeURIComponent(source.locator) : source.uri;

  return <section className="panel min-w-0 space-y-2" ref={panel} tabIndex={-1} aria-label={copy.title}>
    <h2 className="font-semibold">{copy.title}</h2>
    <ChartDataPreview deckId={deckId} slideId={slideId} blockIndex={comparison.block_index}
      address={address} revision={source.revision} baselineRevision={comparison.slide_revision}
      startSeries={comparison.series_index ?? ''} startRow={comparison.row_number ?? ''}
      lang={lang} copy={copy} onArchive={onArchive} />
  </section>;
}
