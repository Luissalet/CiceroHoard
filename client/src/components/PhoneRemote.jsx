import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { Section } from "./ui.jsx";

// The phone as the remote of the talk: while it is on, a second port serves that one talk to the local network.
const WORDS = {
  es: { title: "Mando en el móvil", opening: "Abriendo…", waiting: "Esperando al móvil", on: "Móvil conectado", same: "El móvil tiene que estar en la misma red que este ordenador. Si no abre, permite Python en el cortafuegos.", off: "Apagar", other: "Otra dirección", fail: "No se ha podido abrir el mando: {error}", hide: "Ocultar" },
  en: { title: "Remote on the phone", opening: "Opening…", waiting: "Waiting for the phone", on: "Phone connected", same: "The phone must be on the same network as this computer. If it does not open, allow Python in the firewall.", off: "Turn off", other: "Another address", fail: "The remote could not be opened: {error}", hide: "Hide" },
};

export default function PhoneRemote({ deckId, onClose }) {
  const { lang } = useApp();
  const w = WORDS[lang] || WORDS.es;
  const [phone, setPhone] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let alive = true;
    const failed = (e) => alive && setError(e.message);
    api.phoneOpen(deckId).then((view) => alive && setPhone(view), failed);
    const timer = setInterval(() => api.phone(deckId).then((view) => alive && view.on && setPhone(view), () => {}), 2000);
    return () => { alive = false; clearInterval(timer); };
  }, [deckId]);
  const turnOff = () => api.phoneClose(deckId).then(onClose, (e) => setError(e.message));
  return (
    <div className="my-2">
      <Section title={w.title} right={<span className="flex gap-2"><button type="button" className="btn btn-sm" onClick={onClose}>{w.hide}</button><button type="button" className="btn btn-sm" onClick={turnOff}>{w.off}</button></span>}>
        {error && <p role="alert" className="help" style={{ color: "var(--danger)" }}>{w.fail.replace("{error}", error)}</p>}
        {!phone && !error && <p className="help" role="status">{w.opening}</p>}
        {phone && <div className="flex flex-wrap items-start gap-4">
          <div className="phone-qr" dangerouslySetInnerHTML={{ __html: phone.qr }} />
          <div className="min-w-0 space-y-2">
            <p className="mono">{phone.url}</p>
            <p role="status"><span className={phone.seen ? "chip chip-ok" : "chip"}>{phone.seen ? w.on : w.waiting}</span></p>
            {!phone.seen && <p className="help">{w.same}</p>}
            {phone.addresses.length > 1 && <label className="block"><span className="label">{w.other}</span>
              <select className="field" value={phone.address} onChange={(e) => api.phoneOpen(deckId, e.target.value).then(setPhone, (x) => setError(x.message))}>
                {phone.addresses.map((a) => <option key={a} value={a}>{a}</option>)}
              </select></label>}
          </div>
        </div>}
      </Section>
    </div>
  );
}
