import React, { useEffect, useState } from 'react';
import { Field } from '../../components/ui.jsx';
import SlideFrame from '../../components/SlideFrame.jsx';

const labels = {
  es: { title: 'Buscar en diapositivas', query: 'Título, texto o notas', search: 'Buscar',
    scope: 'Buscar en', all: 'Toda la biblioteca', clear: 'Limpiar búsqueda',
    loading: 'Buscando diapositivas…', empty: 'Ninguna diapositiva coincide con la búsqueda.',
    error: 'No se ha podido completar la búsqueda.', more: 'Mostrar más', slide: 'Diapositiva',
    preview: 'Vista previa', previewLoading: 'Cargando diapositiva…',
    previewError: 'No se ha podido cargar la diapositiva.',
    fields: { title: '', body: 'Texto', notes: 'Notas' } },
  en: { title: 'Search inside slides', query: 'Title, text or notes', search: 'Search',
    scope: 'Search in', all: 'Entire library', clear: 'Clear search',
    loading: 'Searching slides…', empty: 'No slides match your search.',
    error: 'Could not search slides.', more: 'Show more', slide: 'Slide',
    preview: 'Preview', previewLoading: 'Loading slide…',
    previewError: 'Could not load the slide.',
    fields: { title: '', body: 'Text', notes: 'Notes' } },
};

function ResultPreview({ item, copy, title }) {
  const [state, setState] = useState('loading');
  return <section className="min-w-0 space-y-1" aria-label={copy.preview + ' · ' + title}>
    {state === 'loading' && <p className="help" role="status">{copy.previewLoading}</p>}
    {state === 'error'
      ? <p className="help" role="alert">{copy.previewError}</p>
      : <SlideFrame src={item.preview_url} title={title} onLoad={event => {
        setState(event.currentTarget.contentDocument?.contentType === 'text/html' ? 'ready' : 'error');
      }} />}
  </section>;
}

const storageKey = 'cicero-slide-search';

function readSearch(decks) {
  try {
    const saved = JSON.parse(window.sessionStorage.getItem(storageKey));
    if (saved?.text) return { text: saved.text, deckId: decks.some(deck => deck.id === saved.deckId) ? saved.deckId : '' };
  } catch {
    // The form still works without browser storage.
  }
  return { text: '', deckId: '' };
}

function rememberSearch(search) {
  try {
    if (search) window.sessionStorage.setItem(storageKey, JSON.stringify(search));
    else window.sessionStorage.removeItem(storageKey);
  } catch {
    // Storage is optional for the current search.
  }
}

export default function SlideSearch({ lang, untitled, decks }) {
  const copy = labels[lang] || labels.es;
  const [initial] = useState(() => readSearch(decks));
  const [query, setQuery] = useState(initial.text);
  const [scope, setScope] = useState(initial.deckId);
  const [open, setOpen] = useState(Boolean(initial.text));
  const [submitted, setSubmitted] = useState(initial.text ? initial : null);
  const [result, setResult] = useState(null);
  const [state, setState] = useState('');
  const [previewId, setPreviewId] = useState(null);

  async function search({ text, deckId }, offset = 0, signal) {
    setState('loading');
    if (!offset) {
      setResult(null);
      setPreviewId(null);
    }
    try {
      const params = new URLSearchParams({ query: text, offset });
      if (deckId) params.set('deck_id', deckId);
      const response = await fetch('/api/slides/search?' + params, { signal });
      if (!response.ok) throw new Error();
      const page = await response.json();
      if (signal?.aborted) return;
      setResult(current => ({ ...page, items: offset ? [...current.items, ...page.items] : page.items }));
      setState('ready');
    } catch {
      if (!signal?.aborted) setState('error');
    }
  }

  useEffect(() => {
    if (!submitted) return undefined;
    const controller = new AbortController();
    search(submitted, 0, controller.signal);
    return () => controller.abort();
  }, [submitted]);

  function clearSearch() {
    rememberSearch(null);
    setSubmitted(null);
    setQuery('');
    setScope('');
    setResult(null);
    setPreviewId(null);
    setState('');
  }

  return <details className="panel" open={open} onToggle={event => {
    const opened = event.currentTarget.open;
    setOpen(opened);
    if (!opened) setPreviewId(null);
  }}>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    <form className="mt-3 flex flex-wrap items-end gap-2" role="search" aria-label={copy.title} onSubmit={event => {
      event.preventDefault();
      const text = query.trim();
      if (text) {
        const next = { text, deckId: scope };
        rememberSearch(next);
        setState('loading');
        setSubmitted(next);
      }
    }}>
      <div className="min-w-0 flex-1 basis-52">
        <Field label={copy.query}>
          <input type="search" className="field min-h-11 sm:min-h-0" value={query} onChange={event => setQuery(event.target.value)} />
        </Field>
      </div>
      <div className="min-w-0 flex-1 basis-44">
        <Field label={copy.scope}>
          <select className="field w-full min-w-0 min-h-11 sm:min-h-0" value={scope} onChange={event => setScope(event.target.value)}>
            <option value="">{copy.all}</option>
            {decks.map(deck => <option key={deck.id} value={deck.id}>{deck.title}</option>)}
          </select>
        </Field>
      </div>
      <button type="submit" className="btn btn-primary min-h-11 sm:min-h-0" disabled={!query.trim() || state === 'loading'}>
        {copy.search}
      </button>
      {submitted && <button type="button" className="btn min-h-11 sm:min-h-0" disabled={state === 'loading'}
                            onClick={clearSearch}>{copy.clear}</button>}
    </form>
    {state === 'loading' && <p className="help mt-2" role="status">{copy.loading}</p>}
    {state === 'error' && <p className="help mt-2" role="alert">{copy.error}</p>}
    {state === 'ready' && !result?.items.length && <p className="help mt-2" role="status">{copy.empty}</p>}
    {!!result?.items.length && <ul className="mt-3 space-y-3">
      {result.items.map(item => {
        const title = item.title || untitled;
        const open = previewId === item.slide_id;
        return <li key={item.slide_id} className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <a className="min-w-0 text-sm font-semibold underline [overflow-wrap:anywhere]" href={item.editor_url}>{title}</a>
            <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" aria-expanded={open}
                    aria-label={copy.preview + ' · ' + title} onClick={() => setPreviewId(open ? null : item.slide_id)}>
              {copy.preview}
            </button>
          </div>
          <p className="help [overflow-wrap:anywhere]">{item.deck_title} · {copy.slide} {item.position}</p>
          {item.field !== 'title' && (
            <p className="help [overflow-wrap:anywhere]">{copy.fields[item.field]} · {item.excerpt}</p>
          )}
          {open && <ResultPreview item={item} copy={copy} title={title} />}
        </li>;
      })}
    </ul>}
    {result?.next_offset != null && <button className="btn btn-sm mt-2" disabled={state === 'loading'} type="button"
      onClick={() => search(submitted, result.next_offset)}>{copy.more}</button>}
  </details>;
}
