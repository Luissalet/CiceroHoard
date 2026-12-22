import React from "react";
import { api } from "../../api.js";
import { useApp } from "../../App.jsx";
import { useDeck } from "../../components/deckContext.js";
import { Empty, Section, useAsync } from "../../components/ui.jsx";
import { EXPORT_FORMATS, approvedCount, clock, formatBytes } from "../../format.js";
import TransitionEditor from './TransitionEditor.jsx';
import ChromeEditor from './ChromeEditor.jsx';
import Motion from "./Motion.jsx";
import PdfHandout from "./PdfHandout.jsx";
import PdfBooklet from "./PdfBooklet.jsx";
import ArchiveTextButton from "./ArchiveTextButton.jsx";
import TakeAway from "./TakeAway.jsx";

export default function Export() {
  const { t, notify, lang } = useApp();
  const { deckId, deck, run, busy } = useDeck();
  const list = useAsync(() => api.exports(deckId), [deckId]);
  const items = (Array.isArray(list.data) ? list.data : list.data?.items || []).slice().sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));
  const slides = deck.slides || [];
  const pending = slides.length - approvedCount(deck);
  const create = async (format) => {
    const res = await run(t("busy_export", { format: t(`format_${format}`) }), async () => {
      const out = await api.exportCreate(deckId, format);
      return out.export || out;
    });
    if (res) { notify(t("export_done", { name: res.filename })); list.reload(); }
  };

  return (
    <div className="dos">
      <div className="min-w-0">
      <TakeAway key={`take-${deckId}`} onExported={list.reload} />
      <Section title={t("export_title")}>
        {deck.template && <p className="help mb-3">{t("template_export_help", { name: deck.template.name })}</p>}
        {slides.length === 0 && <p className="help mb-2">{t("export_no_slides")}</p>}
        {slides.length > 0 && pending > 0 && <p className="help mb-2">{t("export_pending", { n: pending })}</p>}
        {slides.length > 0 && <p className="help mb-2">{t("export_review_hint")} <a href={`#/deck/${deckId}/review`}>{t("tab_review")}</a></p>}
        <ul className="salidas">
          {EXPORT_FORMATS.map((f, i) => (
            <li key={f}>
              <div><b className="font-medium">{t(`format_${f}`)}</b><p className="help">{t(`export_${f}_help`)}</p></div>
              <button type="button" className={i ? "btn" : "btn btn-primary"} disabled={!!busy || slides.length === 0} onClick={() => create(f)}>{t(`export_${f}`)}</button>
            </li>
          ))}
        </ul>
        <PdfHandout key={deckId} onExported={list.reload} />
        <PdfBooklet key={`booklet-${deckId}`} onExported={list.reload} />
        <ArchiveTextButton disabled={!slides.length} />
      </Section>
      <Section title={t("exports_previous")}>
        {list.error && <p className="help">{list.error.message}</p>}
        {!list.error && !list.loading && items.length === 0 && <p className="help">{t("exports_empty")}</p>}
        {items.length > 0 && (
          <div className="overflow-x-auto">
            <table className="grid">
              <thead>
                <tr>
                  <th scope="col">{t("export_file")}</th>
                  <th scope="col">{t("export_format")}</th>
                  <th scope="col">{t("export_size")}</th>
                  <th scope="col">{t("export_date")}</th>
                  <th scope="col">SHA-256</th>
                </tr>
              </thead>
              <tbody>
                {items.map((x) => (
                  <tr key={x.id}>
                    <td><a href={x.url || api.exportUrl(x.id)} download={x.filename}>{x.filename}</a></td>
                    <td><span className="chip">{String(x.format).toUpperCase()}</span></td>
                    <td className="num">{formatBytes(x.bytes, lang)}</td>
                    <td className="num">{clock(x.created_at, lang)}</td>
                    <td className="mono" title={x.sha256}>{(x.sha256 || "").slice(0, 12)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>
      </div>
      <div className="al-lado min-w-0">
        <ChromeEditor/>
        <TransitionEditor/>
        <Motion />
      </div>
    </div>
  );
}
