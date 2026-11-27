import {useEffect,useState,type FormEvent} from 'react';
import {Button,Card,Input} from '@uipath/apollo-wind/components/ui';
import {visiblePages,canEditPage,encodePageValues,relationRecordsPath} from './customPageModel.mjs';

type Field={key:string;label:string;type:string;required?:boolean;options?:string[];target_collection_id?:number;min_value?:number;max_value?:number;max_length?:number};
type Page={id:number;name:string;description?:string;fields:Field[];collection_id:number;read_roles:string[];write_roles:string[];archived_at?:string|null};
type Row={id:number;values:Record<string,unknown>};
type Props={wid:number;csrf:string;role:string;onError:(message:string)=>void;onNotice:(message:string)=>void};
async function api<T>(url:string,csrf:string,options:RequestInit={}):Promise<T>{
 const response=await fetch(url,{...options,credentials:'same-origin',headers:{
 ...(options.body?{'Content-Type':'application/json'}:{}),
 ...(options.method&&options.method!=='GET'?{'X-CSRF-Token':csrf}:{}),...options.headers}});
 const payload=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(payload.error||'Request failed ('+response.status+')');
 return payload as T;
}
function display(value:unknown){return value==null?'—':typeof value==='boolean'?(value?'Yes':'No'):String(value);}
export function CustomPages({wid,csrf,role,onError,onNotice}:Props){
 const [pages,setPages]=useState<Page[]>([]);
 const [selected,setSelected]=useState<number|null>(null);
 const [rows,setRows]=useState<Row[]>([]);
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [reload,setReload]=useState(0);
 const [editing,setEditing]=useState<Row|null|undefined>(undefined);
 const [values,setValues]=useState<Record<string,unknown>>({});
 const [relations,setRelations]=useState<Record<string,Row[]>>({});
 const active=(visiblePages(pages,role) as Page[]).find(p=>p.id===selected)||null;
 const refresh=()=>setReload(x=>x+1);

 useEffect(()=>{
  let live=true;
  setPages([]);setSelected(null);setRows([]);setEditing(undefined);setLoading(true);
  api<Page[]>('/api/w/'+wid+'/pages',csrf).then(all=>{
   if(live)setPages(visiblePages(all,role));
  }).catch(err=>{if(live)onError((err as Error).message)})
   .finally(()=>{if(live)setLoading(false)});
  return ()=>{live=false};
 },[wid,csrf,role,onError]);

 useEffect(()=>{
  let live=true;setRows([]);setEditing(undefined);setRelations({});
  const page=(visiblePages(pages,role) as Page[]).find(p=>p.id===selected);
  if(!page)return;
  const base='/api/w/'+wid+'/pages/';
  api<Row[]>(base+page.id+'/records',csrf).then(result=>{if(live)setRows(result)})
   .catch(err=>{if(live)onError((err as Error).message)});
  const targets=page.fields.filter(f=>f.type==='relation');
  for(const field of targets){
   const endpoint=relationRecordsPath(field.target_collection_id,pages,role,wid);
   if(!endpoint)continue;
   api<Row[]>(endpoint,csrf).then(result=>{if(live)setRelations(old=>({...old,[field.key]:result}))})
    .catch(()=>{if(live)setRelations(old=>({...old,[field.key]:[]}))});
  }
  return ()=>{live=false};
 },[wid,csrf,role,pages,selected,reload,onError]);

 const openEditor=(row:Row|null)=>{
  if(!active||!canEditPage(active,role))return;
  setEditing(row);setValues(row?.values||{});
 };
 async function save(event:FormEvent<HTMLFormElement>){
  event.preventDefault();
  if(!active||editing===undefined||!canEditPage(active,role))return;
  setBusy(true);onError('');
  try{
   const payload=encodePageValues(active.fields,values);
   await api('/api/w/'+wid+'/pages/'+active.id+'/records'+(editing?'/'+editing.id:''),csrf,{
    method:editing?'PATCH':'POST',body:JSON.stringify({values:payload})});
   setEditing(undefined);onNotice('Page record saved.');refresh();
  }catch(err){onError((err as Error).message)}
  finally{setBusy(false)}
 }
 return <div data-surface="custom-pages" className="wind-studio">
  <Card className="wind-surface">
   <div className="wind-section-head"><div><h2>Custom Pages</h2><p>Pages shared with your workspace role.</p></div>
    <Button size="sm" variant="outline" onClick={()=>{setSelected(null);setRows([]);setEditing(undefined);setLoading(true);
     api<Page[]>('/api/w/'+wid+'/pages',csrf).then(p=>setPages(visiblePages(p,role))).catch(e=>onError((e as Error).message)).finally(()=>setLoading(false));}}>Refresh pages</Button>
   </div>
   {loading&&<p role="status">Loading pages…</p>}
   {!loading&&!(visiblePages(pages,role) as Page[]).length&&<p>No custom pages are available to your role.</p>}
   <div className="wind-actions">
    {(visiblePages(pages,role) as Page[]).map(page=><Button key={page.id} size="sm"
      variant={selected===page.id?'default':'outline'} aria-pressed={selected===page.id}
      onClick={()=>setSelected(page.id)}>
      {page.name}</Button>)}
   </div>
  </Card>
  {active&&<Card className="wind-surface">
   <div className="wind-section-head"><div><h2>{active.name}</h2><p>{active.description||'Workspace records'}</p></div>
    {canEditPage(active,role)&&<Button size="sm" onClick={()=>openEditor(null)}>New record</Button>}</div>
   {!rows.length&&<p className="quiet">No records yet.</p>}
   {rows.map(row=><div className="wind-register-row" key={row.id}>
    <div><strong>Record #{row.id}</strong>
     <small>{active.fields.map(field=>field.label+': '+display(row.values[field.key])).join(' · ')}</small></div>
    {canEditPage(active,role)&&<Button size="xs" variant="outline" aria-label={"Edit record #"+row.id} onClick={()=>openEditor(row)}>Edit</Button>}
   </div>)}
  </Card>}
  {active&&editing!==undefined&&canEditPage(active,role)&&<Card className="wind-surface">
   <h3>{editing?'Edit record':'New record'}</h3>
   <form className="wind-form" onSubmit={save}>
    {active.fields.map(field=><label key={field.key}>{field.label}
     {field.type==='boolean'?
      <select aria-label={field.label} value={values[field.key]==null?'':String(values[field.key])}
       required={field.required} onChange={e=>setValues({...values,[field.key]:e.target.value===''?null:e.target.value==='true'})}>
       <option value="">Not specified</option><option value="true">Yes</option><option value="false">No</option>
      </select>:
      field.type==='select'?
       <select aria-label={field.label} required={field.required} value={String(values[field.key]??'')}
        onChange={e=>setValues({...values,[field.key]:e.target.value})}>
        <option value="">Choose an option</option>{(field.options||[]).map(option=><option key={option} value={option}>{option}</option>)}
       </select>:
      field.type==='relation'?
       <select aria-label={field.label} required={field.required} value={String(values[field.key]??'')}
        onChange={e=>setValues({...values,[field.key]:e.target.value})}>
        <option value="">Select linked record</option>
        {(relations[field.key]||[]).map(row=><option key={row.id} value={row.id}>#{row.id} · {display(Object.values(row.values)[0])}</option>)}
       </select>:
       <Input aria-label={field.label} required={field.required} type={['number','date','email'].includes(field.type)?field.type:'text'}
        step={field.type==='number'?'any':undefined} min={field.min_value} max={field.max_value}
        maxLength={field.max_length} value={String(values[field.key]??'')}
        onChange={e=>setValues({...values,[field.key]:e.target.value})}/>}
    </label>)}
    <div className="wind-actions">
     <Button type="submit" disabled={busy}>{busy?'Saving…':'Save record'}</Button>
     <Button type="button" variant="outline" onClick={()=>setEditing(undefined)}>Cancel</Button>
    </div>
   </form>
  </Card>}
 </div>;
}
