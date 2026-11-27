import { useEffect,useState,type FormEvent } from 'react';
import { Card,Button,Input } from '@uipath/apollo-wind/components/ui';

type Props={wid:number;csrf:string;onError:(message:string)=>void};
type Item={id:number;name?:string;kind:string;enabled?:number|boolean;form_id?:number;collection_id?:number};
type Collection={id:number;name:string;archived_at?:string|null};
type MirrorRun={id:number;mirror_id:number;status:string;imported?:number;exported?:number;conflicts?:number;error?:string;created_at?:string};
type Form={id:number;name:string;status:string};
type Config={kind:'list'|'excel';site_id:string;list_id:string;drive_id:string;item_id:string;
 table_name:string;key_column:string;column_map:string;resource_id:string};
const blank=():Config=>({kind:'list',site_id:'',list_id:'',drive_id:'',item_id:'',table_name:'',
 key_column:'TaskAFDYKey',column_map:'[]',resource_id:''});
async function req<T>(url:string,csrf:string,options:RequestInit={}):Promise<T>{
 const response=await fetch(url,{...options,credentials:'same-origin',headers:{
  ...(options.body?{'Content-Type':'application/json'}:{}),
  ...(options.method&&options.method!=='GET'?{'X-CSRF-Token':csrf}:{}),...options.headers}});
 const result=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(result.error||'Request failed ('+response.status+')');
 return result as T;
}
export function Microsoft365Controls({wid,csrf,onError}:Props){
 const base='/api/w/'+wid;
 const [config,setConfig]=useState<Config>(blank());
 const [category,setCategory]=useState<'connections'|'mirrors'|'form-mirrors'>('connections');
 const [forms,setForms]=useState<Form[]>([]);
 const [collections,setCollections]=useState<Collection[]>([]);
 const [connections,setConnections]=useState<Item[]>([]);
 const [mirrors,setMirrors]=useState<Item[]>([]);
 const [formMirrors,setFormMirrors]=useState<Item[]>([]);
 const [mirrorRuns,setMirrorRuns]=useState<MirrorRun[]>([]);
 const [formRuns,setFormRuns]=useState<MirrorRun[]>([]);
 const [busy,setBusy]=useState(false);
 const [notice,setNotice]=useState('');
 const [reload,setReload]=useState(0);
 useEffect(()=>{
  let live=true;
  Promise.all([
   req<Form[]>(base+'/forms',csrf),
   req<{collections:Collection[]}>(base+'/data-setup',csrf),
   req<Item[]>(base+'/sharepoint/connections',csrf),
   req<{mirrors:Item[];runs:MirrorRun[]}>(base+'/sharepoint/mirrors',csrf),
   req<{mirrors:Item[];runs:MirrorRun[]}>(base+'/sharepoint/form-mirrors',csrf)
  ]).then(([f,c,a,b,d])=>{if(live){
   setForms(f);setCollections(c.collections);setConnections(a);setMirrors(b.mirrors);setFormMirrors(d.mirrors);
   setMirrorRuns(b.runs||[]);setFormRuns(d.runs||[]);
  }}).catch(e=>{if(live)onError((e as Error).message)});
  return ()=>{live=false};
 },[base,csrf,reload,onError]);
 const perform=async(task:()=>Promise<void>)=>{
  setBusy(true);setNotice('');onError('');
  try{await task()}
  catch(e){onError((e as Error).message)}
  finally{setReload(n=>n+1);setBusy(false)}
 };
 const save=(event:FormEvent)=>{
  event.preventDefault();
  void perform(async()=>{
   const mapping=JSON.parse(config.column_map);
   if(!Array.isArray(mapping)||!mapping.length)throw new Error('Provide at least one source/target column mapping');
   const id=Number(config.resource_id);
   if(!Number.isSafeInteger(id)||id<1)throw new Error('Choose a valid form or collection');
   const endpoint=category==='connections'?'sharepoint/connections':
    category==='mirrors'?'sharepoint/mirrors':'sharepoint/form-mirrors';
   const raw={kind:config.kind,site_id:config.site_id,list_id:config.list_id,
    drive_id:config.drive_id,item_id:config.item_id,table_name:config.table_name,
    key_column:config.key_column,column_map:mapping,
    ...(category==='mirrors'?{collection_id:id}:{form_id:id})};
   await req(base+'/'+endpoint,csrf,{method:'POST',body:JSON.stringify(raw)});
   setNotice('Microsoft 365 mapping created. Remote sync requires configured Graph credentials.');
   setConfig(blank());
  });
 };
 const toggle=(type:'mirrors'|'form-mirrors',entry:Item)=>{
  void perform(async()=>{
   await req(base+'/sharepoint/'+type+'/'+entry.id,csrf,{method:'PATCH',
    body:JSON.stringify({enabled:!(entry.enabled===true||entry.enabled===1)})});
   setNotice('Mirror status updated.');
  });
 };
 const inspect=(type:'mirrors'|'form-mirrors',entry:Item)=>{
  void perform(async()=>{
   const rows=await req<unknown[]>(base+'/sharepoint/'+type+'/'+entry.id+'/conflicts',csrf);
   setNotice('Unresolved conflicts: '+rows.length+'. Inspect the integration history before syncing.');
  });
 };
 const sync=(type:'mirrors'|'form-mirrors',entry:Item)=>{
  if(!window.confirm('Synchronize '+(entry.name||'mapping #'+entry.id)+' with Microsoft Graph now?'))return;
  void perform(async()=>{
   const result=await req<{status?:string;conflicts?:number;imported?:number;exported?:number;error?:string;last_error?:string;message?:string}>(
    base+'/sharepoint/'+type+'/'+entry.id+'/sync',csrf,{method:'POST',body:'{}'});
   const status=result.status||'unknown';
   const conflicts=Number(result.conflicts||0);
   if(status==='failed'||status==='error'||status==='conflicts'){
    throw new Error('Mirror sync '+status+' ('+conflicts+' conflicts). '+
     (result.error||result.last_error||result.message||'Inspect run history and conflicts.'));
   }
   if(status!=='done'&&status!=='success'&&status!=='completed'&&status!=='ok'){
    setNotice('Mirror sync returned '+status+' ('+conflicts+' conflicts); verify run status.');
   }else{
    setNotice('Mirror sync '+status+': '+Number(result.imported||0)+' imported, '+Number(result.exported||0)+' exported, '+conflicts+' conflicts.');
   }
  });
 };
 return <Card className="wind-surface" data-surface="m365-controls">
  <h3>Microsoft 365 / SharePoint / Excel mapping administration</h3>
  <p className="quiet">Mappings are workspace scoped. Credentials remain on the server; live synchronization requires separately configured Microsoft Graph access.</p>
  <form className="wind-form" onSubmit={save}>
   <label>Mapping type<select value={category} onChange={e=>{setCategory(e.target.value as typeof category);setConfig(blank())}}>
    <option value="connections">One-way form submission export</option>
    <option value="mirrors">Two-way Data Setup collection</option>
    <option value="form-mirrors">Two-way published form responses</option>
   </select></label>
   <label>{category==='mirrors'?'Data Setup collection':'Published form'}
    <select aria-label="Destination resource" value={config.resource_id} required onChange={e=>setConfig({...config,resource_id:e.target.value})}>
     <option value="">Choose</option>
     {category==='mirrors'?collections.filter(c=>!c.archived_at).map(c=><option value={c.id} key={c.id}>{c.name}</option>):
      forms.filter(f=>f.status==='published').map(f=><option value={f.id} key={f.id}>{f.name}</option>)}
    </select>
   </label>
   <label>Destination type<select value={config.kind} onChange={e=>setConfig({...config,kind:e.target.value as Config['kind']})}>
    <option value="list">SharePoint List</option><option value="excel">Excel workbook table</option></select></label>
   {config.kind==='list'?<>
    <label>SharePoint site ID<Input required value={config.site_id} onChange={e=>setConfig({...config,site_id:e.target.value})}/></label>
    <label>SharePoint list ID<Input required value={config.list_id} onChange={e=>setConfig({...config,list_id:e.target.value})}/></label>
   </>:<>
    <label>Drive ID<Input required value={config.drive_id} onChange={e=>setConfig({...config,drive_id:e.target.value})}/></label>
    <label>Workbook item ID<Input required value={config.item_id} onChange={e=>setConfig({...config,item_id:e.target.value})}/></label>
    <label>Excel table name<Input required value={config.table_name} onChange={e=>setConfig({...config,table_name:e.target.value})}/></label>
   </>}
   {category!=='connections'&&<label>Remote key column<Input required value={config.key_column}
    onChange={e=>setConfig({...config,key_column:e.target.value})}/></label>}
   <label>Column mappings JSON<textarea aria-label="Column mappings JSON" required value={config.column_map}
    onChange={e=>setConfig({...config,column_map:e.target.value})}/></label>
   <p className="quiet">Use a list of source/target pairs, e.g. { '[{"source":"title","target":"Title"}]' }</p>
   <Button type="submit" disabled={busy}>Create Microsoft 365 mapping</Button>
  </form>
  {([['One-way exports',connections],['Collection mirrors',mirrors],['Form mirrors',formMirrors]] as const).map(([title,rows])=>
   <section key={title}><h4>{title}</h4>{rows.map(item=><div className="wind-register-row" key={item.id}>
    <div><strong>{item.name||'Mapping #'+item.id}</strong><small>{item.kind} · {item.form_id?'Form #'+item.form_id:'Collection #'+item.collection_id}</small></div>
    {title!=='One-way exports'&&<>
     <Button size="xs" variant="outline" disabled={busy} onClick={()=>toggle(title==='Collection mirrors'?'mirrors':'form-mirrors',item)}>
      {item.enabled?'Disable':'Enable'}</Button>
     <Button size="xs" variant="outline" disabled={busy} onClick={()=>inspect(title==='Collection mirrors'?'mirrors':'form-mirrors',item)}>Check conflicts</Button>
     <Button size="xs" variant="outline" disabled={busy} onClick={()=>sync(title==='Collection mirrors'?'mirrors':'form-mirrors',item)}>Sync now</Button>
    </>}
   </div>)}
    {!rows.length&&<p className="quiet">No mappings configured.</p>}
   </section>)}
  <section aria-label="Microsoft 365 sync run history">
   <h4>Recent sync runs</h4>
   {([['Collection',mirrorRuns],['Form',formRuns]] as const).flatMap(([kind,rows])=>rows.slice(0,15).map(run=>
    <div key={kind+run.id} className="wind-register-row">
     <div><strong>{kind} mirror #{run.mirror_id}: {run.status}</strong>
      <small>{Number(run.imported||0)} imported · {Number(run.exported||0)} exported · {Number(run.conflicts||0)} conflicts
       {run.error?' · '+run.error:''}</small></div>
     {run.created_at&&<time>{run.created_at}</time>}
    </div>))}
   {!mirrorRuns.length&&!formRuns.length&&<p className="quiet">No synchronization attempts recorded.</p>}
  </section>
  {notice&&<p role="status">{notice}</p>}
 </Card>;
}
