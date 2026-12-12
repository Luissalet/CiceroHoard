import React, { useState } from 'react';
import { useAsync } from '../../components/ui.jsx';

const labels = {
  es: {
    reversed: 'La tendencia se ha invertido', conflict: 'Revisa la tendencia del título', evidence: 'Tendencia del título',
    up: 'Aumento', down: 'Descenso', flat: 'Sin cambio neto', current: 'Ahora', previous: 'Antes',
    snapshot: 'Tabla', row: 'Fila', changed: 'Valor modificado', chart: 'Ir al gráfico', suggest: 'Usar en el borrador',
    loading: 'Abriendo la fila…', error: 'No se ha podido abrir la fila.', retry: 'Reintentar',
  },
  en: {
    reversed: 'The trend has reversed', conflict: 'Check the trend in the title', evidence: 'Title trend',
    up: 'Increase', down: 'Decrease', flat: 'No net change', current: 'Now', previous: 'Before',
    snapshot: 'Table', row: 'Row', changed: 'Changed value', chart: 'Go to chart', suggest: 'Use in draft',
    loading: 'Opening row…', error: 'Could not open this row.', retry: 'Retry',
  },
};

function SnapshotRow({ deckId, sourceId, row, trend, copy }) {
  const state = useAsync(async () => {
    const url = '/api/decks/' + encodeURIComponent(deckId) + '/datasets/' + sourceId;
    const response = await fetch(url + '?offset=' + (row - 1) + '&limit=1');
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (!data.rows.length) throw new Error();
    return data;
  }, [deckId, sourceId, row]);
  if (state.loading) return <p role="status" className="help">{copy.loading}</p>;
  if (state.error) return <p role="alert" className="help">{copy.error}{' '}
    <button className="btn btn-sm" type="button" onClick={state.reload}>{copy.retry}</button>
  </p>;
  return <dl className="mt-1 grid grid-cols-2 gap-1">
    {state.data.columns.map((name, i) => <React.Fragment key={name}>
      <dt className={name === trend.series || name === trend.category_column ? 'font-semibold' : 'help'}>{name}</dt>
      <dd className="num">{String(state.data.rows[0][i] ?? '—')}</dd>
    </React.Fragment>)}
  </dl>;
}

function Endpoint({ deckId, sourceId, point, before, trend, copy }) {
  const [open, setOpen] = useState(false);
  return <details onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer py-1">
      {point.category} · <strong className="num">{point.value} {trend.unit}</strong> · {copy.row} {point.row}
      {before && before.category === point.category && before.value !== point.value &&
        <span className="chip ml-1">{copy.changed}</span>}
    </summary>
    {open && <SnapshotRow deckId={deckId} sourceId={sourceId} row={point.row} trend={trend} copy={copy} />}
  </details>;
}

export default function TitleTrend({ deckId, lang, trend, disabled, onTitle, onChart }) {
  const copy = labels[lang] || labels.es;
  const heading = trend.conflict ? (trend.reversed ? copy.reversed : copy.conflict) : copy.evidence;
  return <section className="space-y-2 rounded border border-[var(--line)] p-3 [overflow-wrap:anywhere]">
    <h3 className="font-semibold">{heading} · {trend.series}</h3>
    {['previous', 'current'].map(key => {
      const snapshot = trend[key];
      if (!snapshot) return null;
      return <div className="border-t border-[var(--line)] pt-2" key={key}>
        <p><strong>{copy[key]} · {copy[snapshot.direction]}</strong>{' '}
          <span className="help">{copy.snapshot} #{snapshot.source_id}</span>
        </p>
        {['first', 'last'].map(end => <Endpoint key={end} deckId={deckId} sourceId={snapshot.source_id}
          point={snapshot[end]} before={key === 'current' && trend.previous?.[end]} trend={trend} copy={copy} />)}
      </div>;
    })}
    {trend.suggested_title && <p className="font-semibold">«{trend.suggested_title}»</p>}
    <div className="flex flex-wrap gap-2">
      {trend.suggested_title && <button type="button" className="btn btn-sm btn-primary" disabled={disabled}
        onClick={() => onTitle(trend.suggested_title)}>{copy.suggest}</button>}
      <button type="button" className="btn btn-sm" disabled={disabled} onClick={() => onChart(trend.position)}>
        {copy.chart} {trend.position}
      </button>
    </div>
  </section>;
}
