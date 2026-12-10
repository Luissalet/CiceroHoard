import React, { useState } from 'react';
import FamilyLinks from '../../components/FamilyLinks.jsx';

const labels = {
  es: { title: 'Relaciones de la presentación', address: 'Dirección para relacionar',
    query: 'Buscar un elemento de la familia', search: 'Buscar', searching: 'Buscando en la memoria central…',
    searchFailed: 'La memoria central no ha podido responder.', noMatches: 'No se han encontrado elementos.',
    add: 'Relacionar elemento', adding: 'Relacionando…', saved: 'Relación guardada.', loading: 'Cargando relaciones…',
    empty: 'Aún no hay elementos relacionados.', retry: 'Reintentar',
    unavailable: 'El Hub no ha podido cargar las relaciones.',
    saveFailed: 'No se ha podido guardar la relación. Inténtalo de nuevo.',
    removeFailed: 'No se ha podido quitar la relación. Inténtalo de nuevo.',
    badAddress: 'Escribe una dirección de un elemento de la familia.',
    remove: 'Quitar relación', removing: 'Quitando relación…',
    presentation_link: 'Relación directa', uses_source: 'Fuente', archived_as: 'Archivo', other: 'Relacionado' },
  en: { title: 'Presentation relationships', address: 'Address to link',
    query: 'Find a family item', search: 'Search', searching: 'Searching central memory…',
    searchFailed: 'Central memory could not answer.', noMatches: 'No matching items.',
    add: 'Link item', adding: 'Linking…', saved: 'Relationship saved.', loading: 'Loading relationships…',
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
  const [query, setQuery] = useState('');
  const [hits, setHits] = useState(null);
  const [searchState, setSearchState] = useState('');
  const [pending, setPending] = useState('');
  const [saved, setSaved] = useState(false);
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

  async function search(event) {
    event.preventDefault();
    setSearchState('searching');
    setHits(null);
    try {
      const params = new URLSearchParams({ query: query.trim() });
      const url = '/api/decks/' + encodeURIComponent(deckId) + '/family-link-candidates?' + params;
      const response = await fetch(url);
      if (!response.ok) throw new Error();
      setHits((await response.json()).items);
      setSearchState('');
    } catch {
      setSearchState('searchFailed');
    }
  }

  async function add(uri, label = '') {
    setPending('adding');
    setError('');
    setSaved(false);
    try {
      const response = await fetch(route, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ uri, label }),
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
      setAddress(current => current.trim() === uri ? '' : current);
      setSaved(true);
    } catch {
      setError('saveFailed');
    } finally {
      setPending('');
    }
  }

  async function remove(item) {
    setPending(item.uri);
    setError('');
    setSaved(false);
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
        <form className="space-y-2" role="search" aria-label={copy.query} onSubmit={search}>
          <label className="block">
            <span className="label">{copy.query}</span>
            <input type="search" className="field" value={query} onChange={event => setQuery(event.target.value)} />
          </label>
          <button type="submit" className="btn btn-sm" disabled={!query.trim() || searchState === 'searching'}>
            {copy.search}
          </button>
        </form>
        {searchState && <p className="help" role={searchState === 'searchFailed' ? 'alert' : 'status'}>{copy[searchState]}</p>}
        {hits?.length === 0 && <p className="help" role="status">{copy.noMatches}</p>}
        {!!hits?.length && <ul className="divide-y">
          {hits.map(hit => <li key={hit.uri} className="space-y-1 py-2 [overflow-wrap:anywhere]">
            {hit.label && <p className="font-semibold">{hit.label}</p>}
            <FamilyLinks className="help" lang={lang}>{hit.uri}</FamilyLinks>
            <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={!!pending || loadState === 'loading'}
              aria-label={copy.add + ' · ' + (hit.label || hit.uri)} onClick={() => add(hit.uri, hit.label)}>{copy.add}</button>
          </li>)}
        </ul>}
        <form className="space-y-2" onSubmit={event => { event.preventDefault(); add(address.trim()); }}>
          <label className="block">
            <span className="label">{copy.address}</span>
            <input className="field" placeholder="hoard://…" required value={address}
                   disabled={!!pending} onChange={event => setAddress(event.target.value)} />
          </label>
          <button type="submit" className="btn btn-sm" disabled={!!pending || loadState === 'loading'}>
            {pending === 'adding' ? copy.adding : copy.add}
          </button>
        </form>
        {saved && <p className="help" role="status">{copy.saved}</p>}
        {error && <p className="help" role="alert">{copy[error]}</p>}
      </div>
    </details>
  );
}
