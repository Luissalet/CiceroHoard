import React, { useState } from 'react';
import { go, useApp } from '../../App.jsx';

const labels = {
  es: { family: 'Familia', address: 'Dirección del elemento', add: 'Añadir como fuente',
    adding: 'Añadiendo…', empty: 'Este elemento no tiene texto disponible.',
    missing: 'No se ha encontrado el elemento.', failed: 'No se ha podido incorporar la fuente. Inténtalo de nuevo.',
    badAddress: 'Escribe una dirección de la familia.', memory: 'La memoria central no ha podido contestar.' },
  en: { family: 'Family', address: 'Item address', add: 'Add as a source',
    adding: 'Adding…', empty: 'This item has no available text.',
    missing: 'The item could not be found.', failed: 'Could not add the source. Try again.',
    badAddress: 'Enter a family address.', memory: 'The central memory could not answer.' },
};

export default function FamilyActions({ deckId }) {
  const { lang, refresh } = useApp();
  const copy = labels[lang] || labels.es;
  const [uri, setUri] = useState('');
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState('');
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
    <details className="mt-2">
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
    </details>
  );
}
