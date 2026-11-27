import { useEffect, useState } from 'react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { ArrowRight, Cable, RefreshCw, Save } from 'lucide-react';
import { connectionIssues, defaultFormConnection, normalizeConnection,
 setAssigneeMapping, setPriorityMapping, updateConnectionSection } from './formConnectionsModel.mjs';
import { isAdministrator } from './model.mjs';

type Field={id:string;label:string;type:string;options?:string[]};
type Form={id:number;name:string;status:string;fields:Field[]};
type Member={id:number;name:string;role:string};
type WorkItem={id:number;name:string};
type WorkItemConfig={enabled:boolean;title_field:string;description_field:string;existing_id:number|null};
type TaskConfig={enabled:boolean;title_field:string;priority_field:string;priority_map:Record<string,string>;
 priority_default:string;assignee_mode:string;assignee_id:number|null;assignee_field:string;
 assignee_map:Record<string,number|null>;due_date_field:string};
type CalendarConfig={enabled:boolean;title_field:string;date_field:string;start_time:string;end_time:string};
type Config={enabled:boolean;work_item:WorkItemConfig;task:TaskConfig;calendar:CalendarConfig};
type Connection={form_id:number;form_status:string;workflow_id:number|null;active:boolean;config:Config};
type Props={wid:number;csrf:string;role:string;form:Form;
 onError:(error:string)=>void;onNotice:(message:string)=>void};
const priorities=['low','medium','high','urgent'];
async function api<T>(url:string,csrf:string,options:RequestInit={}):Promise<T>{
 const response=await fetch(url,{...options,credentials:'same-origin',headers:{
  ...(options.body?{'Content-Type':'application/json'}:{}),
  ...(options.method&&options.method!=='GET'?{'X-CSRF-Token':csrf}:{}),...options.headers}});
 const body=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(body.error||'Request failed ('+response.status+')');
 return body as T;
}
export function FormConnections({wid,csrf,role,form,onError,onNotice}:Props){
 const [saved,setSaved]=useState<Connection|null>(null);
 const [draft,setDraft]=useState<Config|null>(null);
 const [members,setMembers]=useState<Member[]>([]);
 const [workItems,setWorkItems]=useState<WorkItem[]>([]);
 const [samples,setSamples]=useState<Record<string,unknown>>({});
 const [preview,setPreview]=useState<unknown|null>(null);
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [dirty,setDirty]=useState(false);
 const [reload,setReload]=useState(0);
 const base='/api/w/'+wid+'/forms/'+form.id+'/connections';
 const eligibleMembers=members.filter(member=>member.role!=='viewer');
 const eligibleText=form.fields.filter(field=>['text','textarea','select','radio'].includes(field.type));
 const eligibleChoice=form.fields.filter(field=>['select','radio'].includes(field.type));
 const eligibleDate=form.fields.filter(field=>field.type==='date');
 const problems=draft?connectionIssues(draft,form.fields):[];
 useEffect(()=>{
  let live=true;setLoading(true);setSaved(null);setDraft(null);setPreview(null);setDirty(false);
  if(!isAdministrator(role)){setLoading(false);return}
  Promise.all([api<Connection>(base,csrf),api<Member[]>('/api/w/'+wid+'/members',csrf),
   api<WorkItem[]>('/api/w/'+wid+'/work-items',csrf)])
   .then(([connection,team,items])=>{
    if(!live)return;
    setSaved(connection);setDraft(normalizeConnection(connection.config) as Config);
    setMembers(team);setWorkItems(items);
   }).catch(error=>{if(live)onError((error as Error).message)})
   .finally(()=>{if(live)setLoading(false)});
  return ()=>{live=false};
 },[base,wid,csrf,role,reload,onError]);
 const changed=(next:Config)=>{setDraft(next);setDirty(true);setPreview(null)};
 const patch=(section:'work_item'|'task'|'calendar',part:Record<string,unknown>)=>{
  if(!draft)return;
  changed(updateConnectionSection(draft,section,part) as Config);
 };
 const fieldSelect=(label:string,types:string[],value:string,onChange:(value:string)=>void)=>
  <label key={label}>{label}<select aria-label={label} value={value} onChange={e=>onChange(e.target.value)}>
   <option value="">Not mapped</option>
   {form.fields.filter(field=>types.includes(field.type)).map(field=>
    <option key={field.id} value={field.id}>{field.label}</option>)}
  </select></label>;
 const save=()=>{
  if(!draft||busy)return;
  if(problems.length){onError('Resolve connection issues: '+problems.join('; '));return}
  if(draft.enabled&&!saved?.active&&
   !window.confirm('Enable this form connection? Future submitted forms may create Work Items, tasks or calendar events.'))return;
  void (async()=>{
   setBusy(true);onError('');
   try{
    const result=await api<Connection>(base,csrf,{method:'PATCH',body:JSON.stringify(draft)});
    setSaved(result);setDraft(normalizeConnection(result.config) as Config);
    setDirty(false);setPreview(null);
    onNotice(result.active?'Form connection published and active.':'Form connection saved in inactive state.');
   }catch(error){onError((error as Error).message)}
   finally{setBusy(false)}
  })();
 };
 const simulate=()=>{
  if(!draft||busy)return;
  if(problems.length){onError('Resolve connection issues before previewing.');return}
  void (async()=>{
   setBusy(true);onError('');
   try{
    const result=await api<unknown>(base+'/preview',csrf,{
     method:'POST',body:JSON.stringify({config:draft,answers:samples})});
    setPreview(result);onNotice('Read-only connection preview completed; no records were created.');
   }catch(error){onError((error as Error).message)}
   finally{setBusy(false)}
  })();
 };
 if(!isAdministrator(role))return <p role="alert">Form connections require administrator access.</p>;
 if(loading||!draft)return <Card className="wind-surface" data-surface="admin-form-connections">
  <p role="status">Loading existing form connection…</p></Card>;
 return <div className="wind-studio" data-surface="admin-form-connections">
  <Card className="wind-surface">
   <div className="wind-section-head"><div><h2><Cable size={18}/> Form Connections: {form.name}</h2>
    <p>Map submitted form data to existing Work Items, tasks and calendar actions. All changes use the governed workflow API.</p></div>
    <div className="wind-actions">
     <Badge variant={saved?.active?'success':'secondary'}>{saved?.active?'Active':'Inactive'}</Badge>
     <Button size="sm" variant="outline" disabled={busy} onClick={()=>setReload(n=>n+1)}><RefreshCw size={15}/> Reload</Button>
     <Button size="sm" variant="outline" disabled={busy||problems.length>0} onClick={simulate}>
      <ArrowRight size={15}/> Preview mapping</Button>
     <Button size="sm" disabled={busy||!dirty||problems.length>0} onClick={save}><Save size={15}/> Save connections</Button>
    </div>
   </div>
   <label className="wind-inline"><input type="checkbox" checked={draft.enabled}
    onChange={e=>changed({...draft,enabled:e.target.checked})}/> Enable on future form submissions</label>
   <p className="wind-note">Managed workflow: {saved?.workflow_id?'#'+saved.workflow_id:'not created'}.
    {form.status!=='published'?' The form must be published before this connection can activate.':''}
    {' '}Existing generated records are never retroactively changed.</p>
   {problems.length>0&&<p role="status" className="wind-note">{problems.join('; ')}</p>}
  </Card>
  <div className="wind-connection-grid">
   <Card className="wind-surface">
    <h3>Work Item destination</h3>
    <label className="wind-inline"><input type="checkbox" checked={draft.work_item.enabled}
     onChange={e=>patch('work_item',{enabled:e.target.checked})}/> Create Work Item</label>
    {fieldSelect('Work Item title field',['text','textarea','select','radio'],draft.work_item.title_field,
     value=>patch('work_item',{title_field:value}))}
    {fieldSelect('Work Item description field',['text','textarea'],draft.work_item.description_field,
     value=>patch('work_item',{description_field:value}))}
    {!draft.work_item.enabled&&draft.task.enabled&&<label>Attach task to existing Work Item
     <select value={draft.work_item.existing_id||''} onChange={e=>patch('work_item',{
      existing_id:e.target.value?Number(e.target.value):null})}>
      <option value="">No Work Item</option>
      {workItems.map(item=><option value={item.id} key={item.id}>{item.name}</option>)}
     </select></label>}
   </Card>
   <Card className="wind-surface">
    <h3>Task destination</h3>
    <label className="wind-inline"><input type="checkbox" checked={draft.task.enabled}
     onChange={e=>patch('task',{enabled:e.target.checked})}/> Create task</label>
    {fieldSelect('Task title field',['text','textarea','select','radio'],draft.task.title_field,
     value=>patch('task',{title_field:value}))}
    {fieldSelect('Task due date field',['date'],draft.task.due_date_field,
     value=>patch('task',{due_date_field:value}))}
    {fieldSelect('Task priority choice field',['select','radio'],draft.task.priority_field,
     value=>patch('task',{priority_field:value}))}
    <label>Default task priority<select value={draft.task.priority_default}
     onChange={e=>patch('task',{priority_default:e.target.value})}>
     {priorities.map(value=><option value={value} key={value}>{value}</option>)}
    </select></label>
    {draft.task.priority_field&&<section className="wind-mapping-options" aria-label="Priority option mappings">
     <h4>Priority choices</h4>
     {(eligibleChoice.find(field=>field.id===draft.task.priority_field)?.options||[]).map(option=>
      <label key={option}>{option}<select value={draft.task.priority_map[option]||''}
       onChange={e=>{try{changed(setPriorityMapping(draft,form.fields,option,e.target.value) as Config)}
        catch(error){onError((error as Error).message)}}}>
       <option value="">Use default</option>
       {priorities.map(priority=><option key={priority} value={priority}>{priority}</option>)}
      </select></label>)}
    </section>}
    <label>Assignee mode<select value={draft.task.assignee_mode}
     onChange={e=>patch('task',{assignee_mode:e.target.value})}>
     <option value="none">Unassigned</option><option value="submitter">Form submitter</option>
     <option value="fixed">Fixed member</option><option value="field">From choice field</option>
    </select></label>
    {draft.task.assignee_mode==='fixed'&&<label>Fixed assignee<select value={draft.task.assignee_id||''}
     onChange={e=>patch('task',{assignee_id:e.target.value?Number(e.target.value):null})}>
     <option value="">Choose member</option>
     {eligibleMembers.map(member=><option key={member.id} value={member.id}>{member.name}</option>)}
    </select></label>}
    {draft.task.assignee_mode==='field'&&<>
     {fieldSelect('Assignee choice field',['select','radio'],draft.task.assignee_field,
      value=>patch('task',{assignee_field:value}))}
     {(eligibleChoice.find(field=>field.id===draft.task.assignee_field)?.options||[]).map(option=>
      <label key={option}>Assignee for {option}<select value={draft.task.assignee_map[option]||''}
       onChange={e=>{try{changed(setAssigneeMapping(draft,form.fields,option,
         e.target.value?Number(e.target.value):null) as Config)}
        catch(error){onError((error as Error).message)}}}>
       <option value="">Unassigned</option>
       {eligibleMembers.map(member=><option key={member.id} value={member.id}>{member.name}</option>)}
      </select></label>)}
    </>}
   </Card>
   <Card className="wind-surface">
    <h3>Calendar destination</h3>
    <label className="wind-inline"><input type="checkbox" checked={draft.calendar.enabled}
     onChange={e=>patch('calendar',{enabled:e.target.checked})}/> Create calendar event</label>
    {fieldSelect('Calendar title field',['text','textarea','select','radio'],draft.calendar.title_field,
     value=>patch('calendar',{title_field:value}))}
    {fieldSelect('Calendar date field',['date'],draft.calendar.date_field,
     value=>patch('calendar',{date_field:value}))}
    <label>Calendar start time<Input type="time" value={draft.calendar.start_time}
     onChange={e=>patch('calendar',{start_time:e.target.value})}/></label>
    <label>Calendar end time<Input type="time" value={draft.calendar.end_time}
     onChange={e=>patch('calendar',{end_time:e.target.value})}/></label>
   </Card>
   <Card className="wind-surface">
    <h3>Dry-run sample values</h3>
    <p className="quiet">Optional example values for mapping preview. No operational records are written.</p>
    {form.fields.filter(field=>field.type!=='file').map(field=><label key={field.id}>
     {field.label}{field.type==='checkbox'?
      <select value={String(samples[field.id]??'false')}
       onChange={e=>setSamples(prev=>({...prev,[field.id]:e.target.value==='true'}))}>
       <option value="false">No</option><option value="true">Yes</option></select>:
      ['select','radio'].includes(field.type)?
      <select value={String(samples[field.id]||'')} onChange={e=>setSamples(prev=>({...prev,[field.id]:e.target.value}))}>
       <option value="">No sample</option>
       {(field.options||[]).map(value=><option key={value} value={value}>{value}</option>)}
      </select>:
      <Input type={field.type==='date'?'date':'text'} value={String(samples[field.id]||'')}
       onChange={e=>setSamples(prev=>({...prev,[field.id]:e.target.value}))}/>}
    </label>)}
   </Card>
  </div>
  {preview!==null&&<Card className="wind-surface" data-surface="form-connection-preview">
   <h3>Connection preview · no mutations</h3>
   <pre className="wind-rule-preview">{JSON.stringify(preview,null,2)}</pre>
  </Card>}
 </div>;
}
