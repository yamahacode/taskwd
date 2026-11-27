import { useEffect,useState } from 'react';
import { Button,Card,Input } from '@uipath/apollo-wind/components/ui';
import { filterActivity } from './insightActivityModel.mjs';

type Event={id:number;actor_name?:string|null;action:string;target_type?:string;target_title?:string;created_at?:string};
type Props={wid:number;csrf:string;onError:(message:string)=>void};

export function ActivityView({wid,csrf,onError}:Props){
 const [rows,setRows]=useState<Event[]>([]);
 const [busy,setBusy]=useState(true);
 const [query,setQuery]=useState('');
 const [reload,setReload]=useState(0);
 useEffect(()=>{
  let live=true;setBusy(true);
  fetch('/api/w/'+wid+'/activity',{credentials:'same-origin',headers:{'X-CSRF-Token':csrf}})
   .then(async response=>{const data=await response.json();if(!response.ok)throw new Error(data.error||'Could not load activity');return data as Event[];})
   .then(data=>{if(live)setRows(data)})
   .catch(error=>{if(live)onError((error as Error).message)})
   .finally(()=>{if(live)setBusy(false)});
  return ()=>{live=false};
 },[wid,csrf,reload,onError]);
 const results=filterActivity(rows,query) as Event[];
 return <div className="wind-studio" data-surface="activity">
  <Card className="wind-surface">
   <div className="wind-section-head"><div><h2>Workspace activity</h2><p>Latest 80 recorded events, restricted to the selected workspace.</p></div>
    <Button size="xs" variant="outline" disabled={busy} onClick={()=>setReload(n=>n+1)}>Refresh</Button></div>
   <label>Search activity<Input value={query} onChange={event=>setQuery(event.target.value)} placeholder="Actor, action or record"/></label>
   {busy&&<p role="status">Loading workspace activity…</p>}
   {!busy&&results.map(event=><div className="wind-register-row" key={event.id}>
    <div><strong>{event.action}</strong><small>{event.target_title||event.target_type||'Workspace'} · {event.actor_name||'System'}</small></div>
    <time>{event.created_at||''}</time>
   </div>)}
   {!busy&&!results.length&&<p className="quiet">No matching activity events.</p>}
  </Card>
 </div>;
}
