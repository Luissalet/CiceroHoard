import React, { lazy, Suspense, useEffect, useState } from 'react';
import { Field } from '../../components/ui.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';

const ArchiveDossier = lazy(() => import('./ArchiveDossier.jsx'));
const ArchiveDossierSearch = lazy(() => import('./ArchiveDossierSearch.jsx'));

const labels = {
  es: { title: 'Enviar a otras aplicaciones', selected: 'Enviar selección a otras aplicaciones', single: 'Enviar esta diapositiva', saved: 'Se enviará la revisión guardada de la diapositiva.',
    action: 'Enviar revisión', destination: 'Destino', creative: 'Diapositiva de campaña', selection: 'Diapositivas',
    archive: 'Expediente documental', chart_comparison: 'Comparación de gráfico', campaign: 'Borrador de campaña', production: 'Montaje',
    project: 'Dirección del proyecto de Atlas', projectRevision: 'Revisión del proyecto', dossier: 'Dirección del expediente',
    dossierRevision: 'Revisión del expediente', channel: 'Canal', caption: 'Texto de la campaña',
    duration: 'Segundos por diapositiva', rate: 'Fotogramas por segundo',
    loading: 'Preparando el envío…', reading: 'Cargando los envíos…', retry: 'Reanudar envío',
    done: 'Recibido', pending: 'En proceso', failed: 'Pendiente de enviar', error: 'No se ha podido completar el envío.',
    repeatTitle: 'Destino de un envío anterior', repeatChoose: 'Elige un envío anterior', repeat: 'Enviar aquí la revisión actual',
    reuse: 'Cargar destino en el formulario', reused: 'Destino cargado. Puedes ajustar el envío.', style: 'Estilo del montaje',
    send_missing: 'El envío anterior ya no está disponible.', openSent: 'Abrir revisión enviada',
    empty: 'Aún no hay envíos.', destination_unavailable: 'El destino no ha podido recibir la revisión.',
    newDossier: 'Crear un expediente', findDossier: 'Buscar un expediente existente', dossierLoading: 'Abriendo expedientes…',
    atlas_unavailable: 'Atlas no ha podido guardar el material.', project_address: 'Escribe la dirección de un proyecto de Atlas.',
    no_slides: 'Añade alguna diapositiva antes de enviar.', dossier_required: 'Indica el expediente que recibirá el PDF.' },
  en: { title: 'Send to family apps', selected: 'Send selected slides to family apps', single: 'Send this slide', saved: 'The saved revision of this slide will be sent.',
    action: 'Send revision', destination: 'Destination', creative: 'Campaign slide', selection: 'Slides',
    archive: 'Document dossier', chart_comparison: 'Chart comparison', campaign: 'Campaign draft', production: 'Production board',
    project: 'Atlas project address', projectRevision: 'Project revision', dossier: 'Dossier address',
    dossierRevision: 'Dossier revision', channel: 'Channel', caption: 'Campaign caption',
    duration: 'Seconds per slide', rate: 'Frames per second',
    loading: 'Preparing delivery…', reading: 'Loading deliveries…', retry: 'Resume send',
    done: 'Received', pending: 'In progress', failed: 'Waiting to send', error: 'Could not complete the delivery.',
    repeatTitle: 'Previous delivery destination', repeatChoose: 'Choose a previous delivery', repeat: 'Send the current revision here',
    reuse: 'Use saved destination', reused: 'Destination loaded. You can adjust the delivery.', style: 'Production style',
    send_missing: 'The previous delivery is no longer available.', openSent: 'Open sent revision',
    empty: 'No deliveries yet.', destination_unavailable: 'The destination could not receive the revision.',
    newDossier: 'Create a dossier', findDossier: 'Find an existing dossier', dossierLoading: 'Opening dossiers…',
    atlas_unavailable: 'Atlas could not store the material.', project_address: 'Enter an Atlas project address.',
    no_slides: 'Add a slide before sending.', dossier_required: 'Enter the dossier that will receive the PDF.' },
};

export default function FamilyOutbox({ deckId, lang, slides, editorSlide, hasDraft, onSent, refreshVersion = 0 }) {
  const copy = labels[lang] || labels.es;
  const deckUrl = '/api/decks/' + encodeURIComponent(deckId);
  const url = deckUrl + '/family-sends';
  const slideUrl = editorSlide && deckUrl + '/slides/' + encodeURIComponent(editorSlide.id) + '/family-sends';
  const heading = editorSlide ? copy.single : slides ? copy.selected : copy.title;
  const slideIds = editorSlide ? [editorSlide.id] : slides?.map(slide => slide.id);
  const [values, setValues] = useState({
    destination: 'archive', project: '', projectRevision: '', dossier: '', dossierRevision: '',
    channel: 'social', caption: '', duration: 5, rate: 25, creative: slides?.[0]?.id || '',
  });
  const [history, setHistory] = useState(null);
  const [previousId, setPreviousId] = useState('');
  const [savedSettings, setSavedSettings] = useState(null);
  const [dossierFormOpen, setDossierFormOpen] = useState(false);
  const [dossierSearchOpen, setDossierSearchOpen] = useState(false);
  const [selectedDossier, setSelectedDossier] = useState(null);
  const previous = history?.filter(item => item.receipt.status === 'done' && item.destination !== 'chart_comparison') || [];
  const previousItem = previous.find(item => item.receipt.request_id === previousId);
  const receipts = editorSlide ? null : slides ? history?.filter(item => item.slide_ids?.join(',') === slideIds.join(',')) : history;
  const [context, setContext] = useState(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const update = key => event => setValues(current => ({ ...current, [key]: event.target.value }));
  const ref = (uri, revision, saved) => ({
    uri: uri.trim(), revision: revision.trim(), ...(saved?.uri === uri.trim() && saved.locator && { locator: saved.locator }),
  });
  const savedProject = savedSettings?.project?.uri === values.project.trim() ? savedSettings : null;
  const scope = savedProject?.scope || (context?.project?.uri === values.project.trim() ? context.scope : undefined);
  const style = values.destination === 'production' ? savedProject?.style : undefined;

  async function readHistory() {
    const response = await fetch(url);
    return response.ok ? response.json() : null;
  }

  async function load() {
    setBusy('reading');
    setError('');
    try {
      const result = await readHistory();
      if (!result) throw new Error();
      setHistory(result.items);
      setContext(result);
      if (result.project) setValues(current => current.project ? current : {
        ...current, project: result.project.uri, projectRevision: result.project.revision,
      });
    } catch {
      setError(copy.error);
    } finally {
      setBusy('');
    }
  }

  useEffect(() => {
    if (!refreshVersion || history === null) return;
    let active = true;
    readHistory().then(refreshed => {
      if (active && refreshed) setHistory(refreshed.items);
    }).catch(() => {});
    return () => { active = false; };
  }, [url, refreshVersion]);

  async function send(event, item) {
    event?.preventDefault();
    setBusy('loading');
    setError('');
    const destination = item?.destination || values.destination;
    const target = item ? url + '/' + encodeURIComponent(item.receipt.request_id) + '/retry' : slideUrl || url;
    const body = item ? undefined : {
      destination,
      ...(!editorSlide && slideIds && { slide_ids: slideIds }),
      project: ref(values.project, values.projectRevision, savedProject?.project),
      ...(scope && { scope }),
      ...(destination === 'archive' && { dossier: ref(values.dossier, values.dossierRevision,
        selectedDossier?.uri === values.dossier.trim() ? selectedDossier : savedSettings?.dossier) }),
      ...(destination === 'campaign' && {
        channel: values.channel.trim(), caption: values.caption.trim(), ...(values.creative && { slide_id: values.creative }),
      }),
      ...(destination === 'production' && {
        duration_ms: Math.round(Number(values.duration) * 1000), frame_rate: Number(values.rate), ...(style && { style }),
      }),
    };
    await submit(target, body);
  }

  function useDossier(reference) {
    setSelectedDossier(reference);
    setValues(current => ({ ...current, dossier: reference.uri, dossierRevision: reference.revision }));
  }

  function loadDestination() {
    const settings = previousItem?.settings;
    if (!settings?.project) return;
    setError('');
    setSavedSettings(settings);
    setValues({
      destination: previousItem.destination, project: settings.project.uri, projectRevision: settings.project.revision,
      dossier: settings.dossier?.uri || '', dossierRevision: settings.dossier?.revision || '',
      channel: settings.channel ?? 'social', caption: settings.caption ?? '',
      duration: (settings.duration_ms ?? 5000) / 1000, rate: settings.frame_rate ?? 25,
      creative: slides?.find(slide => slide.id === settings.slide_id)?.id || slides?.[0]?.id || '',
    });
  }

  async function repeat() {
    setBusy('loading');
    setError('');
    await submit(url + '/' + encodeURIComponent(previousId) + '/repeat', slideIds ? { slide_ids: slideIds } : {});
  }

  async function submit(target, body) {
    try {
      const response = await fetch(target, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      const receipt = await response.json();
      if (!response.ok) throw new Error();
      if (receipt.status === 'failed') setError(copy[receipt.code] || copy.error);
      onSent?.();
      const refreshed = await readHistory();
      if (refreshed) setHistory(refreshed.items);
    } catch {
      setError(copy.error);
    } finally {
      setBusy('');
    }
  }

  const field = (name, type = 'text', required = false) => <Field label={copy[name]}>
    <input className="field min-w-0" type={type} required={required} step={type === 'number' ? 'any' : undefined}
           value={values[name]} disabled={!!busy} onChange={update(name)} />
  </Field>;

  return <details className="panel mt-2" onToggle={event => {
    if (event.currentTarget.open && history === null && !busy) load();
  }}>
    <summary className="cursor-pointer font-semibold">{heading}</summary>
    {hasDraft && <p className="mt-2 help">{copy.saved}</p>}
    {!!previous.length && <div className="mt-3 space-y-2 border-b pb-3">
      <Field label={copy.repeatTitle}>
        <select className="field w-full" value={previousId} disabled={!!busy}
          onChange={event => setPreviousId(event.target.value)}>
          <option value="">{copy.repeatChoose}</option>
          {previous.map(item => <option value={item.receipt.request_id} key={item.receipt.request_id}>
            {copy[item.destination] + ' · ' + (item.target?.uri || item.receipt.result?.uri)}
          </option>)}
        </select>
      </Field>
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={!!busy || !previousItem?.settings?.project}
          onClick={loadDestination}>{copy.reuse}</button>
        <button type="button" className="btn btn-sm min-h-11 sm:min-h-0" disabled={!!busy || !previousId}
          onClick={repeat}>{copy.repeat}</button>
      </div>
      {savedSettings && <p className="help" role="status">{copy.reused}</p>}
    </div>}
    <form className="mt-3 space-y-3" aria-label={heading} onSubmit={send}>
      <Field label={copy.destination}>
        <select className="field w-full" value={values.destination} disabled={!!busy} onChange={update('destination')}>
          {['archive', 'campaign', 'production'].map(item => <option value={item} key={item}>{copy[item]}</option>)}
        </select>
      </Field>
      {field('project', 'text', true)}
      {field('projectRevision', 'text', true)}
      {values.destination === 'archive' && <>
        {field('dossier', 'text', true)}
        {field('dossierRevision', 'text', true)}
        <details onToggle={event => setDossierSearchOpen(event.currentTarget.open)}>
          <summary className="cursor-pointer font-semibold">{copy.findDossier}</summary>
          {dossierSearchOpen && <Suspense fallback={<p className="help" role="status">{copy.dossierLoading}</p>}>
            <ArchiveDossierSearch lang={lang} busy={busy} onBusy={setBusy} onChoose={useDossier} />
          </Suspense>}
        </details>
        <details onToggle={event => setDossierFormOpen(event.currentTarget.open)}>
          <summary className="cursor-pointer font-semibold">{copy.newDossier}</summary>
          {dossierFormOpen && <Suspense fallback={<p className="help" role="status">{copy.dossierLoading}</p>}>
            <ArchiveDossier deckUrl={deckUrl} lang={lang} busy={busy} onBusy={setBusy} onCreated={useDossier} />
          </Suspense>}
        </details>
      </>}
      {values.destination === 'campaign' && <>
        {slides?.length > 1 && <Field label={copy.creative}>
          <select className="field w-full" value={values.creative} disabled={!!busy} onChange={update('creative')}>
            {slides.map(slide => <option value={slide.id} key={slide.id}>{slide.position}. {slide.title}</option>)}
          </select>
        </Field>}
        {field('channel', 'text', true)}
        {field('caption')}
      </>}
      {values.destination === 'production' && <div className="grid gap-3 sm:grid-cols-2">
        {field('duration', 'number', true)}
        {field('rate', 'number', true)}
      </div>}
      {style && <FamilyLinks className="help [overflow-wrap:anywhere]" lang={lang}>{copy.style + ' · ' + style.uri}</FamilyLinks>}
      <button type="submit" className="btn btn-primary min-h-11 sm:min-h-0" disabled={!!busy}>{copy.action}</button>
    </form>
    {busy && copy[busy] && <p className="help mt-2" role="status">{copy[busy]}</p>}
    {error && <p className="help mt-2" role="alert">{error}</p>}
    {receipts?.length === 0 && <p className="help mt-2">{copy.empty}</p>}
    {!!receipts?.length && <ul className="mt-3 space-y-2">
      {receipts.map(item => {
        const { receipt, destination } = item;
        const result = receipt.result;
        const address = result?.uri + (result?.locator ? '#' + encodeURIComponent(result.locator) : '');
        return <li key={receipt.request_id} className="space-y-1">
          <p className="help">{copy[destination]} · {copy[receipt.status]}
            {item.slide_ids && (' · ' + copy.selection + ' ' + item.slide_ids.length)}
          </p>
          {item.comparison && <p className="help [overflow-wrap:anywhere]">{item.comparison.title}</p>}
          {result?.uri && <FamilyLinks className="[overflow-wrap:anywhere]" lang={lang}>{address}</FamilyLinks>}
          {!!item.sent_previews?.length && <ul className="space-y-1">
            {item.sent_previews.map(preview => <li key={preview.url} className="[overflow-wrap:anywhere]">
              <a className="btn btn-sm min-h-11 max-w-full sm:min-h-0" href={preview.url + '&lang=' + lang} target="_blank" rel="noreferrer">
                {copy.openSent}{preview.title && ' · ' + preview.title}
              </a>
            </li>)}
          </ul>}
          {(receipt.status === 'pending' || receipt.retryable) && (
            <button type="button" className="btn btn-sm" disabled={!!busy} onClick={() => send(null, item)}>{copy.retry}</button>
          )}
        </li>;
      })}
    </ul>}
  </details>;
}
