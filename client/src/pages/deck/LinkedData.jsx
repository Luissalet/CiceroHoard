import React,{useEffect,useState} from 'react';
import {Link2,RefreshCw,Pause,Play,Unlink,Plus} from 'lucide-react';
import {api} from '../../api.js';
import {useApp} from '../../App.jsx';
import {useDeck} from '../../components/deckContext.js';
import {Field} from '../../components/ui.jsx';
import FamilyLinks from '../../components/FamilyLinks.jsx';
import {CHART_KINDS,clock} from '../../format.js';

function nightingaleAddress(definition) {
  const adapter = definition.adapter;
  if (adapter?.kind !== "nightingale") return "";
  if (adapter.uri) return adapter.uri;
  const type = adapter.chart_id == null ? "dataset" : "chart";
  const id = adapter.chart_id ?? adapter.dataset;
  return `hoard://nightingale/${type}/${encodeURIComponent(id)}`;
}

function linkTitle(item) {
  const definition = item.definition;
  return definition.title || item.source_title || definition.filename || definition.path || definition.url ||
    nightingaleAddress(definition) || item.id;
}

export default function LinkedData({slide,disabled}){
 const {t,lang}=useApp();const {deckId,run,busy,reload}=useDeck();
 const [items,setItems]=useState([]),[location,setLocation]=useState(''),[mode,setMode]=useState('url'),[interval,setIntervalValue]=useState(60),[selected,setSelected]=useState(''),[columns,setColumns]=useState([]),[kind,setKind]=useState('chart'),[chart,setChart]=useState('bar'),[category,setCategory]=useState(''),[values,setValues]=useState([]),[index,setIndex]=useState(0),[extra,setExtra]=useState({}),[error,setError]=useState('');
 const off=disabled||!!busy;const load=()=>api.dataLinks(deckId).then(r=>{setItems(r.items||[]);return r});
 useEffect(()=>{let active=true;const poll=()=>api.dataLinks(deckId).then(r=>{if(active){setItems(r.items||[]);setError('')}}).catch(e=>{if(active)setError(e.message)});poll();const timer=window.setInterval(poll,3000);return()=>{active=false;clearInterval(timer)}},[deckId]);
 const source=items.find(x=>x.id===selected)?.source_id;
 useEffect(()=>{setColumns([]);setValues([]);setExtra({});setCategory('')},[selected,deckId]);
 useEffect(()=>{let active=true;if(source)api.dataset(deckId,source).then(r=>{if(active){const next=r.columns;setColumns(next);setCategory(previous=>next.includes(previous)?previous:next[0]||'');setValues(previous=>previous.filter(column=>next.includes(column)));setExtra(previous=>Object.fromEntries(Object.entries(previous).filter(([,column])=>next.includes(column))))}}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[source,selected,deckId]);
 const nightingaleLabel = lang === "en" ? "Nightingale address" : "Dirección de Nightingale";
 const create = () => run(t("busy_saving"), async () => {
    const intervalSeconds = Number(interval);
    let response;
    try {
      response = mode === "nightingale"
        ? await api.connector(deckId, { kind: mode, uri: location.trim(), interval_s: intervalSeconds })
        : await api.dataLink(deckId, { [mode]: location, interval_s: intervalSeconds });
    } catch (error) {
      if (error.code === "nightingale_address" && lang === "es") {
        throw new Error("Introduce la dirección de un gráfico o conjunto de Nightingale.");
      }
      throw error;
    }
    await load();
    setSelected(response.link_id);
    if (response.error) throw new Error(response.error);
    setLocation("");
    await reload();
    return true;
 });
 const control=(item,action)=>run(t('busy_saving'),async()=>{await api.dataLinkControl(deckId,{link_id:item.id,action});await load();if(!disabled)await reload();return true});
 const bind=()=>run(t('busy_saving'),async()=>{await api.dataBind(deckId,{link_id:selected,slide_id:slide.id,block_index:Number(index),expected_revision:slide.revision,mapping:{kind,chart,category_column:category||null,series_columns:values,...extra}});await load();await reload();return true});
 return <details className="border-t pt-3" style={{borderColor:'var(--line)'}}><summary>{t('linked_data')}</summary><div className="space-y-3 mt-3">
  {error&&<p role="alert">{error}</p>}
  <div className="grid gap-2 sm:grid-cols-3">
    <Field label={t("data_location_kind")}>
      <select className="field min-h-11 sm:min-h-0" value={mode} disabled={off} onChange={e => setMode(e.target.value)}>
        <option value="url">URL</option>
        <option value="path">{t("data_local_file")}</option>
        <option value="nightingale">Nightingale</option>
      </select>
    </Field>
    <Field label={mode === "nightingale" ? nightingaleLabel : t("data_location")}>
      <input className="field min-h-11 sm:min-h-0" value={location} disabled={off}
             placeholder={mode === "nightingale" ? "hoard://nightingale/…" : undefined}
             onChange={e => setLocation(e.target.value)} />
    </Field>
    <Field label={t("data_interval")}>
      <input className="field min-h-11 sm:min-h-0" type="number" min=".01" step="1" value={interval}
             disabled={off} onChange={e => setIntervalValue(e.target.value)} />
    </Field>
  </div>
  <button type="button" className="btn" disabled={off||!location} onClick={create}><Link2 size={16}/>{t('data_link_create')}</button>
  <ul className="space-y-2">{items.map(item=><li key={item.id} className="border-b pb-2" style={{borderColor:'var(--line)'}}><div className="flex flex-wrap items-center gap-2"><span className="min-w-0 break-all text-sm">{linkTitle(item)}</span>{nightingaleAddress(item.definition) &&
     <FamilyLinks className="min-w-0 text-sm [overflow-wrap:anywhere]" lang={lang}>{nightingaleAddress(item.definition)}</FamilyLinks>}<span className={item.error?'chip chip-amber':item.enabled?'chip chip-ok':'chip'}>{t(item.error?'data_link_error':item.enabled?'data_link_active':'data_link_paused')}</span><span className="help num">{clock(item.checked_ts,lang)}</span><span className="help num">{item.interval_s} s</span>
   {[[RefreshCw,'refresh','data_link_refresh'],[item.enabled?Pause:Play,item.enabled?'pause':'resume',item.enabled?'data_link_pause':'data_link_resume'],[Unlink,'unlink','data_link_unlink']].map(([Icon,action,label])=><button key={action} type="button" className="btn btn-icon" disabled={off} title={t(label)} aria-label={t(label)} onClick={()=>control(item,action)}><Icon size={16}/></button>)}</div>{item.error&&<p role="alert" className="help">{item.error}</p>}{item.bindings.filter(b=>b.error).map(b=><p key={b.id} role="alert" className="help">{b.error}</p>)}</li>)}</ul>
  {slide&&<><div className="grid gap-2 sm:grid-cols-2"><Field label={t('dataset')}><select className="field" value={selected} disabled={off} onChange={e=>setSelected(e.target.value)}><option value="">{t('choose_dataset')}</option>{items.map(item=><option key={item.id} value={item.id}>{linkTitle(item)}</option>)}</select></Field><Field label={t('linked_target')}><select className="field" value={index} disabled={off} onChange={e=>setIndex(Number(e.target.value))}>{slide.blocks.map((b,i)=><option key={i} value={i}>{i+1}. {t('block_'+b.type)}</option>)}{slide.blocks.length<8&&<option value={slide.blocks.length}>{t('block_add')}</option>}</select></Field></div>
   {columns.length>0&&<><div className="grid gap-2 sm:grid-cols-3"><Field label={t('visual_type')}><select className="field" value={kind} disabled={off} onChange={e=>setKind(e.target.value)}>{['chart','table','metrics'].map(v=><option key={v} value={v}>{t('block_'+v)}</option>)}</select></Field>{kind==='metrics'&&<Field label={lang==='en'?'Label column':'Columna de la etiqueta'}><select className="field" value={category} disabled={off} onChange={e=>setCategory(e.target.value)}><option value="">{lang==='en'?'First row, one figure per column':'Primera fila, una cifra por columna'}</option>{columns.map(c=><option key={c}>{c}</option>)}</select></Field>}{kind==='chart'&&<><Field label={t('chart_kind')}><select className="field" value={chart} disabled={off} onChange={e=>{setChart(e.target.value);setExtra({})}}>{CHART_KINDS.map(v=><option key={v} value={v}>{t('chart_'+v)}</option>)}</select></Field><Field label={t('chart_category')}><select className="field" value={category} disabled={off} onChange={e=>setCategory(e.target.value)}>{columns.map(c=><option key={c}>{c}</option>)}</select></Field></>}</div>
   <fieldset><legend className="label">{t('data_value_columns')}</legend><div className="flex flex-wrap gap-3">{columns.map(c=><label key={c} className="text-sm flex items-center gap-1"><input type="checkbox" checked={values.includes(c)} disabled={off||(!values.includes(c)&&values.length>=(kind==='table'?10:6))} onChange={e=>setValues(e.target.checked?[...values,c]:values.filter(v=>v!==c))}/>{c}</label>)}</div></fieldset>
   {kind==='chart'&&['scatter','bubble','band'].includes(chart)&&<div className="grid gap-2 sm:grid-cols-2">{['x_column',...(chart==='bubble'?['size_column']:[]),...(chart==='band'?['lower_column','upper_column']:[])].map(key=><Field key={key} label={t('data_'+key)}><select className="field" value={extra[key]||''} disabled={off} onChange={e=>setExtra({...extra,[key]:e.target.value})}><option value="">{t('choose_column')}</option>{columns.map(c=><option key={c}>{c}</option>)}</select></Field>)}</div>}
   <button type="button" className="btn" disabled={off||!values.length} onClick={bind}><Plus size={16}/>{t('linked_bind')}</button></>}
  </>}
 </div></details>;
}
