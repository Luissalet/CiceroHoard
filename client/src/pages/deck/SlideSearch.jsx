import React, { useState } from 'react';
import { Field } from '../../components/ui.jsx';

const labels = {
  es: { title: 'Buscar en diapositivas', query: 'Título, texto o notas', search: 'Buscar',
    loading: 'Buscando diapositivas…', empty: 'Ninguna diapositiva coincide con la búsqueda.',
    error: 'No se ha podido completar la búsqueda.', more: 'Mostrar más', slide: 'Diapositiva',
    fields: { title: '', body: 'Texto', notes: 'Notas' } },
  en: { title: 'Search inside slides', query: 'Title, text or notes', search: 'Search',
    loading: 'Searching slides…', empty: 'No slides match your search.',
    error: 'Could not search slides.', more: 'Show more', slide: 'Slide',
    fields: { title: '', body: 'Text', notes: 'Notes' } },
};

export default function SlideSearch({ lang, untitled }) {
  const copy = labels[lang] || labels.es;
  const [query, setQuery] = useState('');
  const [result, setResult] = useState(null);
  const [state, setState] = useState('');

  async function search(text, offset = 0) {
    setState('loading');
    if (!offset) setResult(null);
    try {
      const response = await fetch('/api/slides/search?' + new URLSearchParams({ query: text, offset }));
      if (!response.ok) throw new Error();
      const page = await response.json();
      setResult(current => ({ ...page, query: text, items: offset ? [...current.items, ...page.items] : page.items }));
      setState('ready');
    } catch {
      setState('error');
    }
  }

  return <details className="panel">
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    <form className="mt-3 flex flex-wrap items-end gap-2" role="search" aria-label={copy.title} onSubmit={event => {
      event.preventDefault();
      if (query.trim()) search(query.trim());
    }}>
      <div className="min-w-0 flex-1 basis-52">
        <Field label={copy.query}>
          <input type="search" className="field min-h-11 sm:min-h-0" value={query} onChange={event => setQuery(event.target.value)} />
        </Field>
      </div>
      <button type="submit" className="btn btn-primary min-h-11 sm:min-h-0" disabled={!query.trim() || state === 'loading'}>
        {copy.search}
      </button>
    </form>
    {state === 'loading' && <p className="help mt-2" role="status">{copy.loading}</p>}
    {state === 'error' && <p className="help mt-2" role="alert">{copy.error}</p>}
    {state === 'ready' && !result?.items.length && <p className="help mt-2" role="status">{copy.empty}</p>}
    {!!result?.items.length && <ul className="mt-3 space-y-3">
      {result.items.map(item => <li key={item.slide_id} className="min-w-0 space-y-1">
        <a className="text-sm font-semibold underline [overflow-wrap:anywhere]" href={item.editor_url}>{item.title || untitled}</a>
        <p className="help [overflow-wrap:anywhere]">{item.deck_title} · {copy.slide} {item.position}</p>
        {item.field !== 'title' && (
          <p className="help [overflow-wrap:anywhere]">{copy.fields[item.field]} · {item.excerpt}</p>
        )}
      </li>)}
    </ul>}
    {result?.next_offset != null && <button className="btn btn-sm mt-2" disabled={state === 'loading'} type="button"
      onClick={() => search(result.query, result.next_offset)}>{copy.more}</button>}
  </details>;
}
