import React, { useState } from 'react';
import { ArrowDown, ArrowUp } from 'lucide-react';
import { go, useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';
import { Field } from '../../components/ui.jsx';
import CopySelectedSlides from './CopySelectedSlides.jsx';
import MoveSelection from './MoveSelection.jsx';
import ExportSelection from './ExportSelection.jsx';
import ArchiveTextButton from './ArchiveTextButton.jsx';
import FamilyOutbox from './FamilyOutbox.jsx';

const labels = {
  es: { select: 'Seleccionar diapositivas', all: 'Seleccionar todas', clear: 'Limpiar selección',
    moveUp: 'Subir', moveDown: 'Bajar', title: 'Título de la nueva versión',
    create: 'Crear versión con la selección', creating: 'Creando versión…',
    failed: 'No se ha podido crear la versión. Puedes volver a intentarlo.',
    approve: 'Aprobar selección', draft: 'Devolver selección a borrador' },
  en: { select: 'Select slides', all: 'Select all', clear: 'Clear selection',
    moveUp: 'Move up', moveDown: 'Move down', title: 'New version title',
    create: 'Create a version from selected slides', creating: 'Creating version…',
    failed: 'Could not create the version. You can try again.',
    approve: 'Approve selection', draft: 'Return selection to draft' },
};

export default function SlideSelection({ slides, onApproval }) {
  const { t, lang, refresh } = useApp();
  const { deckId, busy, run } = useDeck();
  const copy = labels[lang] || labels.es;
  const [picked, setPicked] = useState([]);
  const [title, setTitle] = useState('');
  const byId = new Map(slides.map(slide => [slide.id, slide]));
  const selected = picked.filter(id => byId.has(id));
  const others = slides.map(slide => slide.id).filter(id => !selected.includes(id));
  const pending = selected.filter(id => byId.get(id).status !== 'approved');
  const approved = selected.filter(id => byId.get(id).status === 'approved');
  const toggle = id => setPicked(current => current.includes(id)
    ? current.filter(value => value !== id)
    : [...current, id]);

  const move = (index, offset) => {
    const next = [...selected];
    [next[index], next[index + offset]] = [next[index + offset], next[index]];
    setPicked(next);
  };

  const create = async event => {
    event.preventDefault();
    const deck = await run(copy.creating, async () => {
      const response = await fetch(`/api/decks/${encodeURIComponent(deckId)}/duplicate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ slide_ids: selected, title: title.trim() || undefined }),
      });
      if (!response.ok) throw new Error(copy.failed);
      return response.json();
    });
    if (deck) {
      refresh();
      go(`deck/${deck.id}/slides`);
    }
  };

  return (
    <details className="panel">
      <summary className="cursor-pointer font-semibold">{copy.select} · {selected.length}/{slides.length}</summary>
      <form className="mt-3 space-y-3" onSubmit={create}>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={!!busy || !others.length}
                  onClick={() => setPicked([...selected, ...others])}>{copy.all}</button>
          <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={!!busy || !selected.length}
                  onClick={() => setPicked([])}>{copy.clear}</button>
          <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={!!busy || !pending.length}
                  onClick={() => onApproval(true, pending)}>{copy.approve}</button>
          <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={!!busy || !approved.length}
                  onClick={() => onApproval(false, approved)}>{copy.draft}</button>
        </div>
        <ol className="space-y-1">
          {[...selected, ...others].map((id, index) => {
            const slide = byId.get(id);
            const name = `${slide.position}. ${slide.title || t('untitled')}`;
            const checked = index < selected.length;
            return (
              <li key={id} className="flex min-w-0 items-center gap-2">
                <label className="flex min-h-11 min-w-0 flex-1 items-center gap-2 sm:min-h-8">
                  <input type="checkbox" checked={checked} disabled={!!busy} onChange={() => toggle(id)} />
                  <span className="[overflow-wrap:anywhere]">{name}</span>
                  <span className="chip">{t(`slide_status_${slide.status}`)}</span>
                </label>
                {checked && <>
                  <button type="button" className="btn btn-icon min-h-11 min-w-11 sm:min-h-0 sm:min-w-0"
                          disabled={!!busy || index === 0} onClick={() => move(index, -1)} aria-label={`${copy.moveUp} ${name}`}>
                    <ArrowUp size={16} aria-hidden="true" />
                  </button>
                  <button type="button" className="btn btn-icon min-h-11 min-w-11 sm:min-h-0 sm:min-w-0"
                          disabled={!!busy || index === selected.length - 1} onClick={() => move(index, 1)} aria-label={`${copy.moveDown} ${name}`}>
                    <ArrowDown size={16} aria-hidden="true" />
                  </button>
                </>}
              </li>
            );
          })}
        </ol>
        <Field label={copy.title}>
          <input className="field" maxLength={200} disabled={!!busy} value={title} onChange={event => setTitle(event.target.value)} />
        </Field>
        <button type="submit" className="btn btn-primary" disabled={!!busy || !selected.length}>{copy.create}</button>
      </form>
      {!!selected.length && <>
        <MoveSelection selected={selected} slides={slides} />
        <CopySelectedSlides selected={selected} lang={lang} />
        <ExportSelection key={selected.join(',')} slides={selected} />
        <ArchiveTextButton key={'archive-' + selected.join(',')} slides={selected} />
        <FamilyOutbox key={'family-' + selected.join(',')} deckId={deckId} lang={lang}
                      slides={selected.map(id => byId.get(id))} />
      </>}
    </details>
  );
}
