// Thin fetch wrapper: JSON in/out, `{ error }` bodies become exceptions (with `code` when the server sends one).
// Every call maps to a REST route that runs the same code as the MCP tool of the same name.
async function request(method, path, { params, body, form } = {}) {
  const url = new URL(path, window.location.origin);
  for (const [key, value] of Object.entries(params || {})) {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, value);
  }
  const init = { method };
  const family = url.pathname.startsWith("/api/family/") ? { "X-Hoard-Request": "1" } : {};
  init.headers = family;
  if (form) {
    init.body = form; // multipart: the browser sets the boundary
  } else if (body !== undefined) {
    init.headers = { ...family, "Content-Type": "application/json" };
    init.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(url, init);
  } catch {
    const error = new Error("network");
    error.code = "network";
    throw error;
  }
  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { error: text };
  }
  if (!response.ok) {
    const detail = data && (data.error || (typeof data.detail === "string" ? data.detail : null));
    const error = new Error(detail || `Error ${response.status}`);
    error.status = response.status;
    error.code = data && data.code;
    throw error;
  }
  return data;
}

const e = encodeURIComponent;
const deckBase = (id) => `/api/decks/${e(id)}`;
const slideBase = (id, sid) => `${deckBase(id)}/slides/${e(sid)}`;

export const api = {
  design:(id,body)=>request('POST',`${deckBase(id)}/design`,{body}),
  benchmark:(id,body)=>request('POST',`${deckBase(id)}/benchmarks`,{body}),
  modelImport:(id,body)=>request('POST',`${deckBase(id)}/models`,{body}),
  modelUpload:(id,file)=>{const form=new FormData();form.append('file',file);return request('POST',`${deckBase(id)}/models/upload`,{form});},
  visualLab: (id,body)=>request('POST',`/api/decks/${id}/visual-lab`,{body}),
  poll: (id,body)=>request('POST',`/api/decks/${id}/polls`,{body}),
  connector: (id,body)=>request('POST',`/api/decks/${id}/connectors`,{body}),
  collaborate: (id,slide,body)=>request('POST',`/api/decks/${id}/slides/${slide}/collaboration`,{body}),
  health: () => request("GET", "/api/health"),
  transitions: id => request('GET',`${deckBase(id)}/transitions`),
  transitionsSet: (id,body) => request('PUT',`${deckBase(id)}/transitions`,{body}),
  transitionsReset: id => request('DELETE',`${deckBase(id)}/transitions`),
  chrome: id => request('GET',`${deckBase(id)}/chrome`),
  chromeSet: (id,body) => request('PUT',`${deckBase(id)}/chrome`,{body}),
  chromeReset: id => request('DELETE',`${deckBase(id)}/chrome`),
  animations: id => request('GET',`${deckBase(id)}/animations`),
  animationsSet: (id,body) => request('PUT',`${deckBase(id)}/animations`,{body}),
  animationCatalogue: () => request('GET','/api/animations/catalogue'),
  media: id => request('GET',`${deckBase(id)}/media`),
  mediaImport: (id,body) => request('POST',`${deckBase(id)}/media`,{body}),
  mediaUpload: (id,file) => {const form=new FormData();form.append('file',file);return request('POST',`${deckBase(id)}/media`,{form})},
  mediaControl: (id,body) => request('POST',`${deckBase(id)}/live/media`,{body}),
  dataLinks: id => request('GET',`${deckBase(id)}/data-links`),
  dataLink: (id,body) => request('POST',`${deckBase(id)}/data-links`,{body}),
  dataLinkControl: (id,body) => request('POST',`${deckBase(id)}/data-links/control`,{body}),
  dataStatus: id => request('GET',`${deckBase(id)}/data-status`),
  dataRenew: (id,body={}) => request('POST',`${deckBase(id)}/data-renew`,{body}),
  dataTexts: (id,body={}) => request('POST',`${deckBase(id)}/data-texts`,{body}),
  dataBind: (id,body) => request('POST',`${deckBase(id)}/data-links/bind`,{body}),
  liveStart:(id,body)=>request('POST',`${deckBase(id)}/live`,{body}),
  rehearsal:(id,body)=>request('POST',`${deckBase(id)}/rehearsal`,{body}),
  rehearsalRuns:(id,params)=>request('GET',`${deckBase(id)}/rehearsal/runs`,{params}),
  rehearsalRunSave:(id,body)=>request('POST',`${deckBase(id)}/rehearsal/runs`,{body:body||{}}),
  rehearsalRunDelete:(id,run)=>request('DELETE',`${deckBase(id)}/rehearsal/runs/${e(run)}`),
  importPptx:(file,fields)=>{const form=new FormData();form.append('file',file);for(const [key,value] of Object.entries(fields||{}))if(value)form.append(key,value);return request('POST','/api/import/pptx',{form})},
  liveState:(id,session)=>request('GET',`${deckBase(id)}/live/${e(session)}/state`),
  liveSpeaker:(id,session)=>request('GET',`${deckBase(id)}/live/${e(session)}/speaker`),
  talk:id=>request('GET',`${deckBase(id)}/talk`),
  short:id=>request('GET',`${deckBase(id)}/short`),
  shortSet:(id,body)=>request('POST',`${deckBase(id)}/short`,{body}),
  preflight:(id,run)=>request('POST',`${deckBase(id)}/preflight`,{body:{run}}),
  packageMake:(id,spare)=>request('POST',`${deckBase(id)}/package`,{body:{spare}}),
  versions:(id,minutes)=>request('GET',`${deckBase(id)}/versions`,{params:minutes==null?{}:{minutes}}),
  versionCreate:(id,body)=>request('POST',`${deckBase(id)}/versions`,{body}),
  versionUpdate:(id,body)=>request('POST',`${deckBase(id)}/versions/update`,{body}),
  phone:id=>request('GET',`${deckBase(id)}/phone`),
  phoneOpen:(id,address)=>request('POST',`${deckBase(id)}/phone`,{body:{address:address||''}}),
  phoneClose:id=>request('DELETE',`${deckBase(id)}/phone`),
  slide:(id,sid)=>request('GET',`${deckBase(id)}/slides/${e(sid)}`),
  proposals:uri=>request('GET','/api/family/proposals',{params:{uri}}),
  proposal:pid=>request('GET',`/api/family/proposals/${e(pid)}`),
  proposalAct:(pid,verb,body)=>request('POST',`/api/family/proposals/${e(pid)}/${verb}`,{body}),
  slideProposalUrl:(id,sid,proposal,seen)=>`${deckBase(id)}/slides/${e(sid)}/preview.html?proposal=${e(proposal)}&v=${e(seen)}`,
  embedThings:q=>request('GET','/api/family/hub/api/things',{params:{q,limit:24}}),
  embedLook:(uri,host)=>request('GET','/api/family/hub/api/embeds/take',{params:{uri,host}}),
  embedMake:body=>request('POST','/api/family/embeds',{body}),
  embedCheck:body=>request('POST','/api/family/embeds/check',{body}),
  slideEmbed:(id,sid,body)=>request('POST',`${deckBase(id)}/slides/${e(sid)}/embeds`,{body}),
  liveControl:(id,session,body)=>request('POST',`${deckBase(id)}/live/${e(session)}/control`,{body}),
  datasetImport:(id,body)=>request('POST',`${deckBase(id)}/datasets`,{body}),
  datasetUpload:(id,file,options)=>{const form=new FormData();form.append('file',file);for(const [key,value] of Object.entries(options))if(value!==''&&value!=null)form.append(key,value);return request('POST',`${deckBase(id)}/datasets`,{form})},
  dataset:(id,source,offset=0)=>request('GET',`${deckBase(id)}/datasets/${e(source)}${offset?`?offset=${offset}`:''}`),
  datasetTransform:(id,source,body)=>request('POST',`${deckBase(id)}/datasets/${e(source)}/transform`,{body}),
  datasetVisual:(id,source,body)=>request('POST',`${deckBase(id)}/datasets/${e(source)}/visual`,{body}),

  decks: () => request("GET", "/api/decks"),
  deckCreate: (body) => request("POST", "/api/decks", { body }),
  deck: (id) => request("GET", deckBase(id)),
  deckUpdate: (id, body) => request("PATCH", deckBase(id), { body }),
  deckDelete: (id) => request("DELETE", deckBase(id), { params: { confirm: "true" } }),

  sourceAddText: (id, body) => request("POST", `${deckBase(id)}/sources`, { body }),
  sourceAddFile: (id, file) => {
    const form = new FormData();
    form.append("file", file);
    return request("POST", `${deckBase(id)}/sources`, { form });
  },
  source: (id, sid, params) => request("GET", `${deckBase(id)}/sources/${e(sid)}`, { params }),
  sourceDeck: (sid) => request("GET", `/api/sources/${e(sid)}/deck`),
  slideDeck: (sid) => request("GET", `/api/slides/${e(sid)}/deck`),
  sourceDelete: (id, sid) => request("DELETE", `${deckBase(id)}/sources/${e(sid)}`),

  outlineGenerate: (id) => request("POST", `${deckBase(id)}/outline/generate`),
  outlineSave: (id, items) => request("PUT", `${deckBase(id)}/outline`, { body: { items } }),

  slidesGenerate: (id, onlyMissing) => request("POST", `${deckBase(id)}/slides/generate`, { body: { only_missing: !!onlyMissing } }),
  slideAdd: (id, body) => request("POST", `${deckBase(id)}/slides`, { body }),
  slideUpdate: (id, sid, body) => request("PATCH", slideBase(id, sid), { body }),
  slideVariants: (id,sid) => request('GET',`${slideBase(id,sid)}/variants`),
  slideDelete: (id, sid) => request("DELETE", slideBase(id, sid)),
  slidesReorder: (id, order) => request("POST", `${deckBase(id)}/slides/reorder`, { body: { order } }),
  slideRegenerate: (id, sid, feedback) => request("POST", `${slideBase(id, sid)}/regenerate`, { body: { feedback } }),
  slideApprove: (id, sid) => request("POST", `${slideBase(id, sid)}/approve`),
  slideUnapprove: (id, sid) => request("POST", `${slideBase(id, sid)}/unapprove`),
  slideRevisions: (id, sid) => request("GET", `${slideBase(id, sid)}/revisions`),
  slideRevert: (id, sid, revision) => request("POST", `${slideBase(id, sid)}/revert`, { body: { revision } }),
  slideImage: (id, sid, prompt) => request("POST", `${slideBase(id, sid)}/image`, { body: prompt ? { prompt } : {} }),

  assetUpload: (id, file) => {
    const form = new FormData();
    form.append("file", file);
    return request("POST", `${deckBase(id)}/assets`, { form });
  },
  assetUrl: (assetId) => `/api/assets/${e(assetId)}`,
  figureSource: assetId => request('GET', `/api/assets/${e(assetId)}/source`),
  figureDownload: assetId => `/api/assets/${e(assetId)}/source?download=true`,

  themes: () => request("GET", "/api/themes"),
  templateUpload: (id, file) => {
    const form = new FormData();
    form.append("file", file);
    return request("POST", `${deckBase(id)}/template`, { form });
  },
  templateClear: (id) => request("POST", `${deckBase(id)}/template`, { body: { clear: true } }),
  designSystems: () => request("GET", "/api/themes/design-systems"),
  themeDelete: (id) => request("DELETE", `/api/themes/${encodeURIComponent(id)}`),
  themeFromTokens: (tokens_id, mode) => request("POST", "/api/themes/from-tokens", { body: { tokens_id, mode } }),
  designPresets: (params) => request("GET", "/api/themes/presets", { params }),
  pickPresets: (deck_id, n = 3) => request("POST", "/api/themes/presets/pick", { body: { deck_id, n } }),
  themeFromPreset: (preset, mode) => request("POST", "/api/themes/from-preset", { body: { preset, mode } }),
  designAudit: (id, lang) => request("GET", `${deckBase(id)}/design-audit${lang ? `?lang=${encodeURIComponent(lang)}` : ""}`),
  designAuditRun: (id, prepare, lang) => request("POST", `${deckBase(id)}/design-audit`, { body: { prepare: !!prepare, lang } }),
  vitruviusStart: () => request("POST", "/api/design/vitruvius/start"),
  check: (id) => request("GET", `${deckBase(id)}/check`),
  titles: (id) => request("GET", `${deckBase(id)}/titles`),
  titlesPropose: (id, body = {}) => request("POST", `${deckBase(id)}/titles/propose`, { body }),
  titlesApply: (id, body = {}) => request("POST", `${deckBase(id)}/titles/apply`, { body }),
  titlesRestore: (id, body = {}) => request("POST", `${deckBase(id)}/titles/restore`, { body }),
  titlesMode: (id, body) => request("POST", `${deckBase(id)}/titles/mode`, { body }),
  visualReview: (id, fix) => request("POST", `${deckBase(id)}/visual-review`, { body: { fix: !!fix } }),

  animationsReset: (id) => request("DELETE", `${deckBase(id)}/animations`),
  animationsPreview: (id) => request("GET", `${deckBase(id)}/animations/preview`),

  exportCreate: (id, format) => request("POST", `${deckBase(id)}/export`, { body: { format } }),
  exports: (id) => request("GET", `${deckBase(id)}/exports`),
  exportUrl: (exportId) => `/api/exports/${e(exportId)}/file`,

  deckPreviewUrl: (id, theme, stamp) => `${deckBase(id)}/preview.html?th=${e(theme || "")}&v=${e(stamp || "")}`,
  slidePreviewUrl: (id, sid, revision, theme) => `${slideBase(id, sid)}/preview.html?v=${e(revision ?? 0)}&th=${e(theme || "")}`,

  settings: () => request("GET", "/api/settings"),
  settingsUpdate: (body) => request("PATCH", "/api/settings", { body }),
};
