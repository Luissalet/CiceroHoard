import React, { useState } from 'react';
import { useApp } from '../../App.jsx';
import { api } from '../../api.js';
import { Busy, Field, useAsync } from '../../components/ui.jsx';

const labels = {
  es: { title: 'Crear variante desde un sistema de diseño', system: 'Sistema de diseño', mode: 'Modo',
    light: 'Claro', dark: 'Oscuro', loading: 'Leyendo el catálogo…', empty: 'El catálogo no tiene sistemas de diseño.',
    missing: 'No se ha podido leer el catálogo.', choose: 'Elige un sistema', creating: 'Creando variante…',
    create: 'Crear variante editable', open: 'Abrir variante', failed: 'No se ha podido crear la variante.',
    changed: 'La presentación ha cambiado. Vuelve a crear la variante con la revisión actual.' },
  en: { title: 'Create a variant from a design system', system: 'Design system', mode: 'Mode',
    light: 'Light', dark: 'Dark', loading: 'Loading the catalogue…', empty: 'The catalogue has no design systems.',
    missing: 'Could not load the catalogue.', choose: 'Choose a system', creating: 'Creating a variant…',
    create: 'Create editable variant', open: 'Open variant', failed: 'Could not create the variant.',
    changed: 'The presentation changed. Create the variant again using the current revision.' },
};

export default function StyleVariant({ deckId }) {
  const { lang } = useApp();
  const copy = labels[lang] || labels.es;
  const [open, setOpen] = useState(false);
  return <details className="panel mt-2" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    {open && <VariantForm copy={copy} deckId={deckId} />}
  </details>;
}

function VariantForm({ copy, deckId }) {
  const { t, refresh } = useApp();
  const catalogue = useAsync(() => api.designSystems(), []);
  const [tokensId, setTokensId] = useState('');
  const [mode, setMode] = useState('light');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const systems = catalogue.data?.items || [];
  const selected = systems.find(item => item.id === tokensId);
  const modes = ['light', 'dark'].filter(value => selected?.roles?.[value]);
  const chosenMode = modes.includes(mode) ? mode : modes[0];

  async function create(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    setResult(null);
    try {
      const response = await fetch('/api/decks/' + encodeURIComponent(deckId) + '/style-variant', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tokens_id: tokensId, mode: chosenMode }),
      });
      const receipt = await response.json();
      if (!response.ok || receipt.status !== 'done') {
        setError(receipt.code === 'revision_unavailable' ? copy.changed : copy.failed);
        return;
      }
      setResult(receipt);
      refresh();
    } catch {
      setError(copy.failed);
    } finally {
      setBusy(false);
    }
  }

  if (catalogue.loading) return <Busy label={copy.loading} />;
  if (catalogue.error) return <p className="help mt-2" role="alert">{copy.missing}{' '}
    <button className="btn-link" type="button" onClick={catalogue.reload}>{t('retry')}</button>
  </p>;
  if (!systems.length) return <p className="help mt-2">{copy.empty}</p>;
  return <form className="mt-3 space-y-3" aria-label={copy.title} onSubmit={create}>
    <Field label={copy.system}>
      <select className="field" disabled={busy} value={tokensId}
        onChange={event => { setTokensId(event.target.value); setResult(null); setError(''); }}>
        <option value="">{copy.choose}</option>
        {systems.map(system => <option key={system.id} value={system.id}>{system.name}</option>)}
      </select>
    </Field>
    {modes.length > 0 && <Field label={copy.mode}>
      <select className="field" disabled={busy} value={chosenMode}
        onChange={event => { setMode(event.target.value); setResult(null); setError(''); }}>
        {modes.map(value => <option key={value} value={value}>{copy[value]}</option>)}
      </select>
    </Field>}
    <button className="btn btn-primary min-h-11 sm:min-h-0" type="submit" disabled={busy || !chosenMode}>
      {busy ? copy.creating : copy.create}
    </button>
    {error && <p className="help" role="alert">{error}</p>}
    {result && <p role="status"><a className="underline" href={result.details.open_url}>{copy.open}</a></p>}
  </form>;
}
