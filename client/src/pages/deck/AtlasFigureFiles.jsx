import React, { useState } from 'react';
import { Busy, Field, useAsync } from '../../components/ui.jsx';

const labels = {
  es: { title: 'Nombre del archivo', search: 'Buscar archivos', noFiles: 'No se han encontrado archivos.',
    loading: 'Buscando en Atlas…', failed: 'No se han podido leer los archivos del proyecto.',
    offline: 'Sin archivo vigente', next: 'Más archivos', previous: 'Archivos anteriores', retry: 'Reintentar' },
  en: { title: 'File name', search: 'Search files', noFiles: 'No matching files.',
    loading: 'Searching Atlas…', failed: 'Could not load the project files.',
    offline: 'No current file', next: 'More files', previous: 'Previous files', retry: 'Retry' },
};

export default function AtlasFigureFiles({ project, lang, onChoose, disabled }) {
  const copy = labels[lang] || labels.es;
  const [draft, setDraft] = useState('');
  const [filter, setFilter] = useState({ query: '', pages: [0] });
  const offset = filter.pages.at(-1);
  const files = useAsync(async () => {
    const params = new URLSearchParams({ query: filter.query, offset });
    if (project) params.set('project', project);
    const route = project ? '/api/family/atlas-project-files' : '/api/family/atlas-files';
    const response = await fetch(route + '?' + params);
    if (!response.ok) throw new Error();
    return response.json();
  }, [project, filter.query, offset]);

  function search() {
    const query = draft.trim();
    if (query === filter.query && offset === 0) files.reload();
    else setFilter({ query, pages: [0] });
  }

  return <section className="space-y-2 rounded border border-[var(--line)] p-2" aria-label={copy.search}>
    <Field label={copy.title}>
      <input className="field" value={draft} disabled={disabled} onChange={event => setDraft(event.target.value)}
        onKeyDown={event => {
          if (event.key === 'Enter') { event.preventDefault(); search(); }
        }} />
    </Field>
    <button className="btn btn-sm" type="button" disabled={disabled} onClick={search}>{copy.search}</button>
    {files.loading && <Busy label={copy.loading} />}
    {!files.loading && (files.error ?
      <p className="help" role="alert">{copy.failed}{' '}
        <button type="button" className="btn-link" disabled={disabled} onClick={files.reload}>{copy.retry}</button>
      </p> :
      <>
        {files.data.items.length === 0 && <p className="help">{copy.noFiles}</p>}
        <ul className="divide-y">
          {files.data.items.map(file => <li key={file.uri}>
            <button type="button" className="btn-link min-h-11 text-left [overflow-wrap:anywhere]"
              disabled={disabled} onClick={() => onChoose(file.uri)}>
              {file.title}{file.project_title && ' · ' + file.project_title}{!file.present && ' · ' + copy.offline}
            </button>
          </li>)}
        </ul>
        <div className="flex flex-wrap gap-2">
          {filter.pages.length > 1 && <button className="btn btn-sm" type="button" disabled={disabled}
            onClick={() => setFilter({ ...filter, pages: filter.pages.slice(0, -1) })}>{copy.previous}</button>}
          {files.data.next_offset != null && <button className="btn btn-sm" type="button" disabled={disabled}
            onClick={() => setFilter({ ...filter, pages: [...filter.pages, files.data.next_offset] })}>{copy.next}</button>}
        </div>
      </>)}
  </section>;
}
