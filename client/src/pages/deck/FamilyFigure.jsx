import React, { useRef, useState } from 'react';
import { useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';
import { Field } from '../../components/ui.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';

const labels = {
  es: { title: 'Renovar figura de la familia', visual: 'Visual de la diapositiva', asset: 'Archivo de la nueva revisión (JSON)',
    action: 'Actualizar figura', project: 'Dirección del proyecto de Atlas', revision: 'Revisión del proyecto',
    loading: 'Leyendo procedencia…', busy: 'Actualizando figura…', done: 'Figura actualizada.',
    save: 'Al actualizar la figura se guardarán los cambios de la diapositiva.',
    badJson: 'Pega la ficha JSON del archivo de Atlas.', source: 'Procedencia',
    chart_format: 'Para un gráfico editable, usa un archivo JSON con sus categorías y series.',
    revision_unavailable: 'La revisión indicada ya no está disponible.', error: 'No se ha podido actualizar la figura.' },
  en: { title: 'Update family figure', visual: 'Slide visual', asset: 'File for the new revision (JSON)',
    action: 'Replace figure', project: 'Atlas project address', revision: 'Project revision',
    loading: 'Reading provenance…', busy: 'Updating figure…', done: 'Figure updated.',
    save: 'Updating the figure also saves changes to this slide.',
    badJson: 'Paste the Atlas file JSON.', source: 'Source',
    chart_format: 'For an editable chart, use a JSON file with its categories and series.',
    revision_unavailable: 'The requested revision is no longer available.', error: 'Could not update the figure.' },
};

export default function FamilyFigure({ slide, dirty, save }) {
  const { lang, t, notify } = useApp();
  const { deckId, busy, reload, run } = useDeck();
  const copy = labels[lang] || labels.es;
  const url = '/api/decks/' + encodeURIComponent(deckId) + '/slides/' + encodeURIComponent(slide.id) + '/family-figures';
  const [picked, setPicked] = useState('');
  const [text, setText] = useState('');
  const [context, setContext] = useState(null);
  const [project, setProject] = useState('');
  const [revision, setRevision] = useState('');
  const [status, setStatus] = useState('');
  const identity = useRef(null);
  const visuals = slide.blocks.map((block, index) => ({ block, index })).filter(({ block }) => ['image', 'chart'].includes(block.type));
  const selected = visuals.find(({ index }) => String(index) === picked) || visuals[0];
  const current = context?.items.find(item => item.block_id === selected?.block.id)?.asset.file;

  async function load() {
    setStatus('loading');
    try {
      const response = await fetch(url);
      if (!response.ok) throw new Error();
      const result = await response.json();
      setContext(result);
      if (result.project) {
        setProject(result.project.uri);
        setRevision(result.project.revision);
      }
      setStatus('');
    } catch {
      setStatus('error');
    }
  }

  async function replace(event) {
    event.preventDefault();
    let figure;
    try {
      figure = JSON.parse(text);
      if (!figure?.file?.uri) throw new Error();
    } catch {
      setStatus('badJson');
      return;
    }
    await run(copy.busy, async () => {
      let saved = slide;
      let replaced = false;
      try {
        if (dirty) saved = await save();
        const target = { uri: 'hoard://cicero/slide/' + slide.id, revision: String(saved.revision) };
        const payload = { target, figure, ...(selected.block.id ? { block_id: selected.block.id } : { block_index: selected.index }) };
        const key = JSON.stringify([payload, project, revision]);
        if (identity.current?.key !== key) {
          const id = globalThis.crypto?.randomUUID?.() || String(Date.now()) + '-' + Math.random().toString(36).slice(2);
          identity.current = { key, id };
        }
        const id = identity.current.id;
        const response = await fetch(url, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ v: 1, request_id: id, flow_id: id, origin: figure.file,
            project: { uri: project.trim(), revision: revision.trim() },
            scope: context?.project?.uri === project.trim() && context?.scope ? context.scope : { sphere: 'work' }, payload }),
        });
        const receipt = await response.json();
        if (!response.ok || receipt.status !== 'done') throw new Error(copy[receipt.code] || copy.error);
        replaced = true;
      } finally {
        if (replaced || saved !== slide) await reload();
      }
      notify(copy.done);
    });
  }

  if (!selected) return null;
  return <details className="panel" onToggle={event => {
    if (event.currentTarget.open && context === null) load();
  }}>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    <form className="mt-3 space-y-3" aria-label={copy.title} onSubmit={replace}>
      <Field label={copy.visual}>
        <select className="field" value={String(selected.index)} disabled={!!busy}
                onChange={event => { setPicked(event.target.value); setStatus(''); }}>
          {visuals.map(({ block, index }) => <option value={index} key={block.id || index}>
            {index + 1}. {block.caption || block.title || t('block_' + block.type)}
          </option>)}
        </select>
      </Field>
      {current && <FamilyLinks className="help [overflow-wrap:anywhere]" lang={lang}>
        {copy.source + ' · ' + current.uri + (current.locator ? '#' + encodeURIComponent(current.locator) : '')}
      </FamilyLinks>}
      {status !== 'loading' && !context?.project && <>
        <Field label={copy.project}>
          <input className="field" value={project} required disabled={!!busy} onChange={event => setProject(event.target.value)} />
        </Field>
        <Field label={copy.revision}>
          <input className="field" value={revision} required disabled={!!busy} onChange={event => setRevision(event.target.value)} />
        </Field>
      </>}
      <Field label={copy.asset}>
        <textarea className="field font-mono" rows={4} value={text} disabled={!!busy}
                  onChange={event => setText(event.target.value)} />
      </Field>
      {dirty && <p className="help">{copy.save}</p>}
      <button type="submit" className="btn btn-primary min-h-11 sm:min-h-0" disabled={!!busy || status === 'loading' || !text.trim()}>
        {busy === copy.busy ? copy.busy : copy.action}
      </button>
      {status && <p className="help" role={['done', 'loading'].includes(status) ? 'status' : 'alert'}>{copy[status]}</p>}
    </form>
  </details>;
}
