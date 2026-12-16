import React, { useEffect, useRef, useState } from 'react';
import { CopyPlus, Pause, Play } from 'lucide-react';
import { api } from '../../api.js';
import { useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';
import { Busy, useAsync } from '../../components/ui.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';
import { savedRows } from './SlideEvidence.jsx';

const labels = {
  es: {
    title: 'Datos y versiones', loading: 'Leyendo las tablas…', error: 'No se ha podido cargar el estado de los datos.',
    renew: 'Nueva versión con los datos de hoy', renewing: 'Preparando la nueva versión…', current: 'Las tablas no han cambiado desde la última actualización.',
    renewHelp: 'Crea una copia con las cifras actuales. Esta presentación se queda con las que enseña ahora.',
    freeze: 'Congelar estas cifras', follow: 'Volver a seguir las tablas', following: 'Sigue la tabla', frozen: 'Congelada',
    version: 'versión', saved: 'Ver las filas usadas', rows: 'Tabla en su aplicación', previous: 'Viene de', next: 'Versión siguiente', changed: 'Cifras que han cambiado',
    more: 'y {n} más', added: 'Filas o columnas nuevas', removed: 'Filas o columnas que ya no están', kept: 'Cambios hechos a mano que se conservan',
    table: 'la tabla dice', hidden: 'fila oculta', use: 'Usar las cifras de la tabla', open: 'Abrir la diapositiva',
    stale: 'Textos con una cifra anterior', change: 'Cambiar a {n}', all: 'Cambiar todas', saving: 'Guardando…', place: {
      title: 'Título', subtitle: 'Subtítulo', notes: 'Notas', text: 'Texto', quote: 'Cita', bullet: 'Viñeta' },
    noChange: 'Sin cambios desde que se vinculó.', done: 'Nueva versión creada.',
  },
  en: {
    title: 'Data and versions', loading: 'Reading the tables…', error: 'Could not load the data status.',
    renew: "New version with today's data", renewing: 'Preparing the new version…', current: 'The tables have not changed since the last refresh.',
    renewHelp: 'Creates a copy with the current figures. This presentation keeps the ones it shows now.',
    freeze: 'Freeze these figures', follow: 'Follow the tables again', following: 'Follows the table', frozen: 'Frozen',
    version: 'version', saved: 'See the rows used', rows: 'Table in its app', previous: 'Comes from', next: 'Next version', changed: 'Figures that changed',
    more: 'and {n} more', added: 'New rows or columns', removed: 'Rows or columns no longer there', kept: 'Hand-made changes that stay',
    table: 'the table says', hidden: 'hidden row', use: 'Use the figures from the table', open: 'Open the slide',
    stale: 'Texts that quote an earlier figure', change: 'Change to {n}', all: 'Change all', saving: 'Saving…', place: {
      title: 'Title', subtitle: 'Subtitle', notes: 'Notes', text: 'Text', quote: 'Quote', bullet: 'Bullet' },
    noChange: 'No changes since it was linked.', done: 'New version created.',
  },
};

const show = value => value === null || value === undefined || value === '' ? '—' : String(value);
const deckHref = id => '#/deck/' + encodeURIComponent(id) + '/review?data=1';
const FIELDS = ['slide_id', 'field', 'block_index', 'item_index', 'printed'];

function Visual({ visual, copy, deckId, disabled, onUseTable }) {
  const change = visual.change;
  const cells = change?.cells || [];
  return <li className="space-y-1 rounded border border-[var(--line)] p-2 [overflow-wrap:anywhere]">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <strong className="min-w-0">{visual.position}. {visual.slide_title}</strong>
      <a className="btn btn-sm min-h-11 sm:min-h-0" href={'#/deck/' + encodeURIComponent(deckId) + '/slides?slide=' + encodeURIComponent(visual.slide_id) + '&evidence=1'}>{copy.open}</a>
    </div>
    {visual.error && <p className="help" role="alert">{visual.error}</p>}
    {cells.length > 0 && <>
      <p className="help">{copy.changed}</p>
      <ul>{cells.slice(0, 8).map((cell, index) => <li key={index} className="num text-sm">
        {cell.row}{cell.column && ` · ${cell.column}`} · <s>{show(cell.before)}</s> → <strong>{show(cell.after)}</strong></li>)}</ul>
      {change.cell_count > 8 && <p className="help">{copy.more.replace('{n}', change.cell_count - 8)}</p>}
    </>}
    {change?.added?.length > 0 && <p className="help">{copy.added} · {change.added.join(', ')}</p>}
    {change?.removed?.length > 0 && <p className="help">{copy.removed} · {change.removed.join(', ')}</p>}
    {!change && <p className="help">{copy.noChange}</p>}
    {visual.kept.length > 0 && <div className="space-y-1">
      <p className="help">{copy.kept}</p>
      <ul>{visual.kept.map((edit, index) => <li key={index} className="num text-sm">
        {edit.field === 'row' ? `${edit.row} · ${copy.hidden}` : `${edit.row}${edit.column && ` · ${edit.column}`} · ${show(edit.value)} (${copy.table} ${show(edit.table)})`}</li>)}</ul>
      <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={disabled} onClick={() => onUseTable(visual.binding_id)}>{copy.use}</button>
    </div>}
  </li>;
}

export default function DataStatus({ deckId, version, focus }) {
  const { lang, t, notify } = useApp();
  const { run, busy, reload } = useDeck();
  const copy = labels[lang] || labels.es;
  const panel = useRef(null);
  const [open, setOpen] = useState(!!focus);
  const state = useAsync(() => api.dataStatus(deckId), [deckId, version]);
  useEffect(() => {
    if (!focus || !state.data) return;
    setOpen(true);
    panel.current?.querySelector('summary')?.focus({ preventScroll: true });
    panel.current?.scrollIntoView({ block: 'start' });
  }, [focus, !!state.data]);

  if (state.loading && !state.data) return <Busy label={copy.loading} />;
  if (state.error) return <div className="panel space-y-2">
    <p className="help" role="alert">{copy.error}</p>
    <button type="button" className="btn btn-sm" onClick={state.reload}>{t('retry')}</button>
  </div>;
  const { tables, stale_texts: stale, versions, frozen } = state.data;
  if (!tables.length && !versions.previous && !versions.next.length) return null;

  const act = (label, work) => run(label, async () => { await work(); state.reload(); await reload(); return true; });
  const renew = () => run(copy.renewing, async () => {
    const result = await api.dataRenew(deckId);
    if (result.errors?.length) notify(result.errors.join(' '));
    if (!result.changed) { if (!result.errors?.length) notify(copy.current); return true; }
    notify(copy.done);
    window.location.hash = deckHref(result.deck_id).slice(1);
    return true;
  });
  const fixable = stale.filter(entry => entry.replacement);
  const fix = entries => act(copy.saving, () => api.dataTexts(deckId, {
    places: entries.map(entry => Object.fromEntries(FIELDS.filter(name => entry[name] !== undefined).map(name => [name, entry[name]]))) }));

  return <details ref={panel} className="panel" open={open} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">{copy.title}{stale.length > 0 && <span className="chip chip-amber ml-2">{stale.length}</span>}</summary>
    <div className="mt-3 space-y-3">
      {(versions.previous || versions.next.length > 0) && <p className="help [overflow-wrap:anywhere]">
        {versions.previous && <span className="mr-3">{copy.previous} <a className="underline" href={deckHref(versions.previous.deck_id)}>{versions.previous.title}</a></span>}
        {versions.next.map(item => <span key={item.deck_id} className="mr-3">{copy.next} <a className="underline" href={deckHref(item.deck_id)}>{item.title}</a></span>)}
      </p>}
      {tables.length > 0 && <div className="space-y-1">
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn btn-primary min-h-11 sm:min-h-0" disabled={!!busy} onClick={renew}><CopyPlus size={16} aria-hidden="true" />{copy.renew}</button>
          <button type="button" className="btn min-h-11 sm:min-h-0" disabled={!!busy}
            onClick={() => act(copy.saving, () => api.dataLinkControl(deckId, { action: frozen ? 'resume' : 'pause' }))}>
            {frozen ? <Play size={16} aria-hidden="true" /> : <Pause size={16} aria-hidden="true" />}{frozen ? copy.follow : copy.freeze}</button>
        </div>
        <p className="help">{copy.renewHelp}</p>
      </div>}
      {stale.length > 0 && <section className="space-y-2" aria-label={copy.stale}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-semibold">{copy.stale}</h3>
          {fixable.length > 1 && <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={!!busy} onClick={() => fix(fixable)}>{copy.all}</button>}
        </div>
        <ul className="space-y-2">{stale.map((entry, index) => <li key={index} className="flex flex-wrap items-center justify-between gap-2 rounded border border-[var(--line)] p-2">
          <span className="min-w-0 flex-1 basis-56 [overflow-wrap:anywhere]">
            <span className="help">{entry.position}. {copy.place[entry.field]} · {entry.row}</span><br />{entry.text}</span>
          {entry.replacement && <button type="button" className="btn btn-sm num min-h-11 sm:min-h-0" disabled={!!busy} onClick={() => fix([entry])}>
            {entry.printed} → {entry.replacement}<span className="sr-only">{copy.change.replace('{n}', entry.replacement)}</span></button>}
        </li>)}</ul>
      </section>}
      {tables.map(table => <section key={table.link_id} className="space-y-2" aria-label={table.title}>
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="min-w-0 font-semibold [overflow-wrap:anywhere]">{table.title || table.origin?.title}</h3>
          {table.origin?.version != null && <span className="chip num">{copy.version} {table.origin.version}</span>}
          <span className={table.enabled ? 'chip chip-ok' : 'chip'}>{table.enabled ? copy.following : copy.frozen}</span>
        </div>
        {table.error && <p className="help" role="alert">{table.error}</p>}
        {table.origin && <a className="btn btn-sm min-h-11 sm:min-h-0" href={savedRows(table.origin.snapshot_id, table.origin.marked_rows)}>{copy.saved}</a>}
        {table.origin?.address && <FamilyLinks className="help [overflow-wrap:anywhere]" lang={lang}>{`${copy.rows} · ${table.origin.address}`}</FamilyLinks>}
        <ul className="space-y-2">{table.visuals.map(visual => <Visual key={visual.binding_id} visual={visual} copy={copy} deckId={deckId} disabled={!!busy}
          onUseTable={binding => act(copy.saving, () => api.dataLinkControl(deckId, { action: 'use_table', binding_id: binding }))} />)}</ul>
      </section>)}
    </div>
  </details>;
}
