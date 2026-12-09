import React, { useState } from 'react';
import { go, useApp } from '../../App.jsx';
import { Field } from '../../components/ui.jsx';

const labels = {
  es: { label: 'Dirección del elemento', action: 'Crear desde una dirección', busy: 'Leyendo el elemento…',
    source_address: 'Escribe una dirección de un elemento de la familia.',
    source_empty: 'El elemento no tiene texto que se pueda incorporar.', not_found: 'No se ha encontrado el elemento.',
    memory_unavailable: 'La memoria central no ha podido contestar.',
    source_unavailable: 'El archivo no ha podido leer el documento.', generic: 'No se ha podido crear la presentación.' },
  en: { label: 'Item address', action: 'Create from family address', busy: 'Reading the item…',
    source_address: 'Enter the address of a family item.',
    source_empty: 'The item has no readable text.', not_found: 'The item could not be found.',
    memory_unavailable: 'Central memory did not respond.',
    source_unavailable: 'The archive could not read the document.', generic: 'Could not create the presentation.' },
};

export default function FamilyAddressForm() {
  const { lang, refresh } = useApp();
  const copy = labels[lang] || labels.es;
  const [uri, setUri] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function create(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const response = await fetch('/api/decks/family-address', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ uri: uri.trim(), language: lang }),
      });
      const result = await response.json();
      if (!response.ok) {
        setError(copy[result.code] || copy.generic);
        return;
      }
      refresh();
      go('source/' + encodeURIComponent(result.source.id));
    } catch {
      setError(copy.generic);
    } finally {
      setBusy(false);
    }
  }

  return <form className="mt-4 border-t border-[var(--line)] pt-3" aria-label={copy.action} onSubmit={create}>
    <div className="flex flex-wrap items-end gap-2">
      <div className="min-w-0 flex-1 basis-52">
        <Field label={copy.label}>
          <input className="field min-h-11 sm:min-h-0" placeholder="hoard://…" value={uri} disabled={busy}
                 onChange={event => setUri(event.target.value)} />
        </Field>
      </div>
      <button className="btn min-h-11 sm:min-h-0" type="submit" disabled={!uri.trim() || busy}>
        {busy ? copy.busy : copy.action}
      </button>
    </div>
    {busy && <p className="sr-only" role="status">{copy.busy}</p>}
    {error && <p className="help mt-2" role="alert">{error}</p>}
  </form>;
}
