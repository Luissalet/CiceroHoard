import React, { useState } from 'react';
import { useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';

const labels = {
  es: { title: 'Editar guion del orador', save: 'Guardar guion', saving: 'Guardando…',
    saved: 'Guion guardado', failed: 'No se ha podido guardar el guion.',
    conflict: 'Ha cambiado una diapositiva. El borrador sigue aquí para que puedas recuperar el texto.',
    open: 'Abrir diapositiva', seconds: 's de lectura' },
  en: { title: 'Edit speaker script', save: 'Save script', saving: 'Saving…',
    saved: 'Script saved', failed: 'Could not save the script.',
    conflict: 'A slide has changed. Your draft is still here so you can recover the text.',
    open: 'Open slide', seconds: 's to read' },
};

export default function SpeakerScript({ pace, onOpenSlide }) {
  const { t, lang, notify } = useApp();
  const { deckId, deck, setDeck, busy } = useDeck();
  const copy = labels[lang] || labels.es;
  const [drafts, setDrafts] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const changes = drafts?.filter(({ notes, original }) => notes !== original) || [];

  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const response = await fetch(`/api/decks/${encodeURIComponent(deckId)}/rehearsal/notes`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ changes: changes.map(({ slide_id, notes, expected_revision }) =>
          ({ slide_id, notes, expected_revision })) }),
      });
      if (!response.ok) {
        setError(response.status === 409 ? copy.conflict : copy.failed);
        return;
      }
      setDeck(await response.json());
      setDrafts(null);
      notify(copy.saved);
    } catch {
      setError(copy.failed);
    } finally {
      setSaving(false);
    }
  };

  if (!drafts) return <button type="button" className="btn mb-4" onClick={() => setDrafts(deck.slides.map(slide => ({
    slide_id: slide.id, title: slide.title, position: slide.position, expected_revision: slide.revision,
    notes: slide.notes, original: slide.notes,
  })))}>{copy.title}</button>;

  return (
    <form className="panel mb-4 space-y-3" aria-label={copy.title} onSubmit={save}>
      {drafts.map((draft, index) => {
        const words = draft.notes.trim().split(/\s+/).filter(Boolean).length;
        return (
          <div className="space-y-1" key={draft.slide_id}>
            <label className="block">
              <span className="label [overflow-wrap:anywhere]">{draft.position}. {draft.title || t('untitled')}</span>
              <textarea className="field" rows={3} value={draft.notes} disabled={saving} maxLength={6000}
                        onChange={event => {
                          const notes = event.target.value;
                          setDrafts(items => items.map((item, offset) => offset === index ? { ...item, notes } : item));
                        }} />
            </label>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="help">{Math.ceil(words * 60 / pace)} {copy.seconds}</span>
              <button type="button" className="btn btn-sm" disabled={saving || changes.length > 0}
                      onClick={() => onOpenSlide(draft.slide_id)}>{copy.open}</button>
            </div>
          </div>
        );
      })}
      {error && <p role="alert" className="help">{error}</p>}
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn btn-primary" disabled={saving || Boolean(busy) || !changes.length}>
          {saving ? copy.saving : copy.save}
        </button>
        <button type="button" className="btn" disabled={saving} onClick={() => { setError(""); setDrafts(null); }}>
          {t('cancel')}
        </button>
      </div>
    </form>
  );
}
