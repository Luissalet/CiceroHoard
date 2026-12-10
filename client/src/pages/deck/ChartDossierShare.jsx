import React, { useState } from 'react';
import FamilyLinks from '../../components/FamilyLinks.jsx';
import ArchiveDossierSearch from './ArchiveDossierSearch.jsx';

const labels = {
  es: { title: 'Enviar cambios a un expediente', send: 'Enviar comparación', sending: 'Enviando comparación…',
    done: 'Comparación guardada en el expediente.', error: 'No se ha podido enviar la comparación.' },
  en: { title: 'Send changes to a dossier', send: 'Send comparison', sending: 'Sending comparison…',
    done: 'Comparison saved in the dossier.', error: 'Could not send the comparison.' },
};

export default function ChartDossierShare({ lang, disabled, send }) {
  const copy = labels[lang] || labels.es;
  const [open, setOpen] = useState(false);
  const [dossier, setDossier] = useState(null);
  const [busy, setBusy] = useState('');
  const [status, setStatus] = useState('');
  const [result, setResult] = useState(null);

  function choose(reference) {
    setDossier(reference);
    setResult(null);
    setStatus('');
  }

  async function publish() {
    setBusy('sending');
    setStatus('');
    setResult(null);
    try {
      const receipt = await send(dossier);
      setResult(receipt.result);
      setStatus('done');
    } catch {
      setStatus('error');
    } finally {
      setBusy('');
    }
  }

  const address = result?.locator ? result.uri.split('#')[0] + '#' + encodeURIComponent(result.locator) : result?.uri;
  return <details onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">{copy.title}</summary>
    {open && <div className="space-y-2">
      <ArchiveDossierSearch lang={lang} busy={disabled ? 'comparison' : busy} onBusy={setBusy} onChoose={choose} />
      <button type="button" className="btn btn-primary min-h-11 sm:min-h-0" disabled={disabled || !!busy || !dossier}
        onClick={publish}>{busy === 'sending' ? copy.sending : copy.send}</button>
      {status && <p className="help" role={status === 'error' ? 'alert' : 'status'}>{copy[status]}</p>}
      {address && <FamilyLinks className="help [overflow-wrap:anywhere]" lang={lang}>{address}</FamilyLinks>}
    </div>}
  </details>;
}
