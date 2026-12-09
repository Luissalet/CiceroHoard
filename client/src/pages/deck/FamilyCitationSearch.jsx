import React, { useState } from 'react';
import { Busy, Field } from '../../components/ui.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';

const labels = {
  es: { title: 'Buscar pasajes en la familia', query: 'Palabras del pasaje', search: 'Buscar',
    loading: 'Buscando en la memoria central…', empty: 'No se han encontrado pasajes.',
    error: 'La memoria central no ha podido responder.', untitled: 'Fuente de la familia',
    cite: 'Citar en esta diapositiva', citing: 'Añadiendo la cita…', cited: 'Cita añadida.',
    citeError: 'No se ha podido añadir la cita.' },
  en: { title: 'Search for family passages', query: 'Words in the passage', search: 'Search',
    loading: 'Searching central memory…', empty: 'No passages found.',
    error: 'Central memory could not answer.', untitled: 'Family source',
    cite: 'Cite on this slide', citing: 'Adding citation…', cited: 'Citation added.',
    citeError: 'Could not add the citation.' },
};

export default function FamilyCitationSearch({ lang, disabled, onCite }) {
  const copy = labels[lang] || labels.es;
  const [query, setQuery] = useState('');
  const [result, setResult] = useState(null);
  const [state, setState] = useState('');

  async function search(event) {
    event.preventDefault();
    setState('loading');
    setResult(null);
    try {
      const response = await fetch('/api/family/sources?' + new URLSearchParams({ query: query.trim() }));
      if (!response.ok) throw new Error();
      setResult((await response.json()).items);
      setState('');
    } catch {
      setState('error');
    }
  }

  return <details>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    <form className="mt-2 space-y-2" role="search" aria-label={copy.title} onSubmit={search}>
      <Field label={copy.query}>
        <input className="field" value={query} onChange={event => setQuery(event.target.value)} />
      </Field>
      <button className="btn btn-sm" disabled={state === 'loading' || !query.trim()}>{copy.search}</button>
    </form>
    {state === 'loading' && <Busy label={copy.loading} />}
    {state === 'error' && <p className="help" role="alert">{copy.error}</p>}
    {state === 'citeError' && <p className="help" role="alert">{copy.citeError}</p>}
    {result?.length === 0 && <p className="help">{copy.empty}</p>}
    {!!result?.length && <ul className="divide-y">
      {result.map((item, index) => <li className="space-y-1 py-2 [overflow-wrap:anywhere]" key={index}>
        <p className="font-semibold">{item.title || copy.untitled}</p>
        <p className="text-sm">{item.text}</p>
        <FamilyLinks className="help" lang={lang}>{item.uri}</FamilyLinks>
        <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={disabled || state === 'citing'}
          onClick={async () => {
            setState('citing');
            setState(await onCite(item, copy) ? '' : 'citeError');
          }}>{copy.cite}</button>
      </li>)}
    </ul>}
  </details>;
}
