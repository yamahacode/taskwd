import { useEffect, useState } from 'react';
import { Badge, Button, Card } from '@uipath/apollo-wind/components/ui';
import { ClipboardCheck, Download, RefreshCw, Save } from 'lucide-react';
import { isAdministrator } from './model.mjs';

type Submission={id:number;form_id:number;form_name:string;form_version:number;
 status:'submitted'|'in_review'|'completed'|'rejected';created_at:string;
 submitted_by:number|null;submitted_name?:string;answers:Record<string,unknown>;
 original_answers?:Record<string,unknown>;fields_snapshot:{id:string;label:string;type:string}[];
 linked_records?:unknown;sync_revisions?:number};
type Revision={id:number;source:string;created_at:string};
type Props={wid:number;formId:number;csrf:string;role:string;
 onError:(message:string)=>void;onNotice:(message:string)=>void};
const statuses=['submitted','in_review','completed','rejected'] as const;
const readAnswer=(value:unknown)=>value===null||value===undefined?'—':
 typeof value==='boolean'?(value?'Yes':'No'):typeof value==='number'?String(value):
 typeof value==='string'?value:JSON.stringify(value);
async function api<T>(url:string,csrf:string,options:RequestInit={}):Promise<T>{
 const response=await fetch(url,{...options,credentials:'same-origin',headers:{
  ...(options.body?{'Content-Type':'application/json'}:{}),
  ...(options.method&&options.method!=='GET'?{'X-CSRF-Token':csrf}:{}),...options.headers}});
 const body=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(body.error||'Request failed ('+response.status+')');
 return body as T;
}
export function FormResponses({wid,formId,csrf,role,onError,onNotice}:Props){
 const [submissions,setSubmissions]=useState<Submission[]>([]);
 const [selectedId,setSelectedId]=useState<number|null>(null);
 const [review,setReview]=useState<Submission['status']>('submitted');
 const [revisions,setRevisions]=useState<Revision[]>([]);
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [reload,setReload]=useState(0);
 const selected=submissions.find(s=>s.id===selectedId);
 const base='/api/w/'+wid+'/forms/'+formId;
 useEffect(()=>{
  let live=true;setLoading(true);setSubmissions([]);setSelectedId(null);setRevisions([]);
  if(!isAdministrator(role)){setLoading(false);return}
  api<Submission[]>(base+'/submissions',csrf).then(rows=>{
   if(live)setSubmissions(rows);
  }).catch(error=>{if(live)onError((error as Error).message)})
   .finally(()=>{if(live)setLoading(false)});
  return ()=>{live=false};
 },[base,csrf,role,reload,onError]);
 // Tie the audit request to the selected response. A late prior response
 // must never replace the history shown for the current selection.
 useEffect(()=>{
  let active=true;
  setRevisions([]);
  if(selectedId===null)return;
  void api<Revision[]>('/api/w/'+wid+'/form-submissions/'+selectedId+'/revisions',csrf)
   .then(rows=>{if(active)setRevisions(rows)})
   .catch(error=>{if(active)onError((error as Error).message)});
  return ()=>{active=false};
 },[selectedId,wid,csrf,onError]);
 const open=(item:Submission)=>{
  setSelectedId(item.id);setReview(item.status);
 };
 const update=()=>{
  if(!selected||busy||!isAdministrator(role))return;
  void (async()=>{
   setBusy(true);onError('');
   try{
    await api('/api/w/'+wid+'/form-submissions/'+selected.id,csrf,{
     method:'PATCH',body:JSON.stringify({status:review})});
    onNotice('Submission review status updated.');
    setReload(n=>n+1);
   }catch(error){onError((error as Error).message)}
   finally{setBusy(false)}
  })();
 };
 if(!isAdministrator(role))return <p role="alert">Form responses require administrator access.</p>;
 return <div className="wind-studio" data-surface="admin-form-responses">
  <Card className="wind-surface">
   <div className="wind-section-head"><div><h2>Form responses</h2>
    <p>Review existing submissions without modifying their historical snapshots.</p></div>
    <div className="wind-actions">
     <a className="wind-download-link" href={base+'/responses.xlsx'} aria-label="Export form responses to Excel">
      <Download size={15}/> Export Excel</a>
     <Button size="sm" variant="outline" disabled={busy} onClick={()=>setReload(n=>n+1)}>
      <RefreshCw size={15}/> Refresh</Button>
    </div>
   </div>
   {loading&&<p role="status">Loading responses…</p>}
   {submissions.map(item=><div key={item.id} className="wind-register-row">
    <ClipboardCheck size={18}/><div><strong>Response #{item.id} · {item.submitted_name||'Former member'}</strong>
     <small>{item.created_at} · Form v{item.form_version}</small></div>
    <Badge variant={item.status==='completed'?'success':'secondary'}>{item.status.replace('_',' ')}</Badge>
    <Button size="sm" variant="outline" onClick={()=>open(item)}>Review</Button>
   </div>)}
   {!loading&&!submissions.length&&<p className="quiet">No submissions for this form.</p>}
  </Card>
  {selected&&<Card className="wind-surface" data-surface="form-response-details">
   <div className="wind-section-head"><div><h2>Response #{selected.id}</h2>
     <p>Originally submitted {selected.created_at} · Pinned form version {selected.form_version}</p></div>
     <Button size="sm" variant="outline" onClick={()=>setSelectedId(null)}>Close response</Button>
   </div>
   <div className="wind-form">
    <label>Review status<select value={review} onChange={e=>setReview(e.target.value as Submission['status'])}>
     {statuses.map(s=><option value={s} key={s}>{s.replace('_',' ')}</option>)}
    </select></label>
    <Button size="sm" disabled={busy||review===selected.status} onClick={update}>
     <Save size={15}/> Update review</Button>
   </div>
   <h3>Effective answers</h3>
   <dl className="wind-response-answers">
    {selected.fields_snapshot.map(field=><div key={field.id}>
      <dt>{field.label}</dt>
      <dd>{field.type==='file'&&typeof selected.answers[field.id]==='number'?
       'Attachment #'+selected.answers[field.id]:readAnswer(selected.answers[field.id])}</dd>
    </div>)}
   </dl>
   {(selected.sync_revisions||0)>0&&<>
    <h3>Original submitted answers</h3><p className="quiet">Corrections do not overwrite original submitted data.</p>
    <pre className="wind-rule-preview">{JSON.stringify(selected.original_answers||{},null,2)}</pre>
   </>}
   <h3>Sync/review revisions</h3>
   {revisions.map(row=><div className="wind-register-row" key={row.id}>
    <strong>Revision #{row.id}</strong><span>{row.source} · {row.created_at}</span>
   </div>)}
   {!revisions.length&&<p className="quiet">No later revisions recorded.</p>}
   {Boolean(selected.linked_records)&&<><h3>Linked records</h3>
    <pre className="wind-rule-preview">{JSON.stringify(selected.linked_records,null,2)}</pre></>}
  </Card>}
 </div>;
}
