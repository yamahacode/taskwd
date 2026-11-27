import { useEffect,useState,type FormEvent } from 'react';
import { Card,Button,Input } from '@uipath/apollo-wind/components/ui';
import { parseFieldMapping } from './integrationModel.mjs';

type Props={wid:number;csrf:string;onError:(message:string)=>void};
type Workflow={id:number;name:string;trigger:string};
type Collection={id:number;name:string;fields:{key:string;required:boolean}[];archived_at?:string|null};
type Hook={id:number;name:string;enabled:boolean|number;workflow_id?:number;key?:string};
type Source={id:number;name:string;enabled:boolean|number;kind:string};
async function request<T>(url:string,csrf:string,options:RequestInit={}):Promise<T>{
 const response=await fetch(url,{...options,credentials:'same-origin',headers:{
  ...(options.body?{'Content-Type':'application/json'}:{}),
  ...(options.method&&options.method!=='GET'?{'X-CSRF-Token':csrf}:{}),...options.headers}});
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.error||'Request failed ('+response.status+')');
 return data as T;
}
export function IntegrationControls({wid,csrf,onError}:Props){
 const base='/api/w/'+wid;
 const [workflows,setWorkflows]=useState<Workflow[]>([]);
 const [collections,setCollections]=useState<Collection[]>([]);
 const [incoming,setIncoming]=useState<Hook[]>([]);
 const [outgoing,setOutgoing]=useState<Hook[]>([]);
 const [sources,setSources]=useState<Source[]>([]);
 const [reload,setReload]=useState(0);
 const [busy,setBusy]=useState(false);
 const [notice,setNotice]=useState('');
 const [oneTimeSecret,setOneTimeSecret]=useState<{id:number;secret:string;key?:string}|null>(null);
 const [hookName,setHookName]=useState('');
 const [hookWorkflow,setHookWorkflow]=useState('');
 const [outName,setOutName]=useState('');
 const [outUrl,setOutUrl]=useState('');
 const [outFields,setOutFields]=useState<string[]>([]);
 const [srcName,setSrcName]=useState('');
 const [srcKind,setSrcKind]=useState('json');
 const [srcUrl,setSrcUrl]=useState('');
 const [srcCollection,setSrcCollection]=useState('');
 const [srcMapping,setSrcMapping]=useState('{}');
 const [srcKey,setSrcKey]=useState('');
 const [srcJsonPath,setSrcJsonPath]=useState('');
 useEffect(()=>{
  let live=true;
  Promise.all([
   request<Workflow[]>(base+'/workflows',csrf),
   request<{collections:Collection[]}>(base+'/data-setup',csrf),
   request<Hook[]>(base+'/webhooks',csrf),request<Hook[]>(base+'/outgoing-hooks',csrf),
   request<Source[]>(base+'/integration-sources',csrf)
  ]).then(([w,c,i,o,s])=>{
   if(live){setWorkflows(w);setCollections(c.collections);setIncoming(i);setOutgoing(o);setSources(s)}
  }).catch(error=>{if(live)onError((error as Error).message)});
  return ()=>{live=false};
 },[wid,csrf,base,reload,onError]);
 const perform=async(fn:()=>Promise<void>)=>{
  setBusy(true);setNotice('');onError('');
  try{await fn();setReload(n=>n+1)}catch(error){onError((error as Error).message)}
  finally{setBusy(false)}
 };
 const createIncoming=(event:FormEvent)=>{
  event.preventDefault();
  void perform(async()=>{
   setOneTimeSecret(null);
   const result=await request<{id:number;key:string;secret:string}>(base+'/webhooks',csrf,{
    method:'POST',body:JSON.stringify({name:hookName,workflow_id:Number(hookWorkflow)})});
   setOneTimeSecret(result);setHookName('');setHookWorkflow('');
   setNotice('Incoming webhook created. Save the secret securely now; it is shown only once.');
  });
 };
 const createOutgoing=(event:FormEvent)=>{
  event.preventDefault();
  void perform(async()=>{
   setOneTimeSecret(null);
   const result=await request<{id:number;secret:string}>(base+'/outgoing-hooks',csrf,{
    method:'POST',body:JSON.stringify({name:outName,url:outUrl,fields:outFields})});
   setOneTimeSecret(result);setOutName('');setOutUrl('');setOutFields([]);
   setNotice('Outgoing destination created. Save the signing secret securely now.');
  });
 };
 const createSource=(event:FormEvent)=>{
  event.preventDefault();
  void perform(async()=>{
   const mapping=parseFieldMapping(srcMapping) as Record<string,string>;
   await request(base+'/integration-sources',csrf,{method:'POST',
    body:JSON.stringify({name:srcName,kind:srcKind,collection_id:Number(srcCollection),
     mapping,source_key:srcKey,interval_minutes:0,url:srcUrl,json_path:srcKind==='json'?srcJsonPath:''})});
   setSrcName('');setSrcUrl('');setSrcMapping('{}');setSrcKey('');setSrcJsonPath('');
   setNotice('Import source configured. Sync requires a separate explicit action.');
  });
 };
 const toggle=(kind:'webhooks'|'outgoing-hooks'|'integration-sources',entry:{id:number;enabled:boolean|number})=>{
  void perform(async()=>{
   await request(base+'/'+kind+'/'+entry.id,csrf,{method:'PATCH',
    body:JSON.stringify({enabled:!(entry.enabled===true||entry.enabled===1)})});
   setNotice('Integration availability updated.');
  });
 };
 const confirmSync=(source:Source)=>{
  if(!window.confirm('Import external data from '+source.name+' into this workspace now?'))return;
  void perform(async()=>{
   const result=await request<{status:string;imported?:number;error?:string}>(
    base+'/integration-sources/'+source.id+'/sync',csrf,{method:'POST',body:'{}'});
   if(result.status==='failed')throw new Error('Import failed: '+(result.error||'Unknown import error'));
   setNotice('Import '+result.status+': '+Number(result.imported||0)+' record(s) imported.');
  });
 };
 return <div className="wind-studio" data-surface="integration-controls">
  <Card className="wind-surface">
   <h3>Configure incoming webhooks</h3>
   <p className="quiet">Incoming hooks require an existing incoming-webhook-triggered workflow. Secrets are never returned by list requests.</p>
   <form className="wind-form" onSubmit={createIncoming}>
    <label>Webhook name<Input required value={hookName} onChange={e=>setHookName(e.target.value)}/></label>
    <label>Triggered workflow<select required value={hookWorkflow} onChange={e=>setHookWorkflow(e.target.value)}>
     <option value="">Choose workflow</option>
     {workflows.filter(w=>w.trigger==='webhook_received').map(w=>
      <option key={w.id} value={w.id}>{w.name}</option>)}
    </select></label>
    <Button type="submit" disabled={busy||!hookWorkflow}>Create incoming webhook</Button>
   </form>
   {incoming.map(h=><div className="wind-register-row" key={h.id}>
    <div><strong>{h.name}</strong><small>{h.key||'Incoming webhook'} · Workflow #{h.workflow_id}</small></div>
    <Button size="xs" variant="outline" disabled={busy} onClick={()=>toggle('webhooks',h)}>
     {h.enabled?'Disable':'Enable'}</Button></div>)}
  </Card>
  <Card className="wind-surface">
   <h3>Configure outgoing webhook destinations</h3>
   <p className="quiet">Destinations must pass the server's public-host allowlist. No network request is sent when a destination is saved.</p>
   <form className="wind-form" onSubmit={createOutgoing}>
    <label>Destination name<Input required value={outName} onChange={e=>setOutName(e.target.value)}/></label>
    <label>HTTPS endpoint<Input required type="url" value={outUrl} onChange={e=>setOutUrl(e.target.value)}/></label>
    <fieldset className="wind-role-choices" aria-label="Outgoing payload fields">
     <legend>Data fields to include in webhook delivery</legend>
     {['id','title','name','description','status','priority','work_item_id','form_name','webhook_name','created_at'].map(key=>
      <label key={key}><input type="checkbox" checked={outFields.includes(key)}
       onChange={e=>setOutFields(current=>e.target.checked?[...current,key]:current.filter(x=>x!==key))}/>{key}</label>)}
    </fieldset>
    <Button type="submit" disabled={busy}>Create outgoing destination</Button>
   </form>
   {outgoing.map(h=><div className="wind-register-row" key={h.id}>
    <strong>{h.name}</strong><Button size="xs" variant="outline" disabled={busy}
     onClick={()=>toggle('outgoing-hooks',h)}>{h.enabled?'Disable':'Enable'}</Button>
   </div>)}
  </Card>
  <Card className="wind-surface">
   <h3>Configure approved import sources</h3>
   <p className="quiet">The server validates remote URLs, source keys and collection mappings. No automatic sync is enabled by this form.</p>
   <form className="wind-form" onSubmit={createSource}>
    <label>Source name<Input required value={srcName} onChange={e=>setSrcName(e.target.value)}/></label>
    <label>Source type<select value={srcKind} onChange={e=>setSrcKind(e.target.value)}>
     <option value="json">JSON API</option><option value="html">HTML table</option>
    </select></label>
    <label>Public HTTPS URL<Input required type="url" value={srcUrl} onChange={e=>setSrcUrl(e.target.value)}/></label>
    <label>Destination collection<select required value={srcCollection} onChange={e=>setSrcCollection(e.target.value)}>
     <option value="">Choose collection</option>
     {collections.filter(c=>!c.archived_at).map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
    </select></label>
    {srcKind==='json'&&<label>JSON list path (optional)<Input value={srcJsonPath}
     placeholder="data.items" onChange={e=>setSrcJsonPath(e.target.value)}/></label>}
    <label>Source unique key<Input required value={srcKey} onChange={e=>setSrcKey(e.target.value)}/></label>
    <label>Field mapping JSON<textarea value={srcMapping} onChange={e=>setSrcMapping(e.target.value)}
     aria-label="Field mapping JSON"/></label>
    <p className="quiet">Example: { '{"title":"external_title"}' }</p>
    <Button type="submit" disabled={busy||!srcCollection}>Create import source</Button>
   </form>
   {sources.map(source=><div className="wind-register-row" key={source.id}>
    <div><strong>{source.name}</strong><small>{source.kind}</small></div>
    <Button size="xs" variant="outline" disabled={busy} onClick={()=>toggle('integration-sources',source)}>
     {source.enabled?'Disable':'Enable'}</Button>
    <Button size="xs" variant="outline" disabled={busy||!source.enabled}
     onClick={()=>confirmSync(source)}>Sync now</Button>
   </div>)}
  </Card>
  {notice&&<p role="status">{notice}</p>}
  {oneTimeSecret&&<Card className="wind-surface" data-surface="one-time-integration-secret">
   <h3>One-time integration secret</h3>
   <p>Copy the secret into your secure credential store. It will not be shown after you leave this panel.</p>
   {oneTimeSecret.key&&<p>Webhook key: <code>{oneTimeSecret.key}</code></p>}
   <label>One-time secret<Input readOnly value={oneTimeSecret.secret}/></label>
   <Button variant="outline" onClick={()=>setOneTimeSecret(null)}>Clear secret from view</Button>
  </Card>}
 </div>;
}
