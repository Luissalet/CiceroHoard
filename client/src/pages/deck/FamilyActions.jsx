import React, { lazy, Suspense, useState } from 'react';
import { go, useApp } from '../../App.jsx';
import DeckRelations from './DeckRelations.jsx';
import FamilyOutbox from './FamilyOutbox.jsx';
import FamilyInbox from './FamilyInbox.jsx';
import FamilyReceiptForm, { styleLabels } from './FamilyReceiptForm.jsx';

const StyleVariant = lazy(() => import('./StyleVariant.jsx'));

const labels = {
  es: { family: 'Familia', address: 'Dirección del elemento', add: 'Añadir como fuente',
    adding: 'Añadiendo…', empty: 'Este elemento no tiene texto disponible.',
    missing: 'No se ha encontrado el elemento.', failed: 'No se ha podido incorporar la fuente. Inténtalo de nuevo.',
    badAddress: 'Escribe una dirección de la familia.', memory: 'La memoria central no ha podido contestar.',
    publish: 'Publicar ficha en la memoria central', publishing: 'Publicando…', published: 'Ficha publicada.',
    queued: 'Ficha guardada para el próximo intento de publicación.', publishFailed: 'No se ha podido publicar la ficha.' },
  en: { family: 'Family', address: 'Item address', add: 'Add as a source',
    adding: 'Adding…', empty: 'This item has no available text.',
    missing: 'The item could not be found.', failed: 'Could not add the source. Try again.',
    badAddress: 'Enter a family address.', memory: 'The central memory could not answer.',
    publish: 'Publish card to central memory', publishing: 'Publishing…', published: 'Card published.',
    queued: 'Card saved for the next publication attempt.', publishFailed: 'Could not publish the card.' },
};

export default function FamilyActions({ deckId }) {
  const { lang, refresh, t } = useApp();
  const [familyOpened, setFamilyOpened] = useState(false);
  const copy = labels[lang] || labels.es;
  const [uri, setUri] = useState('');
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState('');
  const [publishState, setPublishState] = useState('');
  const publish = async () => {
    setPublishState('publishing');
    try {
      const response = await fetch(`/api/decks/${encodeURIComponent(deckId)}/memory`, { method: 'POST' });
      if (!response.ok) {
        setPublishState('publishFailed');
        return;
      }
      const result = await response.json();
      setPublishState(result.status === 'queued' ? 'queued' : 'published');
    } catch {
      setPublishState('publishFailed');
    }
  };

  const add = async (event) => {
    event.preventDefault();
    setError('');
    setAdding(true);
    try {
      const response = await fetch(`/api/decks/${encodeURIComponent(deckId)}/sources/family`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ uri }),
      });
      const result = await response.json();
      if (!response.ok) {
        const label = { source_empty: 'empty', not_found: 'missing', source_address: 'badAddress', memory_unavailable: 'memory' }[result.code];
        setError(copy[label] || copy.failed);
        return;
      }
      refresh();
      go(`source/${result.id}`);
    } catch {
      setError(copy.failed);
    } finally {
      setAdding(false);
    }
  };

  return (
    <details className="mt-2" onToggle={event => {
      if (event.target === event.currentTarget && event.currentTarget.open) setFamilyOpened(true);
    }}>
      <summary className="label cursor-pointer">{copy.family}</summary>
      <form className="mt-2 space-y-2" onSubmit={add}>
        <label className="block">
          <span className="label">{copy.address}</span>
          <input className="field" placeholder="hoard://…" required disabled={adding} value={uri}
                 onChange={event => setUri(event.target.value)} />
        </label>
        <button type="submit" className="btn btn-sm" disabled={adding}>{adding ? copy.adding : copy.add}</button>
      </form>
      {error && <p className="help mt-2" role="alert">{error}</p>}
      <button type="button" className="btn btn-sm mt-2" disabled={publishState === 'publishing'} onClick={publish}>
        {publishState === 'publishing' ? copy.publishing : copy.publish}
      </button>
      {publishState && publishState !== 'publishing' &&
        <p className="help mt-1" role={publishState === 'publishFailed' ? 'alert' : 'status'}>{copy[publishState]}</p>}
      <DeckRelations deckId={deckId} lang={lang} />
      <FamilyOutbox deckId={deckId} lang={lang} />
      <FamilyInbox deckId={deckId} />
      {familyOpened && <Suspense fallback={<p className="help" role="status">{t('loading')}</p>}>
        <StyleVariant deckId={deckId} />
      </Suspense>}
      <FamilyReceiptForm action={styleLabels} url={'/api/decks/' + encodeURIComponent(deckId) + '/family-style'}
                         referenceUrl={'/api/decks/' + encodeURIComponent(deckId) + '/family-ref'} />
    </details>
  );
}
