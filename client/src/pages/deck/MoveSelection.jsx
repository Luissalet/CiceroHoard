import React, { useState } from 'react';
import { useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';
import { Field } from '../../components/ui.jsx';

const labels = {
  es: { title: 'Mover diapositivas seleccionadas', destination: 'Destino del grupo', first: 'Al principio', last: 'Al final',
    before: 'Antes de', action: 'Mover selección', busy: 'Moviendo diapositivas…',
    done: 'Selección movida.', failed: 'No se ha podido mover la selección.' },
  en: { title: 'Move selected slides', destination: 'Group destination', first: 'To the start', last: 'To the end',
    before: 'Before', action: 'Move selection', busy: 'Moving slides…',
    done: 'Selection moved.', failed: 'Could not move the selection.' },
};

export default function MoveSelection({ selected, slides }) {
  const { lang, t } = useApp();
  const { deckId, busy, run, setDeck } = useDeck();
  const copy = labels[lang] || labels.es;
  const [target, setTarget] = useState('end');
  const [moved, setMoved] = useState(false);
  const remaining = slides.filter(slide => !selected.includes(slide.id));
  const destination = remaining.some(slide => target === slide.id) || target === 'start' ? target : 'end';

  async function move(event) {
    event.preventDefault();
    setMoved(false);
    const before = destination === 'start' ? remaining[0]?.id : destination === 'end' ? undefined : destination;
    const updated = await run(copy.busy, async () => {
      const response = await fetch('/api/decks/' + encodeURIComponent(deckId) + '/slides/move', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ slide_ids: selected, before_id: before }),
      });
      if (!response.ok) throw new Error(copy.failed);
      return response.json();
    });
    if (updated) {
      setDeck(updated);
      setMoved(true);
    }
  }

  return <details className="mt-3">
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    <form className="mt-2 space-y-2" onSubmit={move}>
      <Field label={copy.destination}>
        <select className="field w-full min-w-0" value={destination} disabled={!!busy} onChange={event => {
          setTarget(event.target.value);
          setMoved(false);
        }}>
          <option value="start">{copy.first}</option>
          <option value="end">{copy.last}</option>
          {remaining.map(slide => (
            <option value={slide.id} key={slide.id}>{copy.before} {slide.position}. {slide.title || t('untitled')}</option>
          ))}
        </select>
      </Field>
      <button type="submit" className="btn btn-primary min-h-11 sm:min-h-0" disabled={!!busy}>
        {busy === copy.busy ? copy.busy : copy.action}
      </button>
      {moved && <p className="help" role="status">{copy.done}</p>}
    </form>
  </details>;
}
