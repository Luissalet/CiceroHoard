import React, { useState } from 'react';
import { Field } from '../../components/ui.jsx';

const labels = {
  es: { title: 'Título del expediente', create: 'Crear expediente', preparing: 'Creando expediente…',
    done: 'Expediente creado y seleccionado para el envío.', error: 'No se ha podido crear el expediente.' },
  en: { title: 'Dossier title', create: 'Create dossier', preparing: 'Creating dossier…',
    done: 'Dossier created and selected for the delivery.', error: 'Could not create the dossier.' },
};

export default function ArchiveDossier({ deckUrl, lang, busy, onBusy, onCreated }) {
  const copy = labels[lang] || labels.es;
  const [title, setTitle] = useState('');
  const [status, setStatus] = useState('');

  async function create() {
    onBusy('preparingDossier');
    setStatus('');
    try {
      const response = await fetch(deckUrl + '/archive-dossier', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: title.trim() }),
      });
      if (!response.ok) throw new Error();
      const dossier = await response.json();
      onCreated(dossier.reference);
      setTitle('');
      setStatus('done');
    } catch {
      setStatus('error');
    } finally {
      onBusy('');
    }
  }

  return <div className="mt-2 space-y-2">
    <Field label={copy.title}>
      <input className="field" disabled={!!busy} value={title} onChange={event => setTitle(event.target.value)} />
    </Field>
    <button className="btn btn-sm min-h-11 sm:min-h-0" type="button" disabled={!!busy || !title.trim()} onClick={create}>
      {busy === 'preparingDossier' ? copy.preparing : copy.create}
    </button>
    {status && <p className="help" role={status === 'error' ? 'alert' : 'status'}>{copy[status]}</p>}
  </div>;
}
