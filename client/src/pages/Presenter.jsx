import React, { useEffect, useRef, useState } from 'react';
import { api } from '../api.js';
import { go, useApp } from '../App.jsx';
import { mountConsole } from '../../show/console.js';
import { httpServer } from '../../show/http.js';
import { createState, fromServer } from '../../show/state.js';
import { readSlides } from '../../show/slideview.js';
import '../../show/show.css';

// The presenter's page is the same module that travels inside a package (client/show); here it has a server behind it.
export default function Presenter({ deckId, query }) {
  const { t, lang } = useApp();
  const root = useRef(null);
  const [error, setError] = useState('');
  const [round, setRound] = useState(0);
  useEffect(() => {
    let show = null, alive = true;
    (async () => {
      try {
        let room = await api.liveStart(deckId, {});
        try { await api.liveState(deckId, room.session_id); } catch (e) { if (e.status !== 409) throw e; room = await api.liveStart(deckId, { restart: true, keep: true }); }
        const [talk, html] = await Promise.all([api.talk(deckId), fetch(`/api/decks/${encodeURIComponent(deckId)}/live/${room.session_id}/slides.html`).then(r => r.text())]);
        if (!alive || !root.current) return;
        const source = readSlides(html), state = fromServer(room, performance.now() / 1000, createState({ slides: room.slides }));
        show = mountConsole(root.current, {
          lang, title: talk.title, talk, source, state, server: httpServer(deckId, room), open: query?.get('panel') || null,
          leave: () => go(`deck/${deckId}/slides`), reload: () => setRound(n => n + 1), replaced: () => setRound(n => n + 1),
          stage: {
            monitor: () => { const frame = document.createElement('iframe'); frame.allow = 'fullscreen; autoplay'; frame.src = `${room.audience_path}?monitor=true`; frame.style.setProperty('--ratio', `${source.width}/${source.height}`); return frame; },
            open: features => window.open(room.audience_path, 'cicero-audience', features),
          },
        });
        setError('');
      } catch (e) { if (alive) setError(e.message); }
    })();
    return () => { alive = false; show?.dispose(); };
  }, [deckId, round, lang]);
  return <>
    <div ref={root} />
    {error && <div className="show h" style={{ display: 'block' }}><div className="h-vacio" role="alert"><b>{error}</b><p><a className="h-btn" href={`#/deck/${deckId}/slides`}>{t('back')}</a></p></div></div>}
  </>;
}
