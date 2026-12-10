import React, { useState } from 'react';
import { Busy, Field, useAsync } from '../../components/ui.jsx';

const labels = {
  es: { title: 'Buscar por título', search: 'Buscar expedientes', loading: 'Buscando expedientes…',
    empty: 'No se han encontrado expedientes.', error: 'No se han podido consultar los expedientes.',
    unavailable: 'No se ha podido obtener la revisión de este expediente.', selected: 'Expediente seleccionado',
    previous: 'Expedientes anteriores', next: 'Más expedientes' },
  en: { title: 'Search by dossier title', search: 'Search dossiers', loading: 'Finding dossiers…',
    empty: 'No matching dossiers.', error: 'Could not load dossiers.',
    unavailable: 'Could not read this dossier’s revision.', selected: 'Selected dossier',
    previous: 'Previous dossiers', next: 'More dossiers' },
};

export default function ArchiveDossierSearch({ lang, busy, onBusy, onChoose }) {
  const copy = labels[lang] || labels.es;
  const [draft, setDraft] = useState('');
  const [filter, setFilter] = useState({ query: '', offset: 0 });
  const [chosen, setChosen] = useState('');
  const [selectionError, setSelectionError] = useState(false);
  const path = '/api/family/archive-dossiers';
  const results = useAsync(async () => {
    const response = await fetch(path + '?' + new URLSearchParams(filter));
    if (!response.ok) throw new Error();
    return response.json();
  }, [filter]);

  function search() {
    setFilter({ query: draft.trim(), offset: 0 });
  }

  async function choose(item) {
    onBusy('selectingDossier');
    setSelectionError(false);
    try {
      const result = await fetch(path + '/' + encodeURIComponent(item.id));
      if (!result.ok) throw new Error();
      const dossier = await result.json();
      onChoose(dossier.reference);
      setChosen(dossier.title || item.title);
    } catch {
      setSelectionError(true);
    } finally {
      onBusy('');
    }
  }

  return <section className="mt-2 space-y-2" aria-label={copy.search}>
    <Field label={copy.title}>
      <input className="field" type="search" value={draft} disabled={!!busy}
        onChange={event => setDraft(event.target.value)} onKeyDown={event => {
          if (event.key === 'Enter') { event.preventDefault(); search(); }
        }} />
    </Field>
    <button className="btn btn-sm min-h-11 sm:min-h-0" type="button" disabled={!!busy} onClick={search}>{copy.search}</button>
    {(results.loading || busy === 'selectingDossier') && <Busy label={copy.loading} />}
    {results.error && <p className="help" role="alert">{copy.error}</p>}
    {selectionError && <p className="help" role="alert">{copy.unavailable}</p>}
    {chosen && <p className="help [overflow-wrap:anywhere]" role="status">{copy.selected} · {chosen}</p>}
    {!results.loading && results.data && <>
      {!results.data.items.length && <p className="help" role="status">{copy.empty}</p>}
      <ul className="divide-y">
        {results.data.items.map(item => <li key={item.id}>
          <button type="button" className="btn-link min-h-11 text-left [overflow-wrap:anywhere]" disabled={!!busy}
            onClick={() => choose(item)}>{item.title}</button>
        </li>)}
      </ul>
      <div className="flex flex-wrap gap-2">
        {results.data.previous_offset !== null && <button className="btn btn-sm" type="button" disabled={!!busy}
          onClick={() => setFilter({ ...filter, offset: results.data.previous_offset })}>{copy.previous}</button>}
        {results.data.next_offset !== null && <button className="btn btn-sm" type="button" disabled={!!busy}
          onClick={() => setFilter({ ...filter, offset: results.data.next_offset })}>{copy.next}</button>}
      </div>
    </>}
  </section>;
}
