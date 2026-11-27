import { useEffect,useState } from 'react';
import { Card,Button } from '@uipath/apollo-wind/components/ui';
import { IntegrationControls } from './IntegrationControls';
import { Microsoft365Controls } from './Microsoft365Controls';

type Props={wid:number;csrf:string;role:string;onError:(message:string)=>void};
type Entry={id?:number;name?:string;enabled?:boolean|number;kind?:string;status?:string;error?:string;last_error?:string;
 attempts?:number;response_status?:number;imported?:number;exported?:number;conflicts?:number;created_at?:string;source_id?:number;mirror_id?:number};
type State={readiness:Record<string,unknown>|null;webhooks:Entry[];outgoing:Entry[];
 sources:Entry[];deliveries:Entry[];sharepoint:{configured?:boolean;connections?:Entry[];outbox?:Entry[]};
 mirrors:{mirrors?:Entry[];runs?:Entry[]};formMirrors:{mirrors?:Entry[];runs?:Entry[]};audit:Entry[]};
const empty=():State=>({readiness:null,webhooks:[],outgoing:[],sources:[],deliveries:[],
 sharepoint:{},mirrors:{},formMirrors:{},audit:[]});

export function AdminIntegrations({wid,csrf,role,onError}:Props){
 const [data,setData]=useState<State>(empty());
 const [busy,setBusy]=useState(false);
 const [reload,setReload]=useState(0);
 const [integrity,setIntegrity]=useState<{ok:boolean;issues:string[]}|null>(null);
 const [actionBusy,setActionBusy]=useState(false);
 const [actionNotice,setActionNotice]=useState('');
 const integrityCheck=async()=>{
  setActionBusy(true);setActionNotice('');onError('');
  try{
   const response=await fetch('/api/w/'+wid+'/audit-integrity',{credentials:'same-origin'});
   const result=await response.json();
   if(!response.ok)throw new Error(result.error||'Audit verification failed');
   setIntegrity(result);
  }catch(error){onError((error as Error).message)}
  finally{setActionBusy(false)}
 };
 const syncOneWay=async()=>{
  if(!window.confirm('Synchronize pending SharePoint/Excel form exports? This contacts the configured remote service.'))return;
  setActionBusy(true);setActionNotice('');onError('');
  try{
   const response=await fetch('/api/w/'+wid+'/sharepoint/sync',{
    method:'POST',credentials:'same-origin',
    headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:'{}'});
   const result=await response.json();
   if(!response.ok)throw new Error(result.error||'SharePoint export failed');
   const outcomes=Array.isArray(result.results)?result.results:[];
   const failures=outcomes.filter((outcome:{status?:string;error?:string})=>outcome.status==='failed'||Boolean(outcome.error));
   setActionNotice(failures.length
    ?'SharePoint export finished with '+failures.length+' failed delivery(s): '+failures.map((x:{error?:string})=>x.error||'Unknown error').join('; ')
    :'SharePoint export finished: '+outcomes.length+' result(s), no reported failures.');
   setReload(n=>n+1);
  }catch(error){onError((error as Error).message)}
  finally{setActionBusy(false)}
 };
 useEffect(()=>{
  let live=true;setBusy(true);
  const base='/api/w/'+wid;
  const paths=['operations/readiness','webhooks','outgoing-hooks','integration-sources',
   'outgoing-deliveries','sharepoint','sharepoint/mirrors','sharepoint/form-mirrors','governance-audit'];
  Promise.all(paths.map(path=>fetch(base+'/'+path,{credentials:'same-origin',headers:{'X-CSRF-Token':csrf}})
   .then(async response=>{const body=await response.json();if(!response.ok)throw new Error(body.error||'Could not load '+path);return body})))
   .then(([readiness,webhooks,outgoing,sources,deliveries,sharepoint,mirrors,formMirrors,audit])=>{
    if(live)setData({readiness,webhooks,outgoing,sources,deliveries,sharepoint,mirrors,formMirrors,audit});
   }).catch(error=>{if(live)onError((error as Error).message)})
   .finally(()=>{if(live)setBusy(false)});
  return ()=>{live=false};
 },[wid,csrf,reload,onError]);
 if(role!=='owner'&&role!=='admin')return <p role="alert">Integration administration requires administrator access.</p>;
 const groups:[string,Entry[]][]=[['Incoming webhooks',data.webhooks],['Outgoing webhook destinations',data.outgoing],
  ['External import sources',data.sources],['Outgoing delivery history',data.deliveries],
  ['SharePoint and Excel connections',data.sharepoint.connections||[]],
  ['Microsoft 365 pending export outbox',data.sharepoint.outbox||[]],
  ['Collection synchronization history',data.mirrors.runs||[]],
  ['Form synchronization history',data.formMirrors.runs||[]],
  ['Two-way collection mirrors',data.mirrors.mirrors||[]],
  ['Two-way form mirrors',data.formMirrors.mirrors||[]]];
 return <div className="wind-studio" data-surface="admin-integrations">
  <Card className="wind-surface">
   <div className="wind-section-head"><div><h2>Integration administration</h2>
    <p>Workspace-scoped integration configuration inventory and operational readiness.</p></div>
    <Button size="sm" variant="outline" disabled={busy} onClick={()=>setReload(n=>n+1)}>Refresh status</Button></div>
   {busy&&<p role="status">Loading integration status…</p>}
   <p><strong>Microsoft Graph:</strong> {data.sharepoint.configured?'Configured on server':'Not configured'}</p>
   <p><strong>Readiness:</strong> {String(data.readiness?.status||'Not checked')}</p>
   <p className="quiet">Secrets are not displayed. Provider connection changes and live synchronization require separate authorization and verification.</p>
   <div className="wind-actions">
    <Button size="sm" variant="outline" disabled={actionBusy} onClick={()=>void integrityCheck()}>Verify audit integrity</Button>
    <Button size="sm" variant="outline" disabled={actionBusy||!data.sharepoint.configured}
     onClick={()=>void syncOneWay()}>Sync pending form exports</Button>
   </div>
   {integrity&&<p role="status">{integrity.ok?'SQLite/audit guards verified.':'Audit verification found '+integrity.issues.length+' issue(s): '+integrity.issues.join('; ')}</p>}
   {actionNotice&&<p role="status">{actionNotice}</p>}
   {Array.isArray(data.readiness?.warnings)&&(data.readiness.warnings as unknown[]).map((w,i)=><p className="wind-note" key={i}>{String(w)}</p>)}
  </Card>
  <IntegrationControls wid={wid} csrf={csrf} onError={onError}/>
  <Microsoft365Controls wid={wid} csrf={csrf} onError={onError}/>
  {groups.map(([title,entries])=><Card className="wind-surface" key={title}>
   <h3>{title}</h3>
   {entries.slice(0,30).map((entry,i)=><div className="wind-register-row" key={entry.id||i}>
    <div><strong>{entry.name||entry.kind||'Record #'+String(entry.id??i+1)}</strong>
     <small>{entry.status||((entry.enabled===true||entry.enabled===1)?'Enabled':(entry.enabled===false||entry.enabled===0)?'Disabled':'Configured')}
      {entry.error||entry.last_error?' · '+(entry.error||entry.last_error):''}
      {entry.conflicts?' · '+entry.conflicts+' conflicts':''}
      {entry.attempts?' · '+entry.attempts+' attempts':''}</small></div></div>)}
   {!entries.length&&<p className="quiet">No entries currently configured.</p>}
  </Card>)}
  <Card className="wind-surface"><h3>Governance events</h3>
   {data.audit.slice(0,20).map((entry,i)=><div className="wind-register-row" key={entry.id||i}>
    <div><strong>{String((entry as Entry&{operation?:string}).operation||'Audit event')}</strong>
     <small>{String((entry as Entry&{resource_type?:string}).resource_type||'Workspace')}</small></div></div>)}
   {!data.audit.length&&<p className="quiet">No governance events.</p>}
  </Card>
 </div>;
}
