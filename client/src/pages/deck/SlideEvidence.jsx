import React, { useEffect, useRef, useState } from 'react';
import { useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';
import { useAsync } from '../../components/ui.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';
import FamilyCitationSearch from './FamilyCitationSearch.jsx';
import TitleTrend from './TitleTrend.jsx';

const labels = {
  es: { title: 'Cifras y procedencia', sources: 'Fuentes citadas', figures: 'Visuales',
    loading: 'Buscando coincidencias…', error: 'No se ha podido cargar la procedencia.', retry: 'Reintentar',
    none: 'No hay cifras que mostrar.', noSources: 'Añade fuentes en Encargo.', missing: 'Sin coincidencia en las fuentes citadas',
    matches: 'Coincidencias en las fuentes citadas', unsaved: 'Guarda los cambios para actualizar las coincidencias.',
    sectionOrigin: 'Origen de la sección recibida', more: 'Mostrar más cifras', original: 'Procedencia', without: 'Sin procedencia registrada', revision: 'Revisión',
    row: 'Fila', saved: 'Ver las filas usadas', rows: 'Tabla en su aplicación', chart: 'Abrir el gráfico', version: 'versión', frozen: 'Cifras congeladas', kept: 'Valor puesto a mano. La tabla dice', hidden: 'Fila oculta a mano' },
  en: { title: 'Numbers and sources', sources: 'Cited sources', figures: 'Visuals',
    loading: 'Finding source matches…', error: 'Could not load the evidence.', retry: 'Retry',
    none: 'No numbers to show.', noSources: 'Add sources in the brief.', missing: 'No match in the cited sources',
    matches: 'Matches in the cited sources', unsaved: 'Save changes to refresh the matches.',
    sectionOrigin: 'Received section source', more: 'Show more numbers', original: 'Source', without: 'No recorded provenance', revision: 'Revision',
    row: 'Row', saved: 'See the rows used', rows: 'Table in its app', chart: 'Open the chart', version: 'version', frozen: 'Frozen figures', kept: 'Typed by hand. The table says', hidden: 'Row hidden by hand' },
};

export const savedRows = (source, rows) => '#/source/' + encodeURIComponent(source) + (rows?.length ? '?rows=' + rows.join(',') : '');

/** The table behind a figure: its saved version, the link that opens those rows and what stays by hand. */
function TableOrigin({ table, copy, lang }) {
  return <>
    <p>{table.title}{table.version != null && ` · ${copy.version} ${table.version}`}{table.follows === false && ` · ${copy.frozen}`}</p>
    <a className="underline" href={savedRows(table.snapshot_id, table.marked_rows)}>{copy.saved}</a>
    {table.address && <FamilyLinks className="[overflow-wrap:anywhere]" lang={lang}>{`${copy.rows} · ${table.address}`}</FamilyLinks>}
    {table.chart_address && <FamilyLinks className="[overflow-wrap:anywhere]" lang={lang}>{`${copy.chart} · ${table.chart_address}`}</FamilyLinks>}
    {(table.change?.cells || []).slice(0, 6).map((cell, index) => <p key={index} className="num">
      {cell.row}{cell.column && ` · ${cell.column}`} · {String(cell.before ?? '—')} → {String(cell.after ?? '—')}</p>)}
    {(table.kept || []).map((edit, index) => <p key={`kept-${index}`}>
      {edit.field === 'row' ? `${copy.hidden} · ${edit.row}` : `${edit.row}${edit.column && ` · ${edit.column}`} · ${edit.value ?? '—'} · ${copy.kept} ${edit.table ?? '—'}`}</p>)}
  </>;
}

function Evidence({ slide, lang, t, copy, disabled, onTitle, onChart }) {
  const { deckId } = useDeck();
  const [limit, setLimit] = useState(12);
  const state = useAsync(async () => {
    const url = '/api/decks/' + encodeURIComponent(deckId) + '/slides/' + encodeURIComponent(slide.id) + '/evidence';
    const response = await fetch(url);
    if (!response.ok) throw new Error();
    return response.json();
  }, [deckId, slide.id, slide.revision]);

  if (state.loading) return <p className="help" role="status">{copy.loading}</p>;
  if (state.error) return <div className="flex flex-wrap gap-2">
    <p className="help" role="alert">{copy.error}</p>
    <button className="btn btn-sm" type="button" onClick={state.reload}>{copy.retry}</button>
  </div>;
  const { numbers, sources, visuals, section_origin: sectionOrigin } = state.data;
  const byId = new Map(sources.map(source => [source.source_id, source]));

  return <div className="space-y-3">
    {state.data.title_trend && <TitleTrend deckId={deckId} lang={lang} trend={state.data.title_trend}
      disabled={disabled || state.data.revision !== slide.revision} onTitle={onTitle} onChart={onChart} />}
    {sectionOrigin && <div className="rounded border border-[var(--line)] p-2 [overflow-wrap:anywhere]">
      <p className="font-semibold">{copy.sectionOrigin}</p>
      <FamilyLinks className="help" lang={lang}>{sectionOrigin.address}</FamilyLinks>
      <p className="help">{copy.revision} {sectionOrigin.origin.revision}</p>
    </div>}
    {numbers.length ? <ul className="space-y-2" aria-label={copy.matches}>
      {numbers.slice(0, limit).map(number => <li key={number.value} className="rounded border border-[var(--line)] p-2">
        <strong className="num">{number.value}</strong>
        {number.source_ids.length ? <ul className="mt-1 space-y-2">
          {number.source_ids.map(id => {
            const source = byId.get(id);
            return <li key={id} className="help [overflow-wrap:anywhere]">
              {source.excerpt && <p>{source.excerpt}</p>}
              {(number.cells?.[id] || []).map(cell => <p key={`${cell.row_number}-${cell.column}`}>
                <a className="underline" href={savedRows(id, [cell.row_number])}>{source.table?.title && `${source.table.title} · `}{copy.row} {cell.row_number} ({cell.row}) · {cell.column}</a></p>)}
              {source.address
                ? <FamilyLinks className="[overflow-wrap:anywhere]" lang={lang}>{source.address}</FamilyLinks>
                : <a className="underline" href={'#/source/' + encodeURIComponent(id)}>{source.title}</a>}
              {source.origin?.revision && <p>{copy.revision} {source.origin.revision}</p>}
            </li>;
          })}
        </ul> : <p className="help">{copy.missing}</p>}
      </li>)}
    </ul> : <p className="help">{copy.none}</p>}
    {numbers.length > limit && <button className="btn btn-sm" type="button" onClick={() => setLimit(limit + 12)}>{copy.more}</button>}
    {!!visuals.length && <ul className="space-y-2" aria-label={copy.figures}>
      {visuals.map(visual => {
        const file = visual.asset?.file;
        const address = file?.locator ? file.uri.split('#')[0] + '#' + encodeURIComponent(file.locator) : file?.uri;
        return <li key={visual.position} className="help [overflow-wrap:anywhere]">
          <strong>{visual.position}. {visual.label || t('block_' + visual.kind)}</strong>
          {file ? <>
            <FamilyLinks className="[overflow-wrap:anywhere]" lang={lang}>{copy.original + ' · ' + address}</FamilyLinks>
            <p>{copy.revision} {file.revision}</p>
          </> : visual.table ? <TableOrigin table={visual.table} copy={copy} lang={lang} /> : <p>{copy.without}</p>}
        </li>;
      })}
    </ul>}
  </div>;
}

export default function SlideEvidence({ slide, sourceIds, onSources, onCite, dirty, onTitle, onChart }) {
  const { lang, t } = useApp();
  const { deck, busy, query } = useDeck();
  const copy = labels[lang] || labels.es;
  const showEvidence = query?.has('evidence');
  const [open, setOpen] = useState(!!showEvidence);
  const panel = useRef(null);
  useEffect(() => {
    if (!showEvidence) return;
    setOpen(true);
    const frame = requestAnimationFrame(() => {
      panel.current?.querySelector('summary')?.focus({ preventScroll: true });
      panel.current?.scrollIntoView({ block: 'start' });
    });
    return () => cancelAnimationFrame(frame);
  }, [showEvidence]);

  return <details ref={panel} className="panel" open={open} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    {open && <div className="mt-3 space-y-3">
      <fieldset className="space-y-1">
        <legend className="label">{copy.sources}</legend>
        {deck.sources.length ? deck.sources.map(source => <label key={source.id}
          className="flex min-h-11 items-center gap-2 [overflow-wrap:anywhere] sm:min-h-8">
          <input type="checkbox" className="shrink-0" checked={sourceIds.includes(source.id)} disabled={!!busy}
                 onChange={event => onSources(event.target.checked ? [...sourceIds, source.id] : sourceIds.filter(id => id !== source.id))} />
          <span className="min-w-0">{source.title}</span>
        </label>) : <p className="help">{copy.noSources}</p>}
      </fieldset>
      <FamilyCitationSearch lang={lang} disabled={!!busy} onCite={onCite} />
      {dirty && <p className="help">{copy.unsaved}</p>}
      <Evidence key={slide.revision} slide={slide} lang={lang} t={t} copy={copy}
                disabled={dirty || !!busy} onTitle={onTitle} onChart={onChart} />
    </div>}
  </details>;
}
