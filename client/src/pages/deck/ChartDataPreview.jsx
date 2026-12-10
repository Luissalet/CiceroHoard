import React, { useEffect } from 'react';
import { useApp } from '../../App.jsx';
import { Busy, useAsync } from '../../components/ui.jsx';

const labels = {
  es: { empty: 'Este gráfico no tiene datos.', error: 'No se han podido leer los datos del gráfico.',
    category: 'Categoría', series: 'Serie', revision: 'Revisión', rows: (count, total) => count + ' de ' + total + ' filas',
    x_values: 'X', lower: 'Inferior', upper: 'Superior', sizes: 'Tamaño' },
  en: { empty: 'This chart has no data.', error: 'Could not read the chart data.',
    category: 'Category', series: 'Series', revision: 'Revision', rows: (count, total) => count + ' of ' + total + ' rows',
    x_values: 'X', lower: 'Lower', upper: 'Upper', sizes: 'Size' },
};
const supplemental = ['x_values', 'lower', 'upper', 'sizes'];

export default function ChartDataPreview({ address, revision, selectionKey, lang, copy, onReviewed }) {
  const { t } = useApp();
  const local = labels[lang] || labels.es;
  const { loading, error, data, reload } = useAsync(async () => {
    const params = new URLSearchParams({ uri: address });
    if (revision) params.set('revision', revision);
    const response = await fetch('/api/family/atlas-chart-preview?' + params);
    const result = await response.json();
    if (!response.ok) throw new Error(result.code);
    return result;
  }, [address, revision]);

  const sourceRevision = data?.source?.revision;
  useEffect(() => {
    if (!loading && sourceRevision) onReviewed({ key: selectionKey, revision: sourceRevision });
  }, [loading, onReviewed, selectionKey, sourceRevision]);

  if (loading) return <Busy label={copy.previewLoading} />;
  if (error) return <p className="help" role="alert">{copy[error.message] || local.error}{' '}
    <button className="btn-link" type="button" onClick={reload}>{t('retry')}</button>
  </p>;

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
