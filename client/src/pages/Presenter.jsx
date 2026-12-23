import React,{useEffect,useRef,useState} from 'react';
import {ArrowLeft,ChevronLeft,ChevronRight,ExternalLink,Pause,Play,RotateCcw,MonitorOff,VolumeX,Volume2,Save,Smartphone} from 'lucide-react';
import {api} from '../api.js';
import {useApp} from '../App.jsx';
import FamilyLinks from '../components/FamilyLinks.jsx';
import './presenter.css';
import PhoneRemote from '../components/PhoneRemote.jsx';
import {DrawTools,PanelButtons,Questions,SlideGrid} from '../components/PresenterTools.jsx';

const time=(seconds)=>{const s=Math.max(0,Math.floor(Math.abs(seconds)));return `${seconds<0?'-':''}${String(Math.floor(s/60)).padStart(2,'0')}:${String(s%60).padStart(2,'0')}`};
export default function Presenter({deckId,query}){
 const {t,lang,notify}=useApp();const [phone,setPhone]=useState(query?.get('panel')==='phone');const [room,setRoom]=useState(null),[notes,setNotes]=useState([]),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 const [panel,setPanel]=useState(''),[asks,setAsks]=useState([]),frame=useRef(null);
 useEffect(()=>{let active=true;api.talk(deckId).then(r=>{if(active)setAsks(r.questions||[])},()=>{});return()=>{active=false}},[deckId]);
 const [mediaIndex,setMediaIndex]=useState(0),[seek,setSeek]=useState(''),[volume,setVolume]=useState(1);
 useEffect(()=>{setMediaIndex(0);setSeek('')},[room?.slide_index]);
 useEffect(()=>{
   let active=true,timer;
   const init=async()=>{try{let r=await api.liveStart(deckId,{}),speaker;
     // the slides changed since that session began: go on from the same place with the new ones
     try{speaker=await api.liveSpeaker(deckId,r.session_id)}catch(e){if(e.status!==409)throw e;r=await api.liveStart(deckId,{restart:true,keep:true});speaker=await api.liveSpeaker(deckId,r.session_id)}
     if(!active)return;setRoom(r);setNotes(speaker.slides);setError('');
     timer=setInterval(async()=>{try{const state=await api.liveState(deckId,r.session_id);if(active){setRoom(prev=>({...prev,...state}));setError('');}}catch(e){if(active)setError(e.message)}},1000);
   }catch(e){if(active)setError(e.message)}};init();return()=>{active=false;clearInterval(timer)};
 },[deckId]);
 const command=async(action,extra={})=>{if(!room||busy)return;setBusy(true);try{
   const state=await api.liveControl(deckId,room.session_id,{action,...extra});setRoom(prev=>({...prev,...state}));setError('');
 }catch(e){setError(e.message)}finally{setBusy(false)}};
 const restart=async()=>{setBusy(true);try{const r=await api.liveStart(deckId,{restart:true,target_seconds:room?.target_seconds||900,main_slide_count:room?.main_slide_count});
   const speaker=await api.liveSpeaker(deckId,r.session_id);setNotes(speaker.slides);setRoom(r);setError('');
   // A fresh route mounts a new poller and audience frame for the replacement session.
   window.location.reload();
 }catch(e){setError(e.message);setBusy(false)}};
 const saveRun=async()=>{setBusy(true);try{await api.rehearsalRunSave(deckId,{});setError('');notify(t('live_saved_run'))}catch(e){setError(e.message)}finally{setBusy(false)}};
 const current=room?.slides[room.slide_index],next=room?.slides[room.slide_index+1];
 const mediaCommand=async(action,value)=>{setBusy(true);try{await api.mediaControl(deckId,{action,media_index:mediaIndex,...(value==null?{}:{value})});setError('')}catch(e){setError(e.message)}finally{setBusy(false)}};
 const button=(Icon,label,action,extra={})=><button type="button" className="btn btn-icon" title={label} aria-label={label} disabled={busy||!room} onClick={()=>command(action,extra)}><Icon size={20}/></button>;
 return <main className="presenter" id="main" tabIndex={-1}>
   <header className="presenter-toolbar"><a className="btn btn-icon" href={`#/deck/${deckId}/slides`} title={t('back')} aria-label={t('back')}><ArrowLeft size={20}/></a><h1>{t('presenter_console')}</h1>
     {room&&<a className="btn" href={room.audience_path} target="_blank" rel="noreferrer"><ExternalLink size={16}/>{t('audience')}</a>}
     {room&&<button type="button" className={`btn ${phone?'btn-active':''}`} aria-pressed={phone} onClick={()=>setPhone(v=>!v)}><Smartphone size={16}/>{lang==='en'?'Phone':'Móvil'}</button>}
     <button className="btn btn-icon" type="button" title={t('restart_session')} aria-label={t('restart_session')} disabled={busy} onClick={restart}><RotateCcw size={18}/></button>
   </header>
   {error&&<p role="alert" className="presenter-error">{error}</p>}
   {!room&&!error&&<p role="status">{t('loading')}</p>}
   {room&&<>
    {phone&&<PhoneRemote deckId={deckId} onClose={()=>setPhone(false)}/>}
    <div className="presenter-controls"><div className="flex flex-wrap items-center gap-2">{button(ChevronLeft,t('previous'),'previous')}
      <select className="field presenter-jump" aria-label={t('slide_title')} value={room.slide_index} disabled={busy} onChange={e=>command('goto',{slide_index:Number(e.target.value)})}>
        {room.slides.map((s,i)=><option key={s.id} value={i}>{i+1}. {s.title}{i>=room.main_slide_count?` (${t('support_slides')})`:''}</option>)}
      </select>{button(ChevronRight,t('next'),'next')}
      <span className="num presenter-stage">{room.fragment_index+1}/{current.steps}</span>
      {room.short?.length>0&&<button type="button" className={`btn ${room.route==='short'?'btn-active':''}`} aria-pressed={room.route==='short'} disabled={busy} onClick={()=>command('route',{route:room.route==='short'?'full':'short'})}>{lang==='en'?'Short version':'Versión corta'}</button>}
      <PanelButtons open={panel} setOpen={setPanel} asks={asks.length}/>
      <button type="button" className={`btn btn-icon ${room.blackout?'btn-active':''}`} title={t('blackout')} aria-label={t('blackout')} aria-pressed={room.blackout} disabled={busy} onClick={()=>command('blackout',{blackout:!room.blackout})}><MonitorOff size={20}/></button>
    </div><div className="presenter-clock"><output className={room.remaining_seconds<0?'overtime':''} aria-label={t('remaining')}>{time(room.remaining_seconds)}</output>
      <span className="num">{time(room.elapsed_seconds)}</span>
      <span className="num presenter-stage">{t('live_slide_time')}: {time(room.current_slide_seconds||0)}</span>{button(room.running?Pause:Play,t(room.running?'pause_timer':'start_timer'),room.running?'pause':'resume')}{button(RotateCcw,t('reset_timer'),'reset')}
      <button type="button" className="btn" disabled={busy||!room||room.elapsed_seconds<1} onClick={saveRun}><Save size={16}/>{t('live_save_run')}</button>
      <label>{t('target_minutes')}<input className="field" type="number" min="0.5" max="240" step="0.5" defaultValue={room.target_seconds/60} onBlur={e=>{const v=Number(e.target.value);if(v>=.5&&v<=240)command('target',{target_seconds:Math.round(v*60)})}}/></label>
      <label>{t('main_slides')}<input className="field" type="number" min="1" max={room.slides.length} defaultValue={room.main_slide_count} onBlur={e=>{const v=Number(e.target.value);if(Number.isInteger(v)&&v>=1&&v<=room.slides.length)command('main',{main_slide_count:v})}}/></label>
    </div></div>
    {current.media?.length>0&&<div className="flex flex-wrap items-center gap-2 py-2">
     <select className="field" style={{width:180}} aria-label={t('media_index')} value={mediaIndex} disabled={busy} onChange={e=>setMediaIndex(Number(e.target.value))}>{current.media.map((m,i)=><option key={i} value={i}>{m.caption||`${t('block_'+m.type)} ${i+1}`}</option>)}</select>
     {[[Play,'play','media_play'],[Pause,'pause','media_pause'],[VolumeX,'mute','media_muted',1],[Volume2,'mute','media_volume',0]].map(([Icon,action,label,value])=><button type="button" key={label} className="btn btn-icon" disabled={busy} title={t(label)} aria-label={t(label)} onClick={()=>mediaCommand(action,value)}><Icon size={18}/></button>)}
     <label className="flex items-center gap-2"><Volume2 size={16}/><span className="sr-only-live">{t('media_volume')}</span><input type="range" min="0" max="1" step=".01" value={volume} disabled={busy} onChange={e=>setVolume(Number(e.target.value))} onPointerUp={()=>mediaCommand('volume',volume)} onKeyUp={()=>mediaCommand('volume',volume)}/></label>
     <input type="number" className="field" style={{width:100}} min="0" value={seek} disabled={busy} aria-label={t('media_seek')} placeholder="s" onChange={e=>setSeek(e.target.value)} onBlur={()=>{if(seek!=='')mediaCommand('seek',Number(seek))}}/>
    </div>}
    {panel==='all'&&<SlideGrid deckId={deckId} room={room} notes={notes} onClose={()=>setPanel('')} onGo={i=>{command('goto',{slide_index:i});setPanel('')}}/>}
    {panel==='ask'&&<Questions deckId={deckId} room={room} items={asks} disabled={busy} command={command} onClose={()=>setPanel('')}/>}
    <div className="presenter-workspace"><section className="presenter-current" aria-label={t('current_slide')}>
       <iframe ref={frame} key={room.session_id} src={room.audience_path+'?monitor=true'} title={t('current_slide')} allow="fullscreen"/>
       <DrawTools frame={frame} inked={(room.ink?.[current.id]||[]).length>0} disabled={busy} command={command}/>
       <h2>{current.title}</h2>
    </section><aside className="presenter-notes"><h2>{t('notes')}</h2><FamilyLinks className="presenter-note-text" tabIndex={0}>{notes.find(n=>n.id===current.id)?.notes||t('notes_empty')}</FamilyLinks>
       <h2>{t('next_slide')}</h2>{next?<iframe src={api.slidePreviewUrl(deckId,next.id,next.revision)} title={t('next_slide')}/>:<p>{t('end_presentation')}</p>}
    </aside></div>
   </>}
 </main>;
}
