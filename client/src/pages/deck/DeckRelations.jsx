import React, { useState } from 'react';
import FamilyLinks from '../../components/FamilyLinks.jsx';

const labels = {
  es: { title: 'Relaciones de la presentación', address: 'Dirección para relacionar',
    add: 'Relacionar elemento', adding: 'Relacionando…', loading: 'Cargando relaciones…',
    empty: 'Aún no hay elementos relacionados.', retry: 'Reintentar',
    unavailable: 'El Hub no ha podido cargar las relaciones.',
    saveFailed: 'No se ha podido guardar la relación. Inténtalo de nuevo.',
    removeFailed: 'No se ha podido quitar la relación. Inténtalo de nuevo.',
    badAddress: 'Escribe una dirección de un elemento de la familia.',
    remove: 'Quitar relación', removing: 'Quitando relación…',
    presentation_link: 'Relación directa', uses_source: 'Fuente', archived_as: 'Archivo', other: 'Relacionado' },
  en: { title: 'Presentation relationships', address: 'Address to link',
    add: 'Link item', adding: 'Linking…', loading: 'Loading relationships…',
    empty: 'There are no related items yet.', retry: 'Retry',
    unavailable: 'The Hub could not load relationships.',
    saveFailed: 'Could not save the relationship. Try again.',
    removeFailed: 'Could not remove the relationship. Try again.',
    badAddress: 'Enter the address of a family item.',
    remove: 'Remove relationship', removing: 'Removing relationship…',
    presentation_link: 'Direct relationship', uses_source: 'Source', archived_as: 'Archive', other: 'Related' },
};

export default function DeckRelations({ deckId, lang }) {
  const copy = labels[lang] || labels.es;
  const route = '/api/decks/' + encodeURIComponent(deckId) + '/family-links';
  const [items, setItems] = useState([]);
  const [loadState, setLoadState] = useState('');
  const [address, setAddress] = useState('');
  const [pending, setPending] = useState('');
  const [error, setError] = useState('');

  async function load() {
    setLoadState('loading');
    try {
      const response = await fetch(route);
      if (!response.ok) throw new Error();
      const result = await response.json();
      setItems(result.items);
      setLoadState('ready');
    } catch {
      setLoadState('unavailable');
    }
  }

  async function add(event) {
    event.preventDefault();
    setPending('adding');
    setError('');
    try {
      const response = await fetch(route, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ uri: address.trim() }),
      });
      const item = await response.json();
      if (!response.ok) {
        setError(item.code === 'source_address' ? 'badAddress' : 'saveFailed');
        return;
      }
      const root = item.uri.split('#')[0];
      setItems(current => [
        ...current.filter(link => !(link.removable && link.uri.split('#')[0] === root)),
        item,
      ]);
      setAddress('');
    } catch {
      setError('saveFailed');
    } finally {
      setPending('');
    }
  }

  async function remove(item) {
    setPending(item.uri);
    setError('');
    try {
      const response = await fetch(route + '?' + new URLSearchParams({ uri: item.uri }), { method: 'DELETE' });
      if (!response.ok) throw new Error();
      setItems(current => current.filter(link => link !== item));
    } catch {
      setError('removeFailed');
    } finally {
      setPending('');
    }
  }

  return (
    <details className="mt-3" onToggle={event => {
      if (event.currentTarget.open && loadState !== 'loading' && !pending) load();
    }}>
      <summary className="label cursor-pointer">{copy.title}</summary>
      <div className="mt-2 space-y-2">
        {loadState === 'loading' && <p className="help" role="status">{copy.loading}</p>}
        {loadState === 'unavailable' && (
          <div className="flex flex-wrap items-center gap-2">
            <p className="help" role="alert">{copy.unavailable}</p>
            <button type="button" className="btn btn-sm" onClick={load}>{copy.retry}</button>
          </div>
        )}
        {loadState === 'ready' && !items.length && <p className="help" role="status">{copy.empty}</p>}
        {!!items.length && (
          <ul className="space-y-2">
            {items.map((item, index) => (
              <li key={JSON.stringify([item.relation, item.uri, index])} className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <div className="min-w-0">
                  <div className="help [overflow-wrap:anywhere]">
                    {copy[item.relation] || copy.other}{item.label && (' · ' + item.label)}
                  </div>
                  <FamilyLinks lang={lang} className="min-w-0 [overflow-wrap:anywhere]">{item.uri}</FamilyLinks>
                </div>
                {item.removable && (
                  <button type="button" className="btn btn-sm" disabled={!!pending || loadState === 'loading'}
                          onClick={() => remove(item)}>{pending === item.uri ? copy.removing : copy.remove}</button>
                )}
              </li>
            ))}
          </ul>
        )}
        <form className="space-y-2" onSubmit={add}>
          <label className="block">
            <span className="label">{copy.address}</span>
            <input className="field" placeholder="hoard://…" required value={address}
                   disabled={!!pending} onChange={event => setAddress(event.target.value)} />
          </label>
          <button type="submit" className="btn btn-sm" disabled={!!pending || loadState === 'loading'}>
            {pending === 'adding' ? copy.adding : copy.add}
          </button>
        </form>
        {error && <p className="help" role="alert">{copy[error]}</p>}
      </div>
    </details>
  );
}
