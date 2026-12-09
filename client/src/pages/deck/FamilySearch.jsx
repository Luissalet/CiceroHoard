import React, { useState } from 'react';
import { go, useApp } from '../../App.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';
import { Busy, Field } from '../../components/ui.jsx';
import FamilyAddressForm from './FamilyAddressForm.jsx';

const labels = {
  es: { title: 'Buscar fuentes en la familia', query: 'Palabras del pasaje', search: 'Buscar',
    loading: 'Buscando en la memoria central…', empty: 'No se han encontrado pasajes.',
    unavailable: 'La memoria central no ha podido contestar.', destination: 'Presentación de destino',
    add: 'Añadir pasaje', adding: 'Añadiendo…', addError: 'No se ha podido añadir el pasaje.',
    original: 'Origen', untitled: 'Fuente de la familia',
    create: 'Crear presentación con este pasaje', creating: 'Creando presentación…', createError: 'No se ha podido crear la presentación.' },
  en: { title: 'Search for family sources', query: 'Words in the passage', search: 'Search',
    loading: 'Searching central memory…', empty: 'No passages found.',
    unavailable: 'The central memory could not answer.', destination: 'Destination presentation',
    add: 'Add passage', adding: 'Adding…', addError: 'Could not add the passage.',
    original: 'Original', untitled: 'Family source',
    create: 'Create a presentation from this passage', creating: 'Creating presentation…', createError: 'Could not create the presentation.' },
};

export default function FamilySearch({ decks }) {
  const { lang, refresh } = useApp();
  const copy = labels[lang] || labels.es;
  const [query, setQuery] = useState('');
  const [target, setTarget] = useState(null);
  const [items, setItems] = useState(null);
  const [loading, setLoading] = useState(false);
  const [adding, setAdding] = useState(null);
  const [error, setError] = useState('');
  const deckId = decks.some(deck => deck.id === target) ? target : decks[0]?.id;

  const search = async event => {
    event.preventDefault();
    setLoading(true);
    setItems(null);
    setError('');
    try {
      const response = await fetch(`/api/family/sources?${new URLSearchParams({ query: query.trim() })}`);
      if (!response.ok) throw new Error(copy.unavailable);
      setItems((await response.json()).items);
    } catch {
      setError(copy.unavailable);
    } finally {
      setLoading(false);
    }
  };

  const apply = async (item, index, create = false) => {
    const applyError = create ? copy.createError : copy.addError;
    setAdding({ index, create });
    setError('');
    try {
      const url = create ? '/api/decks/family' : `/api/decks/${encodeURIComponent(deckId)}/sources/family/passage`;
      const response = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(create ? { ...item, language: lang } : item),
      });
      if (!response.ok) throw new Error(applyError);
      const result = await response.json();
      refresh();
      go(create ? `source/${result.source.id}` : `source/${result.id}`);
    } catch {
      setError(applyError);
    } finally {
      setAdding(null);
    }
  };

  return (
    <details className="panel">
      <summary className="cursor-pointer font-semibold">{copy.title}</summary>
      <form className="mt-3 flex flex-wrap items-end gap-2" role="search" aria-label={copy.title} onSubmit={search}>
        <div className="min-w-0 flex-1">
          <Field label={copy.query}>
            <input type="search" className="field min-h-11 sm:min-h-0" value={query} onChange={event => setQuery(event.target.value)} />
          </Field>
        </div>
        <button type="submit" className="btn min-h-11 sm:min-h-0"
                disabled={!query.trim() || loading || adding !== null}>{copy.search}</button>
      </form>
      <FamilyAddressForm />
      {loading && <div className="mt-3"><Busy label={copy.loading} /></div>}
      {error && <p className="help mt-3" role="alert">{error}</p>}
      {items?.length === 0 && <p className="help mt-3" role="status">{copy.empty}</p>}
      {!!items?.length && <div className="mt-4 space-y-3">
        {deckId && <Field label={copy.destination}>
          <select className="field min-h-11 sm:min-h-0" value={deckId} disabled={adding !== null} onChange={event => setTarget(event.target.value)}>
            {decks.map(deck => <option key={deck.id} value={deck.id}>{deck.title}</option>)}
          </select>
        </Field>}
        <ul className="space-y-3">
          {items.map((item, index) => <li key={index} className="space-y-1 border-t border-[var(--line)] pt-3">
            <h3 className="font-semibold [overflow-wrap:anywhere]">{item.title || copy.untitled}</h3>
            <p className="text-sm [overflow-wrap:anywhere]">{item.text}</p>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <FamilyLinks className="min-w-0 text-sm [overflow-wrap:anywhere]" lang={lang}>
                {`${copy.original} · ${item.uri}`}
              </FamilyLinks>
              <div className="flex flex-wrap gap-2">
                {deckId && <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={adding !== null}
                                   onClick={() => apply(item, index)}>
                  {adding?.index === index && !adding.create ? copy.adding : copy.add}
                </button>}
                <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={adding !== null}
                        onClick={() => apply(item, index, true)}>
                  {adding?.index === index && adding.create ? copy.creating : copy.create}
                </button>
              </div>
            </div>
          </li>)}
        </ul>
      </div>}
    </details>
  );
}
