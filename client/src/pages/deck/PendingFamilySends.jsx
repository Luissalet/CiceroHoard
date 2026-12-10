import React, { useEffect, useRef, useState } from 'react';
import { useApp } from '../../App.jsx';
import { Busy, useAsync } from '../../components/ui.jsx';

const labels = {
  es: { title: 'Envíos pendientes de la familia', loading: 'Buscando envíos pendientes…', empty: 'No hay envíos pendientes.',
    error: 'No se han podido consultar los envíos.', archive: 'Expediente documental', campaign: 'Borrador de campaña',
    production: 'Montaje', pending: 'En proceso', failed: 'Pendiente de enviar', revision: 'Revisión enviada',
    open: 'Abrir recibo', retry: 'Reanudar envío', retrying: 'Reanudando…',
    retryError: 'No se ha podido reanudar este envío.', done: 'Envío recibido.' },
  en: { title: 'Pending family deliveries', loading: 'Finding pending deliveries…', empty: 'There are no pending deliveries.',
    error: 'Could not load deliveries.', archive: 'Document dossier', campaign: 'Campaign draft',
    production: 'Production board', pending: 'In progress', failed: 'Waiting to send', revision: 'Sent revision',
    open: 'Open receipt', retry: 'Resume send', retrying: 'Resuming…',
    retryError: 'Could not resume this delivery.', done: 'Delivery received.' },
};

export default function PendingFamilySends({ deckId, focus }) {
  const { lang, t } = useApp();
  const copy = labels[lang] || labels.es;
  const path = '/api/decks/' + encodeURIComponent(deckId);
  const [busy, setBusy] = useState('');
  const [failed, setFailed] = useState('');
  const [done, setDone] = useState(false);
  const result = useAsync(async () => {
    const response = await fetch(path + '/family-pending-sends');
    if (!response.ok) throw new Error();
    return response.json();
  }, [path]);

  const panel = useRef(null);
  useEffect(() => {
    if (focus) {
      panel.current.focus({ preventScroll: true });
      panel.current.scrollIntoView({ block: 'center' });
    }
  }, [focus]);

  async function retry(id) {
    setBusy(id);
    setDone(false);
    setFailed('');
    try {
      const response = await fetch(path + '/family-sends/' + encodeURIComponent(id) + '/retry', { method: 'POST' });
      if (!response.ok) throw new Error();
      const receipt = await response.json();
      if (receipt.status === 'done') setDone(true);
      if (receipt.status === 'failed' || receipt.status === 'missing') setFailed(id);
      result.reload();
    } catch {
      setFailed(id);
    } finally {
      setBusy('');
    }
  }

  return <section ref={panel} tabIndex={focus ? -1 : undefined} className="panel space-y-2" aria-label={copy.title}>
    <h2 className="font-semibold">{copy.title}</h2>
    {result.loading && <Busy label={copy.loading} />}
    {result.error && <p className="help" role="alert">{copy.error}{' '}
      <button className="btn-link" type="button" onClick={result.reload}>{t('retry')}</button>
    </p>}
    {done && <p className="help" role="status">{copy.done}</p>}
    {!result.loading && !result.error && <>
      {!result.data.items.length && <p className="help" role="status">{copy.empty}</p>}
      <ul className="divide-y">
        {result.data.items.map(({ destination, receipt, title, source, open_url }) =>
          <li key={receipt.request_id} className="space-y-2 py-2 [overflow-wrap:anywhere]">
            <p className="font-semibold">{copy[destination]} · {copy[receipt.status]}</p>
            {title && <p className="help">{title}</p>}
            {source?.revision && <p className="help">{copy.revision} {source.revision}</p>}
            <div className="flex flex-wrap gap-2">
              {open_url && <a className="btn btn-sm min-h-11 sm:min-h-0" href={open_url}>{copy.open}</a>}
              <button className="btn btn-sm min-h-11 sm:min-h-0" type="button" disabled={!!busy}
                onClick={() => retry(receipt.request_id)}>{receipt.request_id === busy ? copy.retrying : copy.retry}</button>
            </div>
            {failed === receipt.request_id && <p className="help" role="alert">{copy.retryError}</p>}
          </li>)}
      </ul>
    </>}
  </section>;
}
