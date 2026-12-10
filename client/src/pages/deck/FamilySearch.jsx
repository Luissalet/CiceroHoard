import React, { useEffect, useRef, useState } from 'react';
import { go, useApp } from '../../App.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';
import { Busy, Field } from '../../components/ui.jsx';
import FamilyAddressForm from './FamilyAddressForm.jsx';

const labels = {
  es: { title: 'Buscar fuentes en la familia', query: 'Palabras del pasaje', search: 'Buscar',
    loading: 'Buscando en la memoria central…', empty: 'No se han encontrado pasajes.',
    unavailable: 'La memoria central no ha podido contestar.', destination: 'Presentación de destino',
    add: 'Añadir pasaje', adding: 'Añadiendo…', addError: 'No se ha podido añadir el pasaje.',
    original: 'Origen', untitled: 'Fuente de la familia', choose: 'Seleccionar pasaje',
    selected: 'Pasajes seleccionados', remove: 'Quitar', batchTitle: 'Título de la presentación nueva',
    appendSlides: 'Añadir diapositivas a la presentación', appendBusy: 'Añadiendo diapositivas…',
    appendError: 'No se han podido añadir las diapositivas.',
    batchCreate: 'Crear con los pasajes seleccionados', batchSlides: 'Crear diapositivas editables',
    create: 'Crear presentación con este pasaje', creating: 'Creando presentación…', createError: 'No se ha podido crear la presentación.' },
  en: { title: 'Search for family sources', query: 'Words in the passage', search: 'Search',
    loading: 'Searching central memory…', empty: 'No passages found.',
    unavailable: 'The central memory could not answer.', destination: 'Destination presentation',
    add: 'Add passage', adding: 'Adding…', addError: 'Could not add the passage.',
    original: 'Original', untitled: 'Family source', choose: 'Select passage',
    selected: 'Selected passages', remove: 'Remove', batchTitle: 'New presentation title',
    appendSlides: 'Append slides to presentation', appendBusy: 'Adding slides…',
    appendError: 'Could not append the slides.',
    batchCreate: 'Create from selected passages', batchSlides: 'Create editable slides',
    create: 'Create a presentation from this passage', creating: 'Creating presentation…', createError: 'Could not create the presentation.' },
};

const passageKey = item => JSON.stringify([item.uri, item.text]);
let lastSearch = null;

export default function FamilySearch({ decks }) {
  const { lang, refresh } = useApp();
  const copy = labels[lang] || labels.es;
  const [restored] = useState(() => lastSearch);
  const panel = useRef(null);
  const [query, setQuery] = useState(restored?.query ?? '');
  const [target, setTarget] = useState(restored?.target ?? null);
  const [items, setItems] = useState(restored?.items ?? null);
  const [loading, setLoading] = useState(false);
  const [adding, setAdding] = useState(null);
  const [picked, setPicked] = useState(restored?.picked ?? []);
  const [batchTitle, setBatchTitle] = useState(restored?.batchTitle ?? '');
  const [creating, setCreating] = useState('');
  const appendAttempt = useRef(restored?.appendAttempt ?? null);
  const [batchError, setBatchError] = useState('');
  const [error, setError] = useState('');
  const deckId = decks.some(deck => deck.id === target) ? target : decks[0]?.id;

  useEffect(() => {
    if (!restored) return;
    const frame = requestAnimationFrame(() => {
      panel.current?.querySelector('[data-search-return="' + restored.anchor + '"]')?.scrollIntoView({ block: 'center' });
    });
    return () => cancelAnimationFrame(frame);
  }, [restored]);

  function openResult(path, anchor) {
    lastSearch = { query, target: deckId, items, picked, batchTitle, appendAttempt: appendAttempt.current, anchor };
    refresh();
    go(path);
  }

  const search = async event => {
    event.preventDefault();
    lastSearch = null;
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
      openResult(create ? `source/${result.source.id}` : `source/${result.id}`, 'passage-' + index);
    } catch {
      setError(applyError);
    } finally {
      setAdding(null);
    }
  };

  function toggle(item) {
    appendAttempt.current = null;
    const key = passageKey(item);
    setPicked(current => current.some(entry => passageKey(entry) === key)
      ? current.filter(entry => passageKey(entry) !== key)
      : [...current, item]);
  }

  async function createBatch(event, asSlides, destination) {
    event.preventDefault();
    setCreating(destination ? 'append' : 'create');
    setBatchError('');
    const errorText = destination ? copy.appendError : copy.createError;
    try {
      let url = '/api/decks/family-passages';
      let payload = { passages: picked, title: batchTitle, language: lang, as_slides: asSlides };
      if (destination) {
        const key = JSON.stringify([destination, picked]);
        if (appendAttempt.current?.key !== key) {
          const id = globalThis.crypto?.randomUUID?.() || String(Date.now()) + '-' + Math.random().toString(36).slice(2);
          appendAttempt.current = { key, id };
        }
        url = '/api/decks/' + encodeURIComponent(destination) + '/family-passages';
        payload = { passages: picked, batch_key: appendAttempt.current.id };
      }
      const response = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!response.ok) throw new Error(errorText);
      const result = await response.json();
      const first = result.slide_ids?.[0];
      const id = result.deck_id || result.deck.id;
      openResult('deck/' + encodeURIComponent(id) + (first ? '/slides?slide=' + encodeURIComponent(first) : '/brief'), 'batch');
    } catch {
      setBatchError(errorText);
    } finally {
      setCreating('');
    }
  }

  return (
    <details ref={panel} open={restored ? true : undefined} className="panel">
      <summary className="cursor-pointer font-semibold">{copy.title}</summary>
      <form className="mt-3 flex flex-wrap items-end gap-2" role="search" aria-label={copy.title} onSubmit={search}>
        <div className="min-w-0 flex-1">
          <Field label={copy.query}>
            <input type="search" className="field min-h-11 sm:min-h-0" value={query} onChange={event => setQuery(event.target.value)} />
          </Field>
        </div>
        <button type="submit" className="btn min-h-11 sm:min-h-0"
                disabled={!query.trim() || loading || adding !== null || !!creating}>{copy.search}</button>
      </form>
      <FamilyAddressForm />
      {loading && <div className="mt-3"><Busy label={copy.loading} /></div>}
      {error && <p className="help mt-3" role="alert">{error}</p>}
      {items?.length === 0 && <p className="help mt-3" role="status">{copy.empty}</p>}
      {deckId && (items?.length > 0 || picked.length > 0) && <Field label={copy.destination}>
        <select className="field min-h-11 sm:min-h-0" value={deckId} disabled={adding !== null || !!creating}
          onChange={event => { appendAttempt.current = null; setTarget(event.target.value); }}>
          {decks.map(deck => <option key={deck.id} value={deck.id}>{deck.title}</option>)}
        </select>
      </Field>}
      {!!items?.length && <div className="mt-4 space-y-3">
        <ul className="space-y-3">
          {items.map((item, index) => <li key={index} data-search-return={'passage-' + index}
            className="space-y-1 border-t border-[var(--line)] pt-3">
            <h3 className="font-semibold [overflow-wrap:anywhere]">
              <label className="flex min-h-11 items-center gap-2 sm:min-h-0">
                <input type="checkbox" className="shrink-0" aria-label={copy.choose + ' · ' + (item.title || copy.untitled)}
                       disabled={!!creating || adding !== null} onChange={() => toggle(item)}
                       checked={picked.some(entry => passageKey(entry) === passageKey(item))} />
                <span className="min-w-0">{item.title || copy.untitled}</span>
              </label>
            </h3>
            <p className="text-sm [overflow-wrap:anywhere]">{item.text}</p>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <FamilyLinks className="min-w-0 text-sm [overflow-wrap:anywhere]" lang={lang}>
                {`${copy.original} · ${item.uri}`}
              </FamilyLinks>
              <div className="flex flex-wrap gap-2">
                {deckId && <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={adding !== null || !!creating}
                                   onClick={() => apply(item, index)}>
                  {adding?.index === index && !adding.create ? copy.adding : copy.add}
                </button>}
                <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={adding !== null || !!creating}
                        onClick={() => apply(item, index, true)}>
                  {adding?.index === index && adding.create ? copy.creating : copy.create}
                </button>
              </div>
            </div>
          </li>)}
        </ul>
      </div>}
      {!!picked.length && <form className="mt-4 space-y-3 border-t border-[var(--line)] pt-3"
                               data-search-return="batch" aria-label={copy.selected} onSubmit={event => createBatch(event, true)}>
        <h3 className="font-semibold">{copy.selected} ({picked.length})</h3>
        <ol className="space-y-1">
          {picked.map(item => <li key={passageKey(item)} className="flex flex-wrap items-center gap-2">
            <span className="min-w-0 text-sm [overflow-wrap:anywhere]">{item.title || copy.untitled}</span>
            <button type="button" className="btn btn-sm" aria-label={copy.remove + ' · ' + (item.title || copy.untitled)}
                    disabled={!!creating} onClick={() => toggle(item)}>{copy.remove}</button>
          </li>)}
        </ol>
        <Field label={copy.batchTitle}>
          <input className="field" placeholder={picked[0].title || copy.untitled} value={batchTitle}
                 disabled={!!creating} onChange={event => setBatchTitle(event.target.value)} />
        </Field>
        <div className="flex flex-wrap gap-2">
          <button type="submit" className="btn btn-primary min-h-11 sm:min-h-0" disabled={!!creating || adding !== null}>
            {creating === 'create' ? copy.creating : copy.batchSlides}
          </button>
          <button type="button" className="btn min-h-11 sm:min-h-0" disabled={!!creating || adding !== null}
            onClick={event => createBatch(event, false)}>{copy.batchCreate}</button>
          {deckId && <button type="button" className="btn min-h-11 sm:min-h-0" disabled={!!creating || adding !== null}
            onClick={event => createBatch(event, true, deckId)}>{creating === 'append' ? copy.appendBusy : copy.appendSlides}</button>}
        </div>
        {batchError && <p className="help" role="alert">{batchError}</p>}
      </form>}
    </details>
  );
}
