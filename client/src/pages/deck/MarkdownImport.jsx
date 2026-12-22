import React, { useState } from 'react';
import { go, useApp } from '../../App.jsx';
import { Field } from '../../components/ui.jsx';

export const markdownLabels = {
  es: { title: 'Crear desde Markdown', name: 'Título de la presentación (opcional)', source: 'Texto Markdown',
    help: 'Empieza cada diapositiva con # y su título. Usa ## para el subtítulo, guiones para las listas y <!-- Notas: … --> para las notas.',
    create: 'Crear diapositivas', busy: 'Creando diapositivas…', empty: 'Pega el contenido de alguna diapositiva.',
    error: 'No se ha podido crear la presentación desde ese texto.',
    left: (limit, names) => `Una presentación admite ${limit} diapositivas. Se han quedado fuera: ${names.slice(0, 3).join(', ')}${names.length > 3 ? ` y ${names.length - 3} secciones más` : ''}.` },
  en: { title: 'Create from Markdown', name: 'Presentation title (optional)', source: 'Markdown text',
    help: 'Start each slide with # and its title. Use ## for a subtitle, hyphens for lists and <!-- Notes: … --> for notes.',
    create: 'Create slides', busy: 'Creating slides…', empty: 'Paste the content of at least one slide.',
    error: 'Could not create a presentation from that text.',
    left: (limit, names) => `A presentation holds ${limit} slides. Left out: ${names.slice(0, 3).join(', ')}${names.length > 3 ? ` and ${names.length - 3} more sections` : ''}.` },
};

export default function MarkdownImport({ onClose }) {
  const { lang, t, refresh, notify } = useApp();
  const copy = markdownLabels[lang] || markdownLabels.es;
  const [title, setTitle] = useState('');
  const [markdown, setMarkdown] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function create(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const response = await fetch('/api/decks/markdown', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title, markdown, language: lang }),
      });
      const result = await response.json();
      if (!response.ok) {
        setError(result.code === 'markdown_empty' ? copy.empty : copy.error);
        return;
      }
      refresh();
      if (result.left_out) notify(copy.left(result.limit, result.left_out));
      go('deck/' + result.deck_id + '/slides?slide=' + encodeURIComponent(result.slide_ids[0]));
    } catch {
      setError(copy.error);
    } finally {
      setBusy(false);
    }
  }

  return <form className="panel space-y-3" aria-label={copy.title} onSubmit={create}>
    <Field label={copy.name}>
      <input className="field" value={title} disabled={busy} onChange={event => setTitle(event.target.value)} />
    </Field>
    <Field label={copy.source} help={copy.help}>
      <textarea className="field w-full" rows={8} value={markdown} disabled={busy} onChange={event => setMarkdown(event.target.value)} />
    </Field>
    {error && <p className="help" role="alert">{error}</p>}
    <div className="flex flex-wrap gap-2">
      <button type="submit" className="btn btn-primary" disabled={busy || !markdown.trim()}>{busy ? copy.busy : copy.create}</button>
      <button type="button" className="btn" disabled={busy} onClick={onClose}>{t('cancel')}</button>
    </div>
  </form>;
}
