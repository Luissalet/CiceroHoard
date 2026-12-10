import React, { useState } from 'react';
import { useApp } from '../../App.jsx';
import { api } from '../../api.js';
import { Busy, Field, useAsync } from '../../components/ui.jsx';
import SlideFrame from '../../components/SlideFrame.jsx';

const labels = {
  es: { title: 'Crear variante desde un sistema de diseño', system: 'Sistema de diseño', mode: 'Modo',
    light: 'Claro', dark: 'Oscuro', loading: 'Leyendo el catálogo…', empty: 'El catálogo no tiene sistemas de diseño.',
    missing: 'No se ha podido leer el catálogo.', choose: 'Elige un sistema', creating: 'Creando variante…',
    preview: 'Ver vista previa', comparing: 'Preparando la vista previa…', previewError: 'No se ha podido cargar la vista previa.',
    previewEmpty: 'Añade una diapositiva para ver la comparación.', before: 'Estilo actual', after: 'Estilo elegido',
    create: 'Crear variante editable', open: 'Abrir variante', failed: 'No se ha podido crear la variante.',
    changed: 'La presentación ha cambiado. Vuelve a crear la variante con la revisión actual.' },
  en: { title: 'Create a variant from a design system', system: 'Design system', mode: 'Mode',
    light: 'Light', dark: 'Dark', loading: 'Loading the catalogue…', empty: 'The catalogue has no design systems.',
    missing: 'Could not load the catalogue.', choose: 'Choose a system', creating: 'Creating a variant…',
    preview: 'Preview style', comparing: 'Preparing preview…', previewError: 'Could not load the preview.',
    previewEmpty: 'Add a slide to see the comparison.', before: 'Current style', after: 'Selected style',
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
  const [previewOpen, setPreviewOpen] = useState(false);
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
    <div className="flex flex-wrap gap-2">
      <button className="btn min-h-11 sm:min-h-0" type="button" disabled={busy || !chosenMode}
        aria-expanded={previewOpen && !!chosenMode} onClick={() => setPreviewOpen(!previewOpen)}>{copy.preview}</button>
      <button className="btn btn-primary min-h-11 sm:min-h-0" type="submit" disabled={busy || !chosenMode}>
        {busy ? copy.creating : copy.create}
      </button>
    </div>
    {previewOpen && chosenMode && <Comparison key={JSON.stringify([tokensId, chosenMode])}
      deckId={deckId} tokensId={tokensId} mode={chosenMode} copy={copy} />}
    {error && <p className="help" role="alert">{error}</p>}
    {result && <p role="status"><a className="underline" href={result.details.open_url}>{copy.open}</a></p>}
  </form>;
}


function Comparison({ deckId, tokensId, mode, copy }) {
  const { t } = useApp();
  const preview = useAsync(async () => {
    const params = new URLSearchParams({ tokens_id: tokensId, mode });
    const response = await fetch('/api/decks/' + encodeURIComponent(deckId) + '/style-variant-preview?' + params);
    if (!response.ok) throw new Error();
    return response.json();
  }, [deckId, tokensId, mode]);
  if (preview.loading) return <Busy label={copy.comparing} />;
  if (preview.error) return <p className="help" role="alert">{copy.previewError}{' '}
    <button type="button" className="btn-link" onClick={preview.reload}>{t('retry')}</button>
  </p>;
  const { slide, original_url: originalUrl, html } = preview.data;
  if (!slide) return <p className="help">{copy.previewEmpty}</p>;
  return <div className="grid gap-3 lg:grid-cols-2" aria-label={copy.preview}>
    <div className="min-w-0">
      <p className="label">{copy.before}</p>
      <SlideFrame src={originalUrl} title={copy.before} />
    </div>
    <div className="min-w-0">
      <p className="label">{copy.after}</p>
      <SlideFrame srcDoc={html} title={copy.after} />
    </div>
  </div>;
}
