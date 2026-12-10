import React, { lazy, Suspense, useState } from 'react';
import { useApp } from '../../App.jsx';
import { Busy, Field, useAsync } from '../../components/ui.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';

const ReceivedSectionReuse = lazy(() => import('./ReceivedSectionReuse.jsx'));

const labels = {
  es: { title: 'Entregas recibidas', loading: 'Leyendo entregas…', empty: 'Aún no hay entregas recibidas.',
    query: 'Buscar entregas', search: 'Buscar', clear: 'Limpiar búsqueda', noMatches: 'No hay entregas que coincidan.',
    error: 'No se han podido leer las entregas.', sections: 'Secciones', style: 'Variante de estilo', figure: 'Figura renovada',
    previous: 'Anterior', next: 'Siguiente', refresh: 'Actualizar lista', source: 'Origen', revision: 'Revisión', slide: 'Diapositiva' },
  en: { title: 'Received deliveries', loading: 'Loading deliveries…', empty: 'No deliveries received yet.',
    query: 'Search deliveries', search: 'Search', clear: 'Clear search', noMatches: 'No matching deliveries.',
    error: 'Could not load deliveries.', sections: 'Sections', style: 'Style variant', figure: 'Updated figure',
    previous: 'Previous', next: 'Next', refresh: 'Refresh list', source: 'Source', revision: 'Revision', slide: 'Slide' },
};

export default function FamilyInbox({ deckId }) {
  const { lang } = useApp();
  const copy = labels[lang] || labels.es;
  const [open, setOpen] = useState(false);
  return <details className="panel mt-2" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    {open && <ReceiptList copy={copy} lang={lang} deckId={deckId} />}
  </details>;
}

function ReceiptList({ copy, lang, deckId }) {
  const [pages, setPages] = useState([0]);
  const [draft, setDraft] = useState('');
  const [filter, setFilter] = useState('');
  const offset = pages.at(-1);
  const receipts = useAsync(async () => {
    const query = new URLSearchParams({ offset });
    if (deckId) query.set('deck_id', deckId);
    if (filter) query.set('query', filter);
    const response = await fetch('/api/family/deliveries?' + query);
    if (!response.ok) throw new Error();
    return response.json();
  }, [deckId, offset, filter]);
  const items = receipts.data?.items || [];

  function search(query) {
    if (filter === query && offset === 0) receipts.reload();
    else {
      setPages([0]);
      setFilter(query);
    }
  }

  return <div className="mt-3 space-y-3">
    <form className="space-y-2" role="search" aria-label={copy.query} onSubmit={event => {
      event.preventDefault();
      search(draft.trim());
    }}>
      <Field label={copy.query}>
        <input type="search" className="field" value={draft} onChange={event => setDraft(event.target.value)} />
      </Field>
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn btn-sm" disabled={receipts.loading}>{copy.search}</button>
        {(draft || filter) && <button type="button" className="btn btn-sm" onClick={() => {
          setDraft('');
          search('');
        }}>{copy.clear}</button>}
      </div>
    </form>
    {receipts.loading && <Busy label={copy.loading} />}
    {!receipts.loading && receipts.error && <p className="help" role="alert">{copy.error}</p>}
    {!receipts.loading && !receipts.error && <>{items.length === 0 ?
      <p className="help" role="status">{filter ? copy.noMatches : copy.empty}</p> :
      <ul className="divide-y [overflow-wrap:anywhere]">{items.map(receipt => {
        const { origin, result, details } = receipt;
        const address = origin.locator ? origin.uri.split('#')[0] + '#' + encodeURIComponent(origin.locator) : origin.uri;
        const editor = '#/deck/' + encodeURIComponent(details.deck_id) + '/slides?slide=';
        return <li className="space-y-1 py-2" key={receipt.request_id}>
          <div className="help">{copy[receipt.kind]}</div>
          <a className="font-semibold underline" href={details.open_url}>{receipt.deck_title}</a>
          <FamilyLinks className="help" lang={lang}>{copy.source + ' · ' + address}</FamilyLinks>
          <p className="help" title={result.revision}>{copy.revision + ' · ' + result.revision.slice(0, 12)}</p>
          {receipt.sections.length > 0 && <ul className="space-y-1">
            {receipt.sections.map((section, index) => <li key={index} className="space-y-1">
              <div className="flex flex-wrap gap-x-3">
                {section.slide_ids.map((slideId, part) => <a key={slideId} href={editor + encodeURIComponent(slideId)}
                  className="inline-flex min-h-11 items-center underline sm:min-h-7">
                  {section.heading || copy.slide}{section.slide_ids.length > 1 ? ' · ' + (part + 1) : ''}
                </a>)}
              </div>
              <Suspense fallback={null}>
                <ReceivedSectionReuse lang={lang} requestId={receipt.request_id} sourceDeckId={details.deck_id}
                  sectionIndex={index} />
              </Suspense>
            </li>)}
          </ul>}
        </li>;
      })}</ul>}
    </>}
    <div className="flex flex-wrap gap-2">
      {offset > 0 && <button className="btn btn-sm" type="button" disabled={receipts.loading}
        onClick={() => setPages(pages.slice(0, -1))}>{copy.previous}</button>}
      {receipts.data?.next_offset != null && !receipts.error &&
        <button className="btn btn-sm" type="button" disabled={receipts.loading}
          onClick={() => setPages([...pages, receipts.data.next_offset])}>{copy.next}</button>}
      <button className="btn btn-sm" type="button" disabled={receipts.loading} onClick={receipts.reload}>{copy.refresh}</button>
    </div>
  </div>;
}
