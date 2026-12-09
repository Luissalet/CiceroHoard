import React, { useState } from 'react';
import { useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';
import FamilyLinks from '../../components/FamilyLinks.jsx';

const labels = {
  es: { whole: 'Archivar texto de las diapositivas', selection: 'Enviar selección al archivo documental',
    busy: 'Archivando…', error: 'No se ha podido archivar el texto.',
    done: 'Guardado en el archivo de documentos de la familia.' },
  en: { whole: 'Archive slide text', selection: 'Send selected slides to the archive',
    busy: 'Archiving…', error: 'Could not archive the slide text.',
    done: 'Archived in the family document collection.' },
};

export default function ArchiveTextButton({ slides, disabled = false }) {
  const { lang } = useApp();
  const { deckId, busy, run } = useDeck();
  const copy = labels[lang] || labels.es;
  const [archived, setArchived] = useState(null);

  async function archive() {
    setArchived(null);
    const result = await run(copy.busy, async () => {
      const response = await fetch('/api/decks/' + encodeURIComponent(deckId) + '/archive-text', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ slide_ids: slides }),
      });
      if (!response.ok) throw new Error(copy.error);
      return response.json();
    });
    if (result) setArchived(result);
  }

  return <div className="mt-3">
    <button className="btn min-h-11 sm:min-h-0" type="button" disabled={!!busy || disabled} onClick={archive}>
      {busy === copy.busy ? copy.busy : (slides ? copy.selection : copy.whole)}
    </button>
    {archived && <p className="help mt-2 [overflow-wrap:anywhere]" role="status">
      {copy.done}{' '}<FamilyLinks as="span" lang={lang}>{archived.uri}</FamilyLinks>
    </p>}
  </div>;
}
