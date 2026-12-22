import React, { useEffect, useState } from 'react';
import { api } from '../../api.js';
import { useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';
import { Section } from '../../components/ui.jsx';
import { formatBytes } from '../../format.js';

// Before leaving: the talk in one file, and a check that plays all of it with the network off.
const ES = {
  title: 'Para llevar', check: 'Comprobar antes de salir', checking: 'Pasando todas las diapositivas sin red…', make: 'Crear paquete', making: 'Creando el paquete…', present: 'Presentar',
  carries: 'El paquete se abre en cualquier navegador y lleva tus notas.', spare: 'Con copia en', ready: 'Todo se ve sin red. Se abre en {s} s.', unplayed: 'No hay navegador para pasar las diapositivas: solo se ha revisado el contenido.',
  old: 'La presentación ha cambiado desde la última comprobación.', stops: 'Se notaría en la sala', looks: 'Míralo tú', slide: 'Diapositiva {n}',
  image_missing: 'Falta una imagen o un vídeo', picture: 'Una imagen no se ve', media: 'No se reproduce «{name}»', media_picture: 'Se oye pero no se ve «{name}»', media_range: 'El corte de «{name}» se sale de su duración', scene: 'La figura 3D no se abre',
  link_missing: 'Un enlace va a una diapositiva que ya no existe', overflow: 'El texto no cabe', empty_slide: 'Está vacía', chart_empty: 'El gráfico no tiene datos', network: 'Pide algo a internet: {name}', link: 'El enlace no contesta: {name}',
  unsourced_numbers: 'Hay cifras sin fuente', unsourced_chart: 'El gráfico tiene cifras sin fuente', missing_notes: 'Sin notas', rehearsal_objection: 'Queda una objeción sin responder', font_here: 'La letra {name} no está en este ordenador: se verá otra', small_text: 'Letra de {size} px: no se lee desde el fondo',
  links_need_network: 'Los enlaces de las diapositivas necesitan internet ({count})', poll: 'La encuesta solo funciona con Cicero abierto', live_data: 'Los datos se actualizan solos: en el paquete van los de ahora', long: 'Dura {time} más del tiempo que tienes', not_rehearsed: 'No hay ningún ensayo guardado', no_browser: 'Sin navegador para comprobarlo',
};
const EN = {
  title: 'To take with you', check: 'Check before leaving', checking: 'Playing every slide offline…', make: 'Make the package', making: 'Making the package…', present: 'Present',
  carries: 'The package opens in any browser and carries your notes.', spare: 'With a copy in', ready: 'Everything shows offline. It opens in {s} s.', unplayed: 'There is no browser to play the slides: only the content was checked.',
  old: 'The presentation has changed since the last check.', stops: 'The audience would notice', looks: 'For you to judge', slide: 'Slide {n}',
  image_missing: 'A picture or video is missing', picture: 'A picture does not show', media: '“{name}” does not play', media_picture: '“{name}” is heard but not seen', media_range: 'The cut of “{name}” goes past its length', scene: 'The 3D figure does not open',
  link_missing: 'A link goes to a slide that no longer exists', overflow: 'The text does not fit', empty_slide: 'It is empty', chart_empty: 'The chart has no data', network: 'It asks the internet for {name}', link: 'The link does not answer: {name}',
  unsourced_numbers: 'Some figures have no source', unsourced_chart: 'The chart has figures without a source', missing_notes: 'No notes', rehearsal_objection: 'An objection is still open', font_here: 'The font {name} is not on this computer: another one will show', small_text: '{size} px text: the back rows cannot read it',
  links_need_network: 'The links on the slides need the internet ({count})', poll: 'The poll only works with Cicero open', live_data: 'The data updates itself: the package carries today’s', long: 'It runs {time} over your time', not_rehearsed: 'No rehearsal has been saved', no_browser: 'No browser to check it with',
};
const minutes = s => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}`;

export default function TakeAway({ onExported }) {
  const { lang, notify } = useApp();
  const { deckId, deck, run, busy } = useDeck();
  const words = lang === 'en' ? EN : ES, say = (key, vars = {}) => (words[key] || key).replace(/\{(\w+)\}/g, (_, name) => vars[name] ?? '');
  const [result, setResult] = useState(null), [spare, setSpare] = useState([]), [made, setMade] = useState(null);
  const empty = !(deck.slides || []).length;
  useEffect(() => { api.preflight(deckId, false).then(r => { if (r.checked) setResult(r); }).catch(() => {}); }, [deckId, deck.content_version]);
  const check = async () => { const answer = await run(words.checking, () => api.preflight(deckId, true)); if (answer) setResult(answer); };
  const make = async () => { const answer = await run(words.making, () => api.packageMake(deckId, spare)); if (answer) { setMade(answer); notify(answer.filename); onExported?.(); } };
  const rows = level => (result?.findings || []).filter(f => f.level === level);
  const list = level => rows(level).length > 0 && <div className="mt-3"><h3 className="font-semibold">{words[level === 'stop' ? 'stops' : 'looks']}</h3>
    <ul className="mt-1">{rows(level).map((f, i) => <li key={i} className="flex flex-wrap items-baseline gap-x-3 py-1" title={f.detail || undefined}>
      <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">{say(f.code, { ...f, time: f.seconds ? minutes(f.seconds) : '' })}</span>
      {f.slide_id && f.position && <a href={`#/deck/${deckId}/slides?slide=${encodeURIComponent(f.slide_id)}`}>{say('slide', { n: f.position })}</a>}</li>)}</ul></div>;
  return <Section title={words.title}>
    <div className="flex flex-wrap items-center gap-2">
      <a className="btn btn-primary" aria-disabled={empty} href={empty ? undefined : `#/presenter/${deckId}`}>{words.present}</a>
      <button type="button" className="btn" disabled={!!busy || empty} onClick={check}>{words.check}</button>
      <button type="button" className="btn" disabled={!!busy || empty} onClick={make}>{words.make}</button>
      <span className="help">{words.spare}</span>
      {['pdf', 'pptx'].map(f => <label key={f} className="inline-flex items-center gap-1.5"><input type="checkbox" disabled={!!busy} checked={spare.includes(f)} onChange={e => setSpare(e.target.checked ? [...spare, f] : spare.filter(x => x !== f))} />{f.toUpperCase()}</label>)}
    </div>
    <p className="help mt-2">{words.carries}</p>
    {made && <p className="mt-2"><a href={made.url} download={made.filename}>{made.filename}</a> <span className="num help">{formatBytes(made.bytes, lang)}</span>{(made.warnings || []).map(w => <span key={w} className="help block">{w}</span>)}</p>}
    {result?.checked && <div className="mt-3" role="status">
      {!result.current && <p className="help">{words.old}</p>}
      {result.checked.played === false ? <p>{words.unplayed}</p> : result.ready && <p>{say('ready', { s: String(result.checked.open_seconds).replace('.', lang === 'en' ? '.' : ',') })}</p>}
      {list('stop')}{list('look')}
    </div>}
  </Section>;
}
