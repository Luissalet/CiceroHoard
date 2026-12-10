import React, { useEffect, useRef, useState } from 'react';
import { useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';
import { Busy, useAsync } from '../../components/ui.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';
import FamilyOutbox from './FamilyOutbox.jsx';

const labels = {
  es: { title: 'Envíos de esta diapositiva', loading: 'Cargando envíos…', error: 'No se han podido consultar los envíos.',
    empty: 'Aún no hay envíos registrados de esta diapositiva.', sentRevision: 'Revisión enviada', openSent: 'Abrir revisión enviada',
    archive: 'Expediente documental', chart_comparison: 'Comparación de gráfico', campaign: 'Borrador de campaña', production: 'Montaje',
    done: 'Recibido', pending: 'En proceso', failed: 'Pendiente de enviar', retry: 'Reanudar envío',
    retrying: 'Reanudando envío…', retryError: 'No se ha podido reanudar el envío.' },
  en: { title: 'Deliveries from this slide', loading: 'Loading deliveries…', error: 'Could not load the deliveries.',
    empty: 'There are no recorded deliveries from this slide.', sentRevision: 'Sent revision', openSent: 'Open sent revision',
    archive: 'Document dossier', chart_comparison: 'Chart comparison', campaign: 'Campaign draft', production: 'Production board',
    done: 'Received', pending: 'In progress', failed: 'Waiting to send', retry: 'Resume send',
    retrying: 'Resuming delivery…', retryError: 'Could not resume the delivery.' },
};

export default function SlideFamilySends({ deckId, slide, hasDraft, chartReceipts = 0 }) {
  const { lang } = useApp();
  const { query } = useDeck();
  const copy = labels[lang] || labels.es;
  const receiptId = query?.get('slide') === slide.id ? query.get('receipt') : null;
  const [open, setOpen] = useState(Boolean(receiptId));
  const [version, setVersion] = useState(0);
  const [retryVersion, setRetryVersion] = useState(0);
  useEffect(() => {
    if (receiptId) setOpen(true);
  }, [receiptId]);
  return <details className="panel" open={receiptId ? open : undefined} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    {open && <>
      <FamilyOutbox deckId={deckId} lang={lang} editorSlide={slide} hasDraft={hasDraft}
        refreshVersion={retryVersion + chartReceipts} onSent={() => setVersion(current => current + 1)} />
      <Deliveries deckId={deckId} slideId={slide.id} copy={copy} lang={lang} version={version + chartReceipts} receiptId={receiptId}
        onRetried={() => setRetryVersion(current => current + 1)} />
    </>}
  </details>;
}

function Deliveries({ deckId, slideId, copy, lang, version, receiptId, onRetried }) {
  const { t } = useApp();
  const target = useRef(null);
  const [retrying, setRetrying] = useState('');
  const [failedRetry, setFailedRetry] = useState('');
  const outbox = '/api/decks/' + encodeURIComponent(deckId) + '/family-sends';
  const state = useAsync(async () => {
    const url = '/api/decks/' + encodeURIComponent(deckId) + '/slides/' + encodeURIComponent(slideId) + '/family-sends';
    const response = await fetch(url);
    if (!response.ok) throw new Error();
    return response.json();
  }, [deckId, slideId, version]);

  useEffect(() => {
    if (state.loading || !receiptId || !target.current) return;
    target.current.focus({ preventScroll: true });
    target.current.scrollIntoView({ block: 'center' });
  }, [state.loading, state.data, receiptId]);

  async function retry(id) {
    setRetrying(id);
    setFailedRetry('');
    try {
      const response = await fetch(outbox + '/' + encodeURIComponent(id) + '/retry', { method: 'POST' });
      if (!response.ok) throw new Error();
      const receipt = await response.json();
      if (receipt.status === 'failed' || receipt.status === 'missing') setFailedRetry(id);
      onRetried();
      state.reload();
    } catch {
      setFailedRetry(id);
    } finally {
      setRetrying('');
    }
  }

  if (state.loading) return <Busy label={copy.loading} />;
  if (state.error) return <div className="mt-2 space-y-2">
    <p className="help" role="alert">{copy.error}</p>
    <button className="btn btn-sm" type="button" onClick={state.reload}>{t('retry')}</button>
  </div>;
  if (!state.data.items.length) return <p className="mt-2 help">{copy.empty}</p>;
  return <ul className="mt-2 divide-y">
    {state.data.items.map(({ source, destination, receipt, preview, comparison }) => {
      const result = receipt.result;
      const address = result?.locator ? result.uri.split('#')[0] + '#' + encodeURIComponent(result.locator) : result?.uri;
      const isTarget = receipt.request_id === receiptId;
      return <li className="space-y-1 py-2 [overflow-wrap:anywhere]" key={receipt.request_id}
        ref={isTarget ? target : null} tabIndex={isTarget ? -1 : undefined}>
        <p className="font-semibold">{copy[destination]} · {copy[receipt.status]}</p>
        {comparison && <p className="help">{comparison.title}</p>}
        {source.revision && <p className="help">{copy.sentRevision} {source.revision}</p>}
        {address && <FamilyLinks className="help" lang={lang}>{address}</FamilyLinks>}
        {preview && <a className="btn btn-sm min-h-11 sm:min-h-0" href={preview.url + '&lang=' + lang} target="_blank" rel="noreferrer">{copy.openSent}</a>}
        {(receipt.status === 'pending' || receipt.retryable) && <button className="btn btn-sm min-h-11 sm:min-h-0"
          type="button" disabled={!!retrying} onClick={() => retry(receipt.request_id)}>
          {retrying === receipt.request_id ? copy.retrying : copy.retry}
        </button>}
        {failedRetry === receipt.request_id && <p className="help" role="alert">{copy.retryError}</p>}
      </li>;
    })}
  </ul>;
}
