import React, { useState } from 'react';
import { useApp } from '../../App.jsx';
import { Field } from '../../components/ui.jsx';

export const sectionLabels = {
  es: { title: 'Recibir secciones de la familia', create: 'Crear presentación con las secciones' },
  en: { title: 'Receive family sections', create: 'Create a presentation from the sections' },
};

export const appendSectionLabels = {
  es: { title: 'Insertar secciones de la familia', create: 'Insertar después de esta diapositiva', open: 'Abrir primera sección' },
  en: { title: 'Insert family sections', create: 'Insert after this slide', open: 'Open the first section' },
};

export const styleLabels = {
  es: { title: 'Recibir revisión de estilo', create: 'Crear variante de estilo', reference: 'Referencia de esta presentación' },
  en: { title: 'Receive a style revision', create: 'Create a style variant', reference: 'Presentation reference' },
};

const labels = {
  es: { envelope: 'Entrega de la familia (JSON)', busy: 'Recibiendo…', completed: 'Entrega guardada.',
    open: 'Abrir presentación', badJson: 'Pega el contenido JSON de la entrega.', error: 'No se ha podido recibir la entrega.',
    revision_unavailable: 'La revisión indicada ya no está disponible.', request_mismatch: 'La clave pertenece a otra entrega.',
    chart_format: 'El JSON de la figura debe contener un gráfico con sus categorías y series.',
    atlas_unavailable: 'Atlas no ha podido entregar el archivo solicitado.' },
  en: { envelope: 'Family delivery (JSON)', busy: 'Receiving…', completed: 'Delivery saved.',
    open: 'Open presentation', badJson: 'Paste the delivery JSON.', error: 'Could not receive the delivery.',
    revision_unavailable: 'The requested revision is no longer available.', request_mismatch: 'The key belongs to a different delivery.',
    chart_format: 'The figure JSON must contain a chart with its categories and series.',
    atlas_unavailable: 'Atlas could not deliver the requested file.' },
};

export default function FamilyReceiptForm({ action, url, referenceUrl, prepare, onReceived, onOpen }) {
  const { lang, refresh } = useApp();
  const copy = labels[lang] || labels.es;
  const item = action[lang] || action.es;
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [receipt, setReceipt] = useState(null);
  const [reference, setReference] = useState('');
  const [referenceFailed, setReferenceFailed] = useState(false);

  async function loadReference(event) {
    if (!referenceUrl || !event.currentTarget.open) return;
    setReferenceFailed(false);
    try {
      const response = await fetch(referenceUrl);
      if (!response.ok) throw new Error();
      const result = await response.json();
      setReference(JSON.stringify(result));
    } catch {
      setReference('');
      setReferenceFailed(true);
    }
  }

  async function send(event) {
    event.preventDefault();
    let body;
    try {
      body = JSON.parse(text);
      if (prepare) body = prepare(body);
    } catch {
      setError(copy.badJson);
      return;
    }
    setBusy(true);
    setError('');
    setReceipt(null);
    try {
      const response = await fetch(url, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      const result = await response.json();
      if (!response.ok || result.status !== 'done') {
        setError(copy[result.code] || copy.error);
        return;
      }
      await onReceived?.();
      setReceipt(result);
      refresh();
    } catch {
      setError(copy.error);
    } finally {
      setBusy(false);
    }
  }

  return <details className="panel mt-2" onToggle={loadReference}>
    <summary className="cursor-pointer font-semibold">{item.title}</summary>
    <form className="mt-3 space-y-3" aria-label={item.title} onSubmit={send}>
      {reference && <Field label={item.reference}>
        <input className="field font-mono" readOnly value={reference} onFocus={event => event.currentTarget.select()} />
      </Field>}
      {referenceFailed && <p className="help" role="alert">{copy.error}</p>}
      <Field label={copy.envelope}>
        <textarea className="field font-mono" rows={6} value={text} disabled={busy}
                  onChange={event => setText(event.target.value)} />
      </Field>
      <button type="submit" className="btn btn-primary min-h-11 sm:min-h-0" disabled={busy || !text.trim()}>
        {busy ? copy.busy : item.create}
      </button>
      {error && <p className="help" role="alert">{error}</p>}
      {receipt && <p className="help" role="status">{copy.completed}{' '}
        <a className="underline" href={receipt.details.open_url} onClick={onOpen}>{item.open || copy.open}</a>
      </p>}
    </form>
  </details>;
}
