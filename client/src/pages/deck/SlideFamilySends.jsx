import React, { useState } from 'react';
import { useApp } from '../../App.jsx';
import { Busy, useAsync } from '../../components/ui.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';
import FamilyOutbox from './FamilyOutbox.jsx';

const labels = {
  es: { title: 'Envíos de esta diapositiva', loading: 'Cargando envíos…', error: 'No se han podido consultar los envíos.',
    empty: 'Aún no hay envíos registrados de esta diapositiva.', sentRevision: 'Revisión enviada', openSent: 'Abrir revisión enviada',
    archive: 'Expediente documental', campaign: 'Borrador de campaña', production: 'Montaje',
    done: 'Recibido', pending: 'En proceso', failed: 'Pendiente de enviar' },
  en: { title: 'Deliveries from this slide', loading: 'Loading deliveries…', error: 'Could not load the deliveries.',
    empty: 'There are no recorded deliveries from this slide.', sentRevision: 'Sent revision', openSent: 'Open sent revision',
    archive: 'Document dossier', campaign: 'Campaign draft', production: 'Production board',
    done: 'Received', pending: 'In progress', failed: 'Waiting to send' },
};

export default function SlideFamilySends({ deckId, slide, hasDraft }) {
  const { lang } = useApp();
  const copy = labels[lang] || labels.es;
  const [open, setOpen] = useState(false);
  const [version, setVersion] = useState(0);
  return <details className="panel" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    {open && <>
      <FamilyOutbox deckId={deckId} lang={lang} editorSlide={slide} hasDraft={hasDraft}
        onSent={() => setVersion(current => current + 1)} />
      <Deliveries deckId={deckId} slideId={slide.id} copy={copy} lang={lang} version={version} />
    </>}
  </details>;
}

function Deliveries({ deckId, slideId, copy, lang, version }) {
  const { t } = useApp();
  const state = useAsync(async () => {
    const url = '/api/decks/' + encodeURIComponent(deckId) + '/slides/' + encodeURIComponent(slideId) + '/family-sends';
    const response = await fetch(url);
    if (!response.ok) throw new Error();
    return response.json();
  }, [deckId, slideId, version]);

  if (state.loading) return <Busy label={copy.loading} />;
  if (state.error) return <div className="mt-2 space-y-2">
    <p className="help" role="alert">{copy.error}</p>
    <button className="btn btn-sm" type="button" onClick={state.reload}>{t('retry')}</button>
  </div>;
  if (!state.data.items.length) return <p className="mt-2 help">{copy.empty}</p>;
  return <ul className="mt-2 divide-y">
    {state.data.items.map(({ source, destination, receipt, preview }) => {
      const result = receipt.result;
      const address = result?.locator ? result.uri.split('#')[0] + '#' + encodeURIComponent(result.locator) : result?.uri;
      return <li className="space-y-1 py-2 [overflow-wrap:anywhere]" key={receipt.request_id}>
        <p className="font-semibold">{copy[destination]} · {copy[receipt.status]}</p>
        {source.revision && <p className="help">{copy.sentRevision} {source.revision}</p>}
        {address && <FamilyLinks className="help" lang={lang}>{address}</FamilyLinks>}
        {preview && <a className="btn btn-sm min-h-11 sm:min-h-0" href={preview.url} target="_blank" rel="noreferrer">{copy.openSent}</a>}
      </li>;
    })}
  </ul>;
}
