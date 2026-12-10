import React, { useState } from 'react';
import { Busy, Field, useAsync } from '../../components/ui.jsx';

const labels = {
  es: { title: 'Reutilizar sección recibida', destination: 'Presentación de destino', loading: 'Buscando presentaciones…',
    empty: 'Aún no hay otra presentación disponible.', error: 'No se ha podido añadir la sección.',
    add: 'Añadir sección', adding: 'Añadiendo sección…', open: 'Abrir sección añadida',
    retry: 'Volver a consultar', atlasError: 'Atlas no ha podido entregar una de las figuras de la sección.' },
  en: { title: 'Reuse received section', destination: 'Destination presentation', loading: 'Finding presentations…',
    empty: 'There is no other presentation available yet.', error: 'Could not add the section.',
    add: 'Add section', adding: 'Adding section…', open: 'Open added section',
    retry: 'Check again', atlasError: 'Atlas could not deliver one of the figures in this section.' },
};

export default function ReceivedSectionReuse({ lang, requestId, sourceDeckId, sectionIndex }) {
  const copy = labels[lang] || labels.es;
  const [open, setOpen] = useState(false);
  return <details onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer text-sm">{copy.title}</summary>
    {open && <SectionDestination copy={copy} requestId={requestId} sourceDeckId={sourceDeckId} sectionIndex={sectionIndex} />}
  </details>;
}

function SectionDestination({ copy, requestId, sourceDeckId, sectionIndex }) {
  const [selection, setSelection] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [openUrl, setOpenUrl] = useState('');
  const decks = useAsync(async () => {
    const response = await fetch('/api/decks');
    if (!response.ok) throw new Error();
    return response.json();
  }, []);
  const candidates = decks.data?.items.filter(item => item.id !== sourceDeckId) || [];
  const destination = candidates.some(item => item.id === selection) ? selection : candidates[0]?.id;

  async function add(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const response = await fetch('/api/family/deliveries/' + encodeURIComponent(requestId) + '/reuse-section', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ deck_id: destination, section_index: sectionIndex }),
      });
      const receipt = await response.json();
      if (!response.ok || receipt.status !== 'done') {
        setError(['atlas_unavailable', 'revision_unavailable'].includes(receipt.code) ? copy.atlasError : copy.error);
        return;
      }
      setOpenUrl(receipt.details.open_url);
    } catch {
      setError(copy.error);
    } finally {
      setBusy(false);
    }
  }

  if (decks.loading) return <Busy label={copy.loading} />;
  if (decks.error) return <p className="help" role="alert">{copy.error}{' '}
    <button className="btn-link" type="button" onClick={decks.reload}>{copy.retry}</button>
  </p>;
  if (!destination) return <p className="help" role="status">{copy.empty}</p>;
  return <form className="mt-2 space-y-2" aria-label={copy.title} onSubmit={add}>
    <Field label={copy.destination}>
      <select className="field" disabled={busy} value={destination} onChange={event => {
        setSelection(event.target.value);
        setError('');
        setOpenUrl('');
      }}>
        {candidates.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}
      </select>
    </Field>
    <div className="flex flex-wrap gap-2">
      <button className="btn btn-sm min-h-11 sm:min-h-0" type="submit" disabled={busy}>{busy ? copy.adding : copy.add}</button>
      {openUrl && <a className="btn btn-sm min-h-11 sm:min-h-0" href={openUrl}>{copy.open}</a>}
    </div>
    {error && <p className="help" role="alert">{error}</p>}
  </form>;
}
