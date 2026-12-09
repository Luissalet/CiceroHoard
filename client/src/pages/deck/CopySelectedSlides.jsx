import React, { useState } from 'react';
import { api } from '../../api.js';
import { go, useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';
import { Field, useAsync } from '../../components/ui.jsx';

const labels = {
  es: { title: 'Copiar a otra presentación', target: 'Presentación de destino', choose: 'Elige una presentación',
    submit: 'Copiar diapositivas', loading: 'Cargando presentaciones…', copy: 'Copiando diapositivas…',
    empty: 'Aún no hay otra presentación.', retry: 'Reintentar',
    listFailed: 'No se han podido cargar las presentaciones.', copyFailed: 'No se han podido copiar las diapositivas.' },
  en: { title: 'Copy to another presentation', target: 'Destination presentation', choose: 'Choose a presentation',
    submit: 'Copy slides', loading: 'Loading presentations…', copy: 'Copying slides…',
    empty: 'There is no other presentation yet.', retry: 'Retry',
    listFailed: 'Could not load presentations.', copyFailed: 'Could not copy the slides.' },
};

function Destination({ selected, copy }) {
  const { refresh } = useApp();
  const { deckId, busy, run } = useDeck();
  const list = useAsync(() => api.decks(), []);
  const [target, setTarget] = useState('');
  const choices = (list.data?.items || []).filter(deck => deck.id !== deckId);

  async function submit(event) {
    event.preventDefault();
    const result = await run(copy.copy, async () => {
      const response = await fetch('/api/decks/' + encodeURIComponent(deckId) + '/slides/copy', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target_id: target, slide_ids: selected }),
      });
      if (!response.ok) throw new Error(copy.copyFailed);
      return response.json();
    });
    if (result) {
      refresh();
      go('deck/' + result.deck_id + '/slides?slide=' + encodeURIComponent(result.slide_ids[0]));
    }
  }

  if (list.loading) return <p className="help mt-2" role="status">{copy.loading}</p>;
  if (list.error) return <div className="mt-2 space-y-2">
    <p className="help" role="alert">{copy.listFailed}</p>
    <button className="btn btn-sm" type="button" onClick={list.reload}>{copy.retry}</button>
  </div>;
  if (!choices.length) return <p className="help mt-2" role="status">{copy.empty}</p>;
  return <form className="mt-2 space-y-2" onSubmit={submit}>
    <Field label={copy.target}>
      <select className="field w-full min-w-0" value={target} disabled={!!busy} onChange={event => setTarget(event.target.value)}>
        <option value="">{copy.choose}</option>
        {choices.map(deck => <option key={deck.id} value={deck.id}>{deck.title}</option>)}
      </select>
    </Field>
    <button type="submit" className="btn btn-primary min-h-11 sm:min-h-0" disabled={!!busy || !target || !selected.length}>
      {copy.submit}
    </button>
  </form>;
}

export default function CopySelectedSlides({ selected, lang }) {
  const copy = labels[lang] || labels.es;
  const [open, setOpen] = useState(false);
  return <details className="mt-3" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    {open && <Destination selected={selected} copy={copy} />}
  </details>;
}
