import React, { useEffect, useState } from 'react';
import { useApp } from '../../App.jsx';
import { Busy, Field, useAsync } from '../../components/ui.jsx';
import ChartDossierShare from './ChartDossierShare.jsx';
import ChartReviewSlides from './ChartReviewSlides.jsx';

const labels = {
  es: { empty: 'Este gráfico no tiene datos.', error: 'No se han podido leer los datos del gráfico.',
    category: 'Categoría', series: 'Serie', revision: 'Revisión', rows: (count, total) => count + ' de ' + total + ' filas',
    x_values: 'X', lower: 'Inferior', upper: 'Superior', sizes: 'Tamaño', values: 'Valor',
    changes: 'Cambios respecto al gráfico guardado', unchanged: 'Los datos coinciden con el gráfico guardado.',
    unit: 'Unidad', position: 'Fila', cell: 'Dato', saved: 'Guardado', incoming: 'Propuesto', missing: 'Sin dato',
    changePage: (start, end, total) => start + '–' + end + ' de ' + total + ' celdas que cambian',
    all: 'Todas las series', filter: 'Filtrar cambios', filtering: 'Buscando cambios…', noMatches: 'Sin cambios para este filtro.',
    previous: 'Cambios anteriores', next: 'Cambios siguientes', select: 'Seleccionar cambio',
    copy: 'Copiar selección', copied: 'Selección copiada.', copyFallback: 'Copia la tabla desde este campo.',
    download: 'Descargar CSV de cambios', downloading: 'Preparando el CSV…', downloadError: 'No se ha podido descargar el CSV.',
    filename: 'cambios-grafico.csv' },
  en: { empty: 'This chart has no data.', error: 'Could not read the chart data.',
    category: 'Category', series: 'Series', revision: 'Revision', rows: (count, total) => count + ' of ' + total + ' rows',
    x_values: 'X', lower: 'Lower', upper: 'Upper', sizes: 'Size', values: 'Value',
    changes: 'Changes from the saved chart', unchanged: 'The data matches the saved chart.',
    unit: 'Unit', position: 'Row', cell: 'Field', saved: 'Saved', incoming: 'Proposed', missing: 'No data',
    changePage: (start, end, total) => start + '–' + end + ' of ' + total + ' changed cells',
    all: 'All series', filter: 'Filter changes', filtering: 'Finding changes…', noMatches: 'No changes match this filter.',
    previous: 'Previous changes', next: 'Next changes', select: 'Select change',
    copy: 'Copy selection', copied: 'Selection copied.', copyFallback: 'Copy the table from this field.',
    download: 'Download changes CSV', downloading: 'Preparing CSV…', downloadError: 'Could not download the CSV.',
    filename: 'chart-changes.csv' },
};
const supplemental = ['x_values', 'lower', 'upper', 'sizes'];

export default function ChartDataPreview({ address, revision, selectionKey, deckId, slideId, blockIndex, lang, copy, onReviewed, onArchive,
  baselineRevision, startSeries = '', startRow = '' }) {
  const { t } = useApp();
  const local = labels[lang] || labels.es;
  const route = '/api/decks/' + encodeURIComponent(deckId) + '/slides/' + encodeURIComponent(slideId) + '/family-chart-comparison';
  function comparisonParams(exactRevision, options = {}) {
    const params = new URLSearchParams({ uri: address, block_index: blockIndex });
    if (exactRevision) params.set('revision', exactRevision);
    for (const [key, value] of Object.entries(options)) {
      if (value !== '') params.set(key, value);
    }
    return params;
  }
  async function requestComparison(exactRevision, options) {
    const response = await fetch(route + '?' + comparisonParams(exactRevision, options));
    const result = await response.json();
    if (!response.ok) throw new Error(result.code);
    return result;
  }
  const { loading, error, data, reload } = useAsync(() => requestComparison(revision, {
    slide_revision: baselineRevision ?? '', series_index: startSeries, row_number: startRow,
  }), [route, blockIndex, address, revision, baselineRevision, startSeries, startRow]);

  const sourceRevision = data?.source?.revision;
  useEffect(() => {
    if (!loading && sourceRevision) onReviewed?.({ key: selectionKey, revision: sourceRevision });
  }, [loading, onReviewed, selectionKey, sourceRevision]);

  if (loading) return <Busy label={copy.previewLoading} />;
  if (error) return <p className="help" role="alert">{copy[error.message] || local.error}{' '}
    <button className="btn-link" type="button" onClick={reload}>{t('retry')}</button>
  </p>;

  async function writeComparison(action, filters, fields) {
    const params = comparisonParams(sourceRevision, { ...filters, slide_revision: data.slide_revision, lang });
    const body = { ...Object.fromEntries(params), ...fields };
    const response = await fetch(route + '/' + action, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error();
    const result = await response.json();
    if (action === 'archive') onArchive?.();
    return result;
  }

  const columns = data.series.flatMap((item, index) => {
    const name = item.name || local.series + ' ' + (index + 1);
    return [
      { key: index + '-values', label: name, values: item.values },
      ...supplemental.filter(key => item[key]).map(key => ({
        key: index + '-' + key, label: name + ' · ' + local[key], values: item[key],
      })),
    ];
  });
  return <section aria-label={copy.preview} className="min-w-0 space-y-2 rounded-lg border border-line p-3">
    <p className="font-semibold [overflow-wrap:anywhere]">{data.title}{data.unit && ' · ' + data.unit}</p>
    <p className="help [overflow-wrap:anywhere]">{local.revision + ' · ' + sourceRevision}</p>
    <Changes initial={data.comparison} copy={local} lang={lang} writeComparison={writeComparison}
      startSeries={startSeries} startRow={startRow} requestPage={async options =>
      (await requestComparison(sourceRevision, { ...options, slide_revision: data.slide_revision })).comparison}
      downloadPath={filters => route + '/csv?' + comparisonParams(sourceRevision, { ...filters, slide_revision: data.slide_revision, lang })} />
    {data.sample_count ? <>
      <p className="help">{local.rows(data.sample_count, data.point_count)}</p>
      <div className="max-w-full overflow-x-auto" tabIndex={0} role="region" aria-label={data.title}>
        <table className="w-full text-left text-sm" aria-label={data.title}>
          <thead><tr>
            <th scope="col" className="px-2 py-1">{local.category}</th>
            {columns.map(column => <th key={column.key} scope="col" className="whitespace-nowrap px-2 py-1">{column.label}</th>)}
          </tr></thead>
          <tbody>{Array.from({ length: data.sample_count }, (_, index) => <tr key={index} className="border-t border-line">
            <th scope="row" className="max-w-40 px-2 py-1 font-normal [overflow-wrap:anywhere]">{data.categories[index] ?? index + 1}</th>
            {columns.map(column => <td key={column.key} className="px-2 py-1">{column.values[index] ?? '—'}</td>)}
          </tr>)}</tbody>
        </table>
      </div>
    </> : <p className="help">{local.empty}</p>}
  </section>;
}


function Changes({ initial, copy, lang, requestPage, downloadPath, writeComparison, startSeries, startRow }) {
  const [comparison, setComparison] = useState(initial);
  const [filters, setFilters] = useState({ series_index: String(startSeries), row_number: String(startRow) });
  const [activeFilters, setActiveFilters] = useState(filters);
  const [selected, setSelected] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const [clipboard, setClipboard] = useState(null);
  const [downloadStatus, setDownloadStatus] = useState('');
  const { changes, change_count: total, total_change_count: all, offset, next_offset, previous_offset,
    series_before: before, series_after: after, unit_before, unit_after } = comparison;
  const seriesChanged = JSON.stringify(before) !== JSON.stringify(after);
  const unitChanged = unit_before !== unit_after;
  const seriesCount = Math.max(before.length, after.length);
  const seriesLabel = index => after[index] || before[index] || copy.series + ' ' + (index + 1);
  const showValue = (change, key) => key in change ? change[key] ?? copy.missing : '—';
  const columns = [copy.position, copy.cell, copy.saved, copy.incoming];

  async function loadPage(changeOffset, nextFilters) {
    setBusy(true);
    setError(false);
    try {
      const next = await requestPage({ ...nextFilters, change_offset: changeOffset });
      setComparison(next);
      setActiveFilters(nextFilters);
      setSelected([]);
      setClipboard(null);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  function toggle(index) {
    setSelected(current => current.includes(index) ? current.filter(item => item !== index) : [...current, index]);
    setClipboard(null);
  }

  function cells(change) {
    const field = change.series ? seriesLabel(change.series - 1) + ' · ' + copy[change.field] : copy.category;
    return [change.row, field, showValue(change, 'before'), showValue(change, 'after')];
  }

  async function copyChanges() {
    const rows = [columns, ...changes.filter((_, index) => selected.includes(index)).map(cells)];
    const text = rows.map(row => row.map(cell => String(cell).replace(/[\t\r\n]+/g, ' ')).join('\t')).join('\n');
    try {
      await navigator.clipboard.writeText(text);
      setClipboard({ copied: true });
    } catch {
      setClipboard({ text });
    }
  }

  async function downloadChanges() {
    setDownloadStatus('downloading');
    try {
      const response = await fetch(downloadPath(activeFilters));
      if (!response.ok) throw new Error();
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = url;
      link.download = copy.filename;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 0);
      setDownloadStatus('');
    } catch {
      setDownloadStatus('downloadError');
    }
  }

  if (!all && !seriesChanged && !unitChanged) return <p className="help" role="status">{copy.unchanged}</p>;
  return <section className="space-y-2" aria-label={copy.changes}>
    <p className="font-semibold">{copy.changes}</p>
    {seriesChanged && <p className="help [overflow-wrap:anywhere]">
      {copy.series + ' · ' + (before.join(', ') || '—') + ' → ' + (after.join(', ') || '—')}
    </p>}
    {unitChanged && <p className="help [overflow-wrap:anywhere]">
      {copy.unit + ' · ' + (unit_before || '—') + ' → ' + (unit_after || '—')}
    </p>}
    {!!all && <>
      <div className="grid gap-2 sm:grid-cols-3 sm:items-end">
        <Field label={copy.series}>
          <select className="field" aria-label={copy.series} value={filters.series_index} disabled={busy}
            onChange={event => setFilters({ ...filters, series_index: event.target.value })}>
            <option value="">{copy.all}</option>
            <option value="0">{copy.category}</option>
            {Array.from({ length: seriesCount }, (_, index) =>
              <option key={index} value={index + 1}>{seriesLabel(index)}</option>)}
          </select>
        </Field>
        <Field label={copy.position}>
          <input className="field" type="number" step="1" value={filters.row_number} disabled={busy}
            onChange={event => setFilters({ ...filters, row_number: event.target.value })} />
        </Field>
        <button className="btn btn-sm min-h-11 sm:min-h-0" type="button" disabled={busy}
          onClick={() => loadPage(0, filters)}>{copy.filter}</button>
      </div>
      {error && <p className="help" role="alert">{copy.error}</p>}
      <p className="help" role="status">{busy ? copy.filtering : total ? copy.changePage(offset + 1, offset + changes.length, total) : copy.noMatches}</p>
      {!!changes.length && <div className="max-w-full overflow-x-auto" tabIndex={0} role="region" aria-label={copy.changes}>
        <table className="w-full text-left text-sm" aria-label={copy.changes}>
          <thead><tr>
            <th scope="col" className="sr-only">{copy.select}</th>
            {columns.map(label => <th key={label} scope="col" className="px-2 py-1">{label}</th>)}
          </tr></thead>
          <tbody>{changes.map((change, index) => {
            const [row, field, left, right] = cells(change);
            return <tr key={JSON.stringify([change.field, change.series, change.row])} className="border-t border-line">
              <td className="px-2 py-1"><input type="checkbox" checked={selected.includes(index)} disabled={busy}
                aria-label={copy.select + ' · ' + row + ' · ' + field} onChange={() => toggle(index)} /></td>
              <th scope="row" className="px-2 py-1 font-normal">{row}</th>
              {[field, left, right].map((value, column) =>
                <td key={column} className="max-w-40 px-2 py-1 [overflow-wrap:anywhere]">{value}</td>)}
            </tr>;
          })}</tbody>
        </table>
      </div>}
      <div className="flex flex-wrap gap-2">
        {previous_offset !== null && <button className="btn btn-sm min-h-11 sm:min-h-0" type="button" disabled={busy}
          onClick={() => loadPage(previous_offset, activeFilters)}>{copy.previous}</button>}
        {next_offset !== null && <button className="btn btn-sm min-h-11 sm:min-h-0" type="button" disabled={busy}
          onClick={() => loadPage(next_offset, activeFilters)}>{copy.next}</button>}
        {!!changes.length && <button className="btn btn-sm min-h-11 sm:min-h-0" type="button" disabled={busy || !selected.length}
          onClick={copyChanges}>{copy.copy}</button>}
        {!!total && <button className="btn btn-sm min-h-11 sm:min-h-0" type="button" disabled={busy || downloadStatus === 'downloading'}
          onClick={downloadChanges}>{downloadStatus === 'downloading' ? copy.downloading : copy.download}</button>}
      </div>
      {!!total && <div key={JSON.stringify(activeFilters)} className="space-y-2">
        <ChartReviewSlides lang={lang} disabled={busy} create={() => writeComparison('review', activeFilters)} />
        <ChartDossierShare lang={lang} disabled={busy} send={dossier => writeComparison('archive', activeFilters, { dossier })} />
      </div>}
      {downloadStatus === 'downloadError' && <p className="help" role="alert">{copy.downloadError}</p>}
      {clipboard?.copied && <p className="help" role="status">{copy.copied}</p>}
      {clipboard?.text && <Field label={copy.copyFallback}>
        <textarea className="field" readOnly value={clipboard.text} onFocus={event => event.target.select()} />
      </Field>}
    </>}
  </section>;
}
