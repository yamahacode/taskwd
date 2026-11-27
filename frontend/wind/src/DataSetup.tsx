import { useCallback,useEffect,useState,type FormEvent } from 'react';
import { Card,Button,Input } from '@uipath/apollo-wind/components/ui';
import { validateCollectionDraft,encodeRecordValues } from './dataSetupModel.mjs';

type Field={key:string;label:string;type:'text'|'number'|'boolean'|'date'|'email'|'select'|'relation';required?:boolean;options?:string[];target_collection_id?:number};
type Collection={id:number;name:string;slug:string;fields:Field[];records:number;archived_at?:string|null};
type RecordRow={id:number;values:Record<string,unknown>;created_at:string};
type Settings={retention_days:number;approval_required:boolean|number};
type Page={id:number;name:string;description?:string;collection_id:number;read_roles?:string[];write_roles?:string[];archived_at?:string|null};
type Props={wid:number;csrf:string;role:string;onError:(text:string)=>void;onNotice:(text:string)=>void};
const blankField=():Field=>({key:'',label:'',type:'text',required:false});
const blank=()=>({name:'',slug:'',fields:[blankField()]});
async function api<T>(url:string,csrf:string,options:RequestInit={}):Promise<T>{
 const response=await fetch(url,{...options,credentials:'same-origin',headers:{
  ...(options.body?{'Content-Type':'application/json'}:{}),
  ...(options.method&&options.method!=='GET'?{'X-CSRF-Token':csrf}:{}),...options.headers}});
 const body=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(body.error||'Request failed ('+response.status+')');
 return body as T;
}

export function DataSetup({wid,csrf,role,onError,onNotice}:Props){
 const base='/api/w/'+wid+'/data-setup';
 const [collections,setCollections]=useState<Collection[]>([]);
 const [settings,setSettings]=useState<Settings>({retention_days:365,approval_required:false});
 const [pages,setPages]=useState<Page[]>([]);
 const [pageDraft,setPageDraft]=useState<{name:string;slug:string;description:string;fields:Field[]}|null>(null);
 const [pageRoles,setPageRoles]=useState<{id:number;read_roles:string[];write_roles:string[]}|null>(null);
 const [selected,setSelected]=useState<number|null>(null);
 const [records,setRecords]=useState<RecordRow[]>([]);
 const [draft,setDraft]=useState<ReturnType<typeof blank>|null>(null);
 const [recordValues,setRecordValues]=useState<Record<string,unknown>|null>(null);
 const [recordId,setRecordId]=useState<number|null>(null);
 const [busy,setBusy]=useState(false);
 const [loading,setLoading]=useState(true);
 const [reload,setReload]=useState(0);
 const active=collections.find(c=>c.id===selected)||null;
 const refresh=useCallback(()=>setReload(n=>n+1),[]);
 useEffect(()=>{
  let live=true;setLoading(true);
  api<{collections:Collection[];settings:Settings}>(base,csrf).then(data=>{
   if(live){setCollections(data.collections);setSettings(data.settings)}
  }).catch(error=>{if(live)onError((error as Error).message)})
    .finally(()=>{if(live)setLoading(false)});
  return ()=>{live=false};
 },[base,csrf,reload,onError]);
 useEffect(()=>{
  let live=true;
  api<{pages:Page[]}>('/api/w/'+wid+'/data-builder',csrf).then(data=>{if(live)setPages(data.pages)})
    .catch(error=>{if(live)onError((error as Error).message)});
  return ()=>{live=false};
 },[wid,csrf,reload,onError]);
 useEffect(()=>{
  let live=true;setRecords([]);setRecordValues(null);setRecordId(null);
  if(selected===null)return;
  api<RecordRow[]>(base+'/'+selected+'/records',csrf).then(data=>{if(live)setRecords(data)})
   .catch(error=>{if(live)onError((error as Error).message)});
  return ()=>{live=false};
 },[base,selected,csrf,reload,onError]);
 const perform=async(work:()=>Promise<void>)=>{
  setBusy(true);onError('');
  try{await work();refresh()}catch(error){onError((error as Error).message)}
  finally{setBusy(false)}
 };
 const saveSchema=(event:FormEvent)=>{
  event.preventDefault();if(!draft)return;
  void perform(async()=>{
   const payload=validateCollectionDraft(draft);
   await api(base+(selected!==null&&active?'/' + active.id:''),csrf,{
    method:selected!==null&&active?'PATCH':'POST',body:JSON.stringify(payload)});
   onNotice('Collection saved.');setDraft(null);
  });
 };
 const saveRecord=(event:FormEvent)=>{
  event.preventDefault();if(!active||recordValues===null)return;
  void perform(async()=>{
   await api(base+'/'+active.id+'/records'+(recordId!==null?'/'+recordId:''),csrf,{
    method:recordId!==null?'PATCH':'POST',
    body:JSON.stringify({values:encodeRecordValues(active.fields,recordValues)})});
   setRecordValues(null);setRecordId(null);onNotice('Collection record saved.');
  });
 };
 const savePage=(event:FormEvent)=>{
  event.preventDefault();if(!pageDraft)return;
  void perform(async()=>{
   const draft=validateCollectionDraft(pageDraft);
   await api('/api/w/'+wid+'/data-builder',csrf,{method:'POST',
    body:JSON.stringify({...draft,description:pageDraft.description,kind:'page'})});
   setPageDraft(null);onNotice('Dynamic page created.');
  });
 };
 const savePageRoles=()=>{
  if(!pageRoles)return;
  void perform(async()=>{
   await api('/api/w/'+wid+'/pages/'+pageRoles.id,csrf,{method:'PATCH',
    body:JSON.stringify({read_roles:pageRoles.read_roles,write_roles:pageRoles.write_roles})});
   setPageRoles(null);onNotice('Page access updated.');
  });
 };
 const changeField=(idx:number,patch:Partial<Field>)=>{
  if(!draft)return;
  setDraft({...draft,fields:draft.fields.map((field,index)=>index===idx?{...field,...patch}:field)});
 };
 const canEdit=role==='owner'||role==='admin';
 if(!canEdit)return <p role="alert">Data Setup requires administrator access.</p>;
 return <div className="wind-studio" data-surface="admin-data-setup">
  <Card className="wind-surface">
   <div className="wind-section-head"><div><h2>Data Setup</h2>
    <p>Manage typed workspace collections using existing Python storage and access controls.</p></div>
    <Button size="sm" variant="outline" disabled={busy||loading} onClick={refresh}>Refresh</Button></div>
   <p className="quiet">Archived collections and historical records are preserved.</p>
   <div className="wind-actions">
    <Button size="sm" disabled={busy} onClick={()=>{setSelected(null);setDraft(blank());setRecordValues(null)}}>New collection</Button>
    <Button size="sm" variant="outline" disabled={busy} onClick={()=>setPageDraft({...blank(),description:''})}>New custom page</Button>
    <a href={'/api/w/'+wid+'/export'} download>Export workspace JSON</a>
   </div>
   {loading&&<p role="status">Loading collections…</p>}
   {collections.map(collection=><div className="wind-register-row" key={collection.id}>
    <div><strong>{collection.name}</strong><small>{collection.slug} · {collection.records} records {collection.archived_at?' · Archived':''}</small></div>
    <Button size="xs" variant="outline" onClick={()=>{setSelected(collection.id);setDraft(null);setRecordValues(null)}}>View</Button>
    {!collection.archived_at&&<Button size="xs" variant="outline" onClick={()=>{setSelected(collection.id);
     setDraft({name:collection.name,slug:collection.slug,fields:collection.fields.map(f=>({...f}))});setRecordValues(null)}}>Edit schema</Button>}
    {!collection.archived_at&&<Button size="xs" variant="outline" disabled={busy} onClick={()=>{if(!window.confirm('Archive '+collection.name+'? Existing records are preserved.'))return;
     void perform(async()=>{await api(base+'/'+collection.id,csrf,{method:'DELETE'});onNotice('Collection archived.');setSelected(null);setDraft(null)})}}>Archive</Button>}
   </div>)}
   {!loading&&!collections.length&&<p className="quiet">No collections have been created.</p>}
  </Card>

  <Card className="wind-surface" data-surface="admin-dynamic-pages">
   <h3>Managed custom pages</h3>
   <p className="quiet">Page records live in typed workspace collections. Access is enforced by the Python server.</p>
   {pages.map(page=><div className="wind-register-row" key={page.id}>
    <div><strong>{page.name}</strong><small>{page.description||'Dynamic page'} · Collection #{page.collection_id}</small></div>
    <Button size="xs" variant="outline" onClick={()=>setPageRoles({
     id:page.id,read_roles:page.read_roles||['owner','admin'],
     write_roles:page.write_roles||['owner','admin']})}>Configure access</Button>
   </div>)}
   {!pages.length&&<p className="quiet">No custom pages configured.</p>}
   {pageRoles&&<div className="wind-form">
    <h4>Page access</h4>
    {['member','viewer'].map(role=><label key={role}>
     <input type="checkbox" checked={pageRoles.read_roles.includes(role)}
      onChange={e=>setPageRoles({...pageRoles,read_roles:e.target.checked?
       [...pageRoles.read_roles,role]:pageRoles.read_roles.filter(r=>r!==role),
       write_roles:e.target.checked?pageRoles.write_roles:pageRoles.write_roles.filter(r=>r!==role)})}/>
     {role} can read</label>)}
    <label><input type="checkbox" checked={pageRoles.write_roles.includes('member')}
      disabled={!pageRoles.read_roles.includes('member')}
      onChange={e=>setPageRoles({...pageRoles,write_roles:e.target.checked?
       [...pageRoles.write_roles,'member']:pageRoles.write_roles.filter(r=>r!=='member')})}/>
     Members can write</label>
    <Button type="button" onClick={savePageRoles} disabled={busy}>Save page access</Button>
    <Button type="button" variant="outline" onClick={()=>setPageRoles(null)}>Cancel access changes</Button>
   </div>}
  </Card>
  {pageDraft&&<Card className="wind-surface" data-surface="admin-page-builder">
   <h3>Create custom page</h3>
   <form className="wind-form" onSubmit={savePage}>
    <label>Page name<Input required maxLength={100} value={pageDraft.name}
     onChange={e=>setPageDraft({...pageDraft,name:e.target.value})}/></label>
    <label>Page slug<Input required maxLength={40} value={pageDraft.slug}
     onChange={e=>setPageDraft({...pageDraft,slug:e.target.value})}/></label>
    <label>Description<Input maxLength={800} value={pageDraft.description}
     onChange={e=>setPageDraft({...pageDraft,description:e.target.value})}/></label>
    {pageDraft.fields.map((field,i)=><div className="wind-register-row" key={i}>
     <label>Field key<Input required value={field.key} onChange={e=>setPageDraft({...pageDraft,
      fields:pageDraft.fields.map((f,j)=>j===i?{...f,key:e.target.value}:f)})}/></label>
     <label>Field label<Input required value={field.label} onChange={e=>setPageDraft({...pageDraft,
      fields:pageDraft.fields.map((f,j)=>j===i?{...f,label:e.target.value}:f)})}/></label>
     <label>Field type<select value={field.type} onChange={e=>setPageDraft({...pageDraft,
      fields:pageDraft.fields.map((f,j)=>j===i?{...f,type:e.target.value as Field['type']}:f)})}>
      {['text','number','boolean','date','email'].map(type=><option key={type}>{type}</option>)}
     </select></label>
    </div>)}
    <Button type="button" variant="outline" onClick={()=>setPageDraft({...pageDraft,
     fields:[...pageDraft.fields,blankField()]})} disabled={pageDraft.fields.length>=40}>Add page field</Button>
    <Button type="submit" disabled={busy}>Create page</Button>
    <Button type="button" variant="outline" onClick={()=>setPageDraft(null)}>Cancel page</Button>
   </form>
  </Card>}
  {draft&&<Card className="wind-surface">
   <h3>{active?'Edit collection':'Create collection'}</h3>
   <form onSubmit={saveSchema} className="wind-form">
    <label>Name<Input required value={draft.name} onChange={e=>setDraft({...draft,name:e.target.value})}/></label>
    <label>Slug<Input required value={draft.slug} onChange={e=>setDraft({...draft,slug:e.target.value})}/></label>
    {draft.fields.map((field,index)=><div className="wind-surface" key={index}>
     <label>Field key<Input required value={field.key} onChange={e=>changeField(index,{key:e.target.value})}/></label>
     <label>Field label<Input required value={field.label} onChange={e=>changeField(index,{label:e.target.value})}/></label>
     <label>Type<select value={field.type} onChange={e=>changeField(index,{type:e.target.value as Field['type']})}>
      {['text','number','boolean','date','email','select','relation'].map(type=><option key={type}>{type}</option>)}
     </select></label>
     <label><input type="checkbox" checked={Boolean(field.required)} onChange={e=>changeField(index,{required:e.target.checked})}/> Required</label>
     {field.type==='select'&&<label>Choices (one per line)<textarea value={(field.options||[]).join('\n')}
       onChange={e=>changeField(index,{options:e.target.value.split('\n')})}/></label>}
     {field.type==='relation'&&<label>Related collection<select value={field.target_collection_id||''}
      onChange={e=>changeField(index,{target_collection_id:Number(e.target.value)})}>
      <option value="">Choose collection</option>{collections.filter(c=>!c.archived_at).map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
     </select></label>}
     <Button type="button" variant="outline" size="xs" disabled={draft.fields.length<=1}
      onClick={()=>setDraft({...draft,fields:draft.fields.filter((_,i)=>i!==index)})}>Remove field</Button>
    </div>)}
    <div className="wind-actions">
     <Button type="button" variant="outline" disabled={draft.fields.length>=40}
      onClick={()=>setDraft({...draft,fields:[...draft.fields,blankField()]})}>Add field</Button>
     <Button type="submit" disabled={busy}>{busy?'Saving…':'Save collection'}</Button>
     <Button type="button" variant="outline" onClick={()=>setDraft(null)}>Cancel</Button>
    </div>
   </form>
  </Card>}

  {active&&!draft&&<Card className="wind-surface">
   <div className="wind-section-head"><div><h3>{active.name} records</h3>
    <p>{records.length} records loaded. This view is capped by the existing API at 500.</p></div>
    {!active.archived_at&&<Button size="sm" onClick={()=>{setRecordId(null);setRecordValues({})}}>New record</Button>}</div>
   {records.map(record=><div className="wind-register-row" key={record.id}>
    <div><strong>Record #{record.id}</strong><small>{Object.entries(record.values||{}).slice(0,3).map(([k,v])=>k+': '+String(v??'')).join(' · ')}</small></div>
    {!active.archived_at&&<Button size="xs" variant="outline" onClick={()=>{setRecordId(record.id);setRecordValues(record.values)}}>Edit</Button>}
   </div>)}
   {recordValues!==null&&!active.archived_at&&<form className="wind-form" onSubmit={saveRecord}>
    <h4>{recordId===null?'New record':'Edit record #'+recordId}</h4>
    {active.fields.map(field=><label key={field.key}>{field.label}
     {field.type==='boolean'?<input type="checkbox" checked={recordValues[field.key]===true}
      onChange={e=>setRecordValues({...recordValues,[field.key]:e.target.checked})}/>:
      field.type==='select'?<select value={String(recordValues[field.key]??'')}
       onChange={e=>setRecordValues({...recordValues,[field.key]:e.target.value})}>
       <option value="">Choose</option>{(field.options||[]).map(choice=><option key={choice}>{choice}</option>)}</select>:
      field.type==='relation'?<Input type="number" min="1" value={String(recordValues[field.key]??'')}
       onChange={e=>setRecordValues({...recordValues,[field.key]:e.target.value})}/>:
      <Input step={field.type==='number'?'any':undefined} type={field.type==='number'?'number':field.type==='date'?'date':field.type==='email'?'email':'text'}
       required={field.required} value={String(recordValues[field.key]??'')}
       onChange={e=>setRecordValues({...recordValues,[field.key]:e.target.value})}/>}
    </label>)}
    <div className="wind-actions"><Button type="submit" disabled={busy}>Save record</Button>
     <Button type="button" variant="outline" onClick={()=>{setRecordValues(null);setRecordId(null)}}>Cancel</Button></div>
   </form>}
  </Card>}

  <Card className="wind-surface">
   <h3>Governance settings</h3>
   <p className="quiet">Retention specifies policy only; the server does not automatically erase records.</p>
   <label>Retention days<Input type="number" min="30" max="36500" value={settings.retention_days}
    onChange={e=>setSettings({...settings,retention_days:Number(e.target.value)})}/></label>
   <label><input type="checkbox" checked={Boolean(settings.approval_required)}
    onChange={e=>setSettings({...settings,approval_required:e.target.checked})}/> Require workflow publication approval</label>
   <Button size="sm" disabled={role!=='owner'||busy} onClick={()=>void perform(async()=>{
    await api('/api/w/'+wid+'/data-settings',csrf,{method:'PATCH',
     body:JSON.stringify({retention_days:settings.retention_days,approval_required:Boolean(settings.approval_required)})});
    onNotice('Data governance settings saved.');
   })}>Save settings (owner only)</Button>
  </Card>
 </div>;
}
