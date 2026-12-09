import React, { useRef, useState } from 'react';
import { useApp } from '../../App.jsx';
import { useDeck } from '../../components/deckContext.js';
import { Busy, Field, useAsync } from '../../components/ui.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';
import AtlasFigureFiles from './AtlasFigureFiles.jsx';

const labels = {
  es: { title: 'Renovar figura de la familia', visual: 'Visual de la diapositiva', asset: 'Archivo de la nueva revisión (JSON)',
    action: 'Actualizar figura', project: 'Dirección del proyecto de Atlas', revision: 'Revisión del proyecto',
    address: 'Dirección del archivo de Atlas', fileRevision: 'Revisión del archivo (opcional)',
    current: 'Si dejas la revisión vacía se usa la que Atlas tiene como vigente.',
    browse: 'Buscar en los archivos del proyecto', history: 'Ver revisiones en Atlas', chooseRevision: 'Elegir revisión registrada', selectRevision: 'Selecciona una revisión',
    latest: 'Vigente', noRevisions: 'Atlas no tiene revisiones registradas de este archivo.',
    historyLoading: 'Leyendo revisiones…', historyError: 'No se han podido leer las revisiones.',
    historyHelp: 'El archivo debe seguir vigente o estar conservado en Atlas.',
    json: 'Usar ficha JSON', useAddress: 'Usar dirección de Atlas',
    file_address: 'Escribe la dirección de un archivo registrado en Atlas.', atlas_unavailable: 'Atlas no ha podido entregar el archivo.',
    loading: 'Leyendo procedencia…', busy: 'Actualizando figura…', done: 'Figura actualizada.',
    save: 'Al actualizar la figura se guardarán los cambios de la diapositiva.',
    badJson: 'Pega la ficha JSON del archivo de Atlas.', source: 'Procedencia',
    chart_format: 'Para un gráfico editable, usa un archivo JSON con sus categorías y series.',
    revision_unavailable: 'La revisión indicada ya no está disponible.', error: 'No se ha podido actualizar la figura.' },
  en: { title: 'Update family figure', visual: 'Slide visual', asset: 'File for the new revision (JSON)',
    action: 'Replace figure', project: 'Atlas project address', revision: 'Project revision',
    address: 'Atlas file address', fileRevision: 'File revision (optional)',
    current: 'Leave the revision blank to use the current revision in Atlas.',
    browse: 'Browse project files', history: 'View revisions in Atlas', chooseRevision: 'Choose a recorded revision', selectRevision: 'Select a revision',
    latest: 'Current', noRevisions: 'Atlas has no recorded revisions of this file.',
    historyLoading: 'Loading revisions…', historyError: 'Could not load revisions.',
    historyHelp: 'The file must be current or have a retained copy in Atlas.',
    json: 'Use JSON record', useAddress: 'Use Atlas address',
    file_address: 'Enter the address of a file registered in Atlas.', atlas_unavailable: 'Atlas could not deliver the file.',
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
  const [mode, setMode] = useState('address');
  const [address, setAddress] = useState(null);
  const [fileRevision, setFileRevision] = useState('');
  const [historyAddress, setHistoryAddress] = useState('');
  const [pickFile, setPickFile] = useState(false);
  const [context, setContext] = useState(null);
  const [project, setProject] = useState('');
  const [revision, setRevision] = useState('');
  const [status, setStatus] = useState('');
  const identity = useRef(null);
  const visuals = slide.blocks.map((block, index) => ({ block, index })).filter(({ block }) => ['image', 'chart'].includes(block.type));
  const selected = visuals.find(({ index }) => String(index) === picked) || visuals[0];
  const current = context?.items.find(item => item.block_id === selected?.block.id)?.asset.file;
  const currentAddress = current?.locator ? current.uri.split('#')[0] + '#' + encodeURIComponent(current.locator) : current?.uri;
  const fileAddress = address ?? currentAddress ?? '';
  const canSend = mode === 'json' ? text.trim() : fileAddress.trim();

  function chooseFile(uri) {
    setAddress(uri);
    setFileRevision('');
    setHistoryAddress('');
    setPickFile(false);
  }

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
    let figure = { uri: fileAddress.trim(), ...(fileRevision.trim() && { revision: fileRevision.trim() }) };
    if (mode === 'json') {
      try {
        figure = JSON.parse(text);
        if (!figure?.file?.uri) throw new Error();
      } catch {
        setStatus('badJson');
        return;
      }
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
          body: JSON.stringify({ v: 1, request_id: id, flow_id: id, origin: figure.file || target,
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
                onChange={event => { setPicked(event.target.value); setAddress(null); setFileRevision(''); setHistoryAddress(''); setStatus(''); }}>
          {visuals.map(({ block, index }) => <option value={index} key={block.id || index}>
            {index + 1}. {block.caption || block.title || t('block_' + block.type)}
          </option>)}
        </select>
      </Field>
      {current && <FamilyLinks className="help [overflow-wrap:anywhere]" lang={lang}>
        {copy.source + ' · ' + currentAddress}
      </FamilyLinks>}
      {status !== 'loading' && !context?.project && <>
        <Field label={copy.project}>
          <input className="field" value={project} required disabled={!!busy} onChange={event => setProject(event.target.value)} />
        </Field>
        <Field label={copy.revision}>
          <input className="field" value={revision} required disabled={!!busy} onChange={event => setRevision(event.target.value)} />
        </Field>
      </>}
      {mode === 'address' ? <>
        {project.trim() && <>
          <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" aria-expanded={pickFile}
            disabled={!!busy} onClick={() => setPickFile(!pickFile)}>{copy.browse}</button>
          {pickFile && <AtlasFigureFiles project={project.trim()} lang={lang} onChoose={chooseFile} disabled={!!busy} />}
        </>}
        <Field label={copy.address}>
          <input className="field" placeholder="hoard://atlas/file/…" value={fileAddress} disabled={!!busy}
                 onChange={event => { setAddress(event.target.value); setFileRevision(''); setHistoryAddress(''); }} />
        </Field>
        <button type="button" className="btn btn-sm" aria-expanded={!!historyAddress}
          disabled={!!busy || !fileAddress.trim()}
          onClick={() => setHistoryAddress(historyAddress ? '' : fileAddress.trim())}>{copy.history}</button>
        {historyAddress && <RevisionPicker address={historyAddress} value={fileRevision}
          onSelect={setFileRevision} disabled={!!busy} copy={copy} />}
        <Field label={copy.fileRevision} help={copy.current}>
          <input className="field" value={fileRevision} disabled={!!busy} onChange={event => setFileRevision(event.target.value)} />
        </Field>
      </> : <Field label={copy.asset}>
        <textarea className="field font-mono" rows={4} value={text} disabled={!!busy}
                  onChange={event => setText(event.target.value)} />
      </Field>}
      {dirty && <p className="help">{copy.save}</p>}
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn btn-primary min-h-11 sm:min-h-0" disabled={!!busy || status === 'loading' || !canSend}>
          {busy === copy.busy ? copy.busy : copy.action}
        </button>
        <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={!!busy}
                onClick={() => { setMode(mode === 'address' ? 'json' : 'address'); setStatus(''); }}>
          {mode === 'address' ? copy.json : copy.useAddress}
        </button>
      </div>
      {status && <p className="help" role={['done', 'loading'].includes(status) ? 'status' : 'alert'}>{copy[status]}</p>}
    </form>
  </details>;
}

function RevisionPicker({ address, value, onSelect, disabled, copy }) {
  const { t } = useApp();
  const history = useAsync(async () => {
    const response = await fetch('/api/family/atlas-file-revisions?' + new URLSearchParams({ uri: address }));
    const result = await response.json();
    if (!response.ok) throw new Error(copy[result.code] || copy.historyError);
    return result;
  }, [address]);
  if (history.loading) return <Busy label={copy.historyLoading} />;
  if (history.error) return <p className="help" role="alert">{history.error.message}{' '}
    <button className="btn-link" type="button" onClick={history.reload}>{t('retry')}</button>
  </p>;
  const items = history.data?.items || [];
  if (!items.length) return <p className="help">{copy.noRevisions}</p>;
  return <Field label={copy.chooseRevision} help={copy.historyHelp}>
    <select className="field" disabled={disabled}
      value={items.some(item => item.revision === value) ? value : ''}
      onChange={event => onSelect(event.target.value)}>
      <option value="">{copy.selectRevision}</option>
      {items.map(item => <option value={item.revision} key={item.seq}>
        {'#' + item.seq}{item.revision === history.data.current ? ' · ' + copy.latest : ''}
      </option>)}
    </select>
  </Field>;
}
