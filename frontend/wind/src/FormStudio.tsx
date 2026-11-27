import { useEffect, useState } from 'react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { ArrowDown, ArrowUp, Eye, FileText, Plus, RefreshCw, Save, Send, Trash2, Undo2, Database, ClipboardCheck, Cable } from 'lucide-react';
import { addFormField, addFormStage, formPublishIssues, moveFormField, newFormDraft,
  patchFormField, removeFormField, removeFormStage } from './formDraftModel.mjs';
import { isAdministrator } from './model.mjs';
import { formAdvancedIssues } from './formAuthoringModel.mjs';
import { FormVisibilityEditor } from './FormVisibilityEditor';
import { FormPreview } from './FormPreview';
import { FormResponses } from './FormResponses';
import { FormAutofill, type Autofill, type DataCollection } from './FormAutofill';
import { FormConnections } from './FormConnections';

type FieldType = 'text'|'textarea'|'email'|'number'|'date'|'select'|'radio'|'checkbox'|'file';
type Visibility = {field:string;equals?:string|boolean;not_equals?:string|boolean}|{all:Visibility[]}|{any:Visibility[]}|null;
type Field={id:string;type:FieldType;label:string;help?:string;placeholder?:string;required:boolean;
 options?:string[];show_if?:Visibility;step_id?:string};
type FormStep={id:string;title:string;description?:string};
type Definition={name:string;description:string;status:string;submit_roles:string[];
 fields:Field[];steps:FormStep[];autofill:Autofill|null};
type RecordForm=Definition&{id:number;version:number;submission_count?:number};
type FormItem={id:number;name:string;status:string;version?:number};
type Pending={base_version:number;definition:Definition};
type FormHistory={version:number;published_by:number;created_at:string;definition_json:string};
type Impact={blocked:boolean;blockers:string[];breaking_fields:string[];pending_workflow_jobs:number;checks:string[]};
type Props={wid:number;role:string;csrf:string;forms:FormItem[];onChanged:()=>Promise<void>;
  onError:(message:string)=>void;onNotice:(message:string)=>void};

const TYPES:FieldType[]=['text','textarea','email','number','date','select','radio','checkbox','file'];
const CHOICES=new Set<FieldType>(['select','radio']);
const ROLES=['owner','admin','member'];
async function api<T>(path:string,csrf:string,init:RequestInit={}):Promise<T>{
 const response=await fetch(path,{credentials:'same-origin',...init,headers:{
   ...(init.body?{'Content-Type':'application/json'}:{}),
   ...(init.method&&init.method!=='GET'?{'X-CSRF-Token':csrf}:{}),...init.headers}});
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.error||'Request failed ('+response.status+')');
 return data as T;
}
function definitionOf(form:RecordForm):Definition{
 return {name:form.name,description:form.description||'',status:form.status,
  submit_roles:form.submit_roles||ROLES,fields:form.fields||[],steps:form.steps||[],autofill:form.autofill||null};
}
export function FormStudio({wid,role,csrf,forms,onChanged,onError,onNotice}:Props) {
 const [live,setLive]=useState<RecordForm|null>(null);
 const [draft,setDraft]=useState<Definition|null>(null);
 const [fieldId,setFieldId]=useState<string|null>(null);
 const [busy,setBusy]=useState(false);
 const [dirty,setDirty]=useState(false);
 const [publishImpact,setPublishImpact]=useState<Impact|null>(null);
 const [history,setHistory]=useState<FormHistory[]>([]);
 const [newType,setNewType]=useState<FieldType>('text');
 const [targetStage,setTargetStage]=useState('');
 const [versionsVisible,setVersionsVisible]=useState(false);
 const [preview,setPreview]=useState(false);
 const [showResponses,setShowResponses]=useState(false);
 const [showAutofill,setShowAutofill]=useState(false);
 const [showConnections,setShowConnections]=useState(false);
 const [collections,setCollections]=useState<DataCollection[]>([]);
 const field=draft?.fields.find(x=>x.id===fieldId);
 const pendingProblems=draft?[...formPublishIssues(draft),...formAdvancedIssues(draft,collections)]:[];
 const base='/api/w/'+wid;
 const admin=isAdministrator(role);
 useEffect(()=>{
  setLive(null);setDraft(null);setFieldId(null);setDirty(false);setPublishImpact(null);
  setPreview(false);setShowResponses(false);setShowAutofill(false);setShowConnections(false);setCollections([]);
 },[wid]);
 useEffect(()=>{
  let live=true;
  if(!admin)return;
  api<{collections:DataCollection[]}>('/api/w/'+wid+'/data-setup',csrf)
   .then(result=>{if(live)setCollections(result.collections||[])})
   .catch(error=>{if(live)onError((error as Error).message)});
  return ()=>{live=false};
 },[wid,csrf,admin,onError]);
 const update=(definition:Definition)=>{setDraft(definition);setDirty(true);setPublishImpact(null)};
 const failure=(error:unknown)=>onError(error instanceof Error?error.message:'Form Builder action failed');
 const execute=async(fn:()=>Promise<void>)=>{
  setBusy(true);onError('');
  try{await fn()}catch(error){failure(error)}finally{setBusy(false)}
 };
 const open=async(id:number)=>{
  await execute(async()=>{
   const [saved,pending,versions]=await Promise.all([
    api<RecordForm>(base+'/forms/'+id,csrf),
    api<Pending|null>('/api/forms/'+id+'/draft',csrf),
    api<FormHistory[]>('/api/forms/'+id+'/versions',csrf)]);
   setLive(saved);setDraft(pending?.definition||definitionOf(saved));setHistory(versions);
   setDirty(false);setPublishImpact(null);setVersionsVisible(false);
   setPreview(false);setShowResponses(false);setShowAutofill(false);setShowConnections(false);
   setFieldId((pending?.definition||saved).fields?.[0]?.id||null);
   setTargetStage((pending?.definition||saved).steps?.[0]?.id||'');
  });
 };
 const create=()=>execute(async()=>{
  const data=await api<{id:number}>(base+'/forms',csrf,{
   method:'POST',body:JSON.stringify(newFormDraft('New internal form'))});
  await onChanged();
  const saved=await api<RecordForm>(base+'/forms/'+data.id,csrf);
  setLive(saved);setDraft(definitionOf(saved));setHistory([]);setFieldId(null);
  setDirty(false);setPublishImpact(null);setPreview(false);setShowResponses(false);
  setShowAutofill(false);setShowConnections(false);onNotice('Form created. Add fields to the draft.');
 });
 const save=()=>execute(async()=>{
  if(!live||!draft)return;
  const result=await api<{definition:Definition}>('/api/forms/'+live.id+'/draft',csrf,{
   method:'POST',body:JSON.stringify(draft)});
  setDraft(result.definition);setDirty(false);setPublishImpact(null);
  await onChanged();onNotice('Draft saved. Published form is unchanged.');
 });
 const review=()=>execute(async()=>{
  if(!live||!draft)return;
  const issues=[...formPublishIssues(draft),...formAdvancedIssues(draft,collections)];
  if(issues.length)throw new Error(issues.join(' '));
  const candidate={...draft,status:'published'};
  const saved=await api<{definition:Definition}>('/api/forms/'+live.id+'/draft',csrf,{
   method:'POST',body:JSON.stringify(candidate)});
  const impact=await api<Impact>('/api/forms/'+live.id+'/impact',csrf,{
   method:'POST',body:JSON.stringify(saved.definition)});
  setDraft(saved.definition);setDirty(false);setPublishImpact(impact);
  if(impact.blocked)throw new Error('Publication blocked: '+impact.blockers.join('; '));
  onNotice('Publication checks passed. The live form has not changed.');
 });
 const publish=()=>execute(async()=>{
  if(!live||!draft||dirty||!publishImpact||publishImpact.blocked)return;
  if(!window.confirm('Publish this form version to authorized workspace members?'))return;
  await api('/api/forms/'+live.id+'/publish',csrf,{
   method:'POST',body:JSON.stringify({expected_version:live.version})});
  await onChanged();onNotice('Form published. Earlier submissions remain versioned.');
  await open(live.id);
 });
 const rollback=(version:number)=>execute(async()=>{
  if(!live)return;
  if(!window.confirm('Restore version '+version+' as a NEW form version? Existing submissions stay unchanged.'))return;
  await api('/api/forms/'+live.id+'/rollback',csrf,{
   method:'POST',body:JSON.stringify({version})});
  await onChanged();onNotice('Earlier definition restored as a new version.');
  await open(live.id);
 });
 const changeField=(patch:Partial<Field>)=>{
  if(!draft||!fieldId)return;
  update(patchFormField(draft,fieldId,patch) as Definition);
 };
 const addField=()=>{
  if(!draft)return;
  try{
   const result=addFormField(draft,newType,targetStage||undefined) as Definition;
   update(result);setFieldId(result.fields.find(x=>!draft.fields.some(y=>y.id===x.id))?.id||null);
  }catch(error){failure(error)}
 };
 const removeField=()=>{
  if(!draft||!fieldId||!window.confirm('Remove this field from the new draft? Existing published forms and responses will not change.'))return;
  update(removeFormField(draft,fieldId) as Definition);setFieldId(null);
 };
 const archive=()=>execute(async()=>{
  if(!live||!window.confirm('Archive this form? It will no longer accept new submissions, but saved responses and historic process snapshots remain.'))return;
  await api(base+'/forms/'+live.id,csrf,{method:'PATCH',body:JSON.stringify({status:'archived'})});
  await onChanged();onNotice('Form archived. Historical submissions were retained.');
  await open(live.id);
 });
 const discardDraft=()=>execute(async()=>{
  if(!live||!window.confirm('Discard the saved unpublished form draft and reload the live version?'))return;
  await api('/api/forms/'+live.id+'/draft',csrf,{method:'DELETE'});
  await open(live.id);onNotice('Unpublished form draft discarded.');
 });
 const deleteForm=()=>execute(async()=>{
  if(!live||!window.confirm('Delete this form permanently? Forms with responses, active mappings or process dependencies are protected by the server.'))return;
  await api(base+'/forms/'+live.id,csrf,{method:'DELETE'});
  setLive(null);setDraft(null);setPreview(false);setShowResponses(false);
  await onChanged();onNotice('Unused form deleted.');
 });
 const changeStage=(id:string,patch:Partial<FormStep>)=>{
  if(!draft)return;
  update({...draft,steps:draft.steps.map(s=>s.id===id?{...s,...patch}:s)});
 };
 if(!admin)return <p role="alert">Form Builder requires administrator permissions.</p>;
 return <div className="wind-studio" data-surface="admin-form-builder">
  <Card className="wind-surface">
   <div className="wind-section-head"><div><h2>Form Builder</h2>
    <p>Create internal forms and prepare published versions with compatibility checks.</p></div>
    <Button size="sm" onClick={()=>void create()} disabled={busy}><Plus size={16}/> New form</Button>
   </div>
   <div className="wind-studio-register" aria-label="Available forms">
    {forms.map(item=><Button key={item.id} size="sm" disabled={busy}
      variant={live?.id===item.id?'default':'outline'}
      onClick={()=>{if(dirty&&!window.confirm('Discard unsaved edits?'))return;void open(item.id)}}>
     {item.name} <Badge variant={item.status==='published'?'success':'secondary'}>{item.status}</Badge>
    </Button>)}
   </div>
  </Card>
  {!draft||!live?<Card className="wind-surface wind-empty">
   <FileText size={24}/><strong>Select or create a form</strong>
   <span>Draft editing is restricted to workspace administrators.</span>
  </Card>:<>
   <Card className="wind-surface">
    <div className="wind-section-head"><div><h2>{draft.name}</h2>
     <p>Live version {live.version} · {live.status}. Edits remain private until published.</p></div>
     <div className="wind-actions">
      <Button size="sm" variant="outline" disabled={busy||!dirty} onClick={()=>void save()}><Save size={16}/> Save draft</Button>
      <Button size="sm" variant="outline" disabled={busy||Boolean(pendingProblems.length)}
        onClick={()=>void review()}><RefreshCw size={16}/> Review publish</Button>
      <Button size="sm" disabled={busy||dirty||!publishImpact||publishImpact.blocked} onClick={()=>void publish()}><Send size={16}/> Publish</Button>
      <Button size="sm" variant="outline" onClick={()=>setVersionsVisible(!versionsVisible)}><Undo2 size={16}/> History</Button>
      <Button size="sm" variant="outline" onClick={()=>setPreview(value=>!value)}><Eye size={15}/> Preview</Button>
      <Button size="sm" variant="outline" onClick={()=>setShowResponses(value=>!value)}><ClipboardCheck size={15}/> Responses</Button>
      <Button size="sm" variant="outline" onClick={()=>setShowAutofill(value=>!value)}><Database size={15}/> Autofill</Button>
      <Button size="sm" variant="outline" onClick={()=>setShowConnections(value=>!value)}><Cable size={15}/> Connections</Button>
     </div></div>
    <div className="wind-studio-fields">
     <label>Form name<Input value={draft.name} onChange={e=>update({...draft,name:e.target.value})}/></label>
     <label>Description<Input value={draft.description||''} onChange={e=>update({...draft,description:e.target.value})}/></label>
    </div>
    <fieldset className="wind-role-choices"><legend>Who may submit?</legend>
     {ROLES.map(name=><label key={name}><input type="checkbox" checked={draft.submit_roles.includes(name)}
      onChange={e=>{const roles=e.target.checked?[...draft.submit_roles,name]:draft.submit_roles.filter(r=>r!==name);
       update({...draft,submit_roles:roles})}}/>{name}</label>)}
    </fieldset>
    {pendingProblems.length>0&&<div className="wind-note" role="status">To publish: {pendingProblems.join(' ')}</div>}
    {publishImpact&&<div className="wind-note" role="status">
      {publishImpact.blocked?'Publication blocked: '+publishImpact.blockers.join('; '):'Compatibility checks passed.'}
      {' '}Pending workflow jobs: {publishImpact.pending_workflow_jobs}.
     </div>}
    <div className="wind-actions">
      {live.status!=='archived'&&<Button size="xs" variant="outline" disabled={busy} onClick={()=>void archive()}>Archive form</Button>}
      <Button size="xs" variant="outline" disabled={busy} onClick={()=>void discardDraft()}>Discard saved draft</Button>
      {live.status!=='published'&&<Button size="xs" variant="outline" disabled={busy} onClick={()=>void deleteForm()}><Trash2 size={14}/> Delete unused form</Button>}
    </div>
    {versionsVisible&&<section className="wind-history" aria-label="Form version history">
      {history.map(item=><div key={item.version}><strong>Version {item.version}</strong>
        <small>{item.created_at}</small>
        <Button variant="outline" size="xs" onClick={()=>void rollback(item.version)} disabled={busy}>Restore as new version</Button>
       </div>)}
      {!history.length&&<p>No prior version history.</p>}
     </section>}
   </Card>
   {preview&&<FormPreview definition={draft} onClose={()=>setPreview(false)}/>}
   {showResponses&&<FormResponses key={wid+'-'+live.id} wid={wid} formId={live.id} csrf={csrf} role={role}
      onError={onError} onNotice={onNotice}/>}
   {showAutofill&&<FormAutofill fields={draft.fields} config={draft.autofill} collections={collections}
      onError={onError} onChange={value=>update({...draft,autofill:value})}/>}
   {showConnections&&<><p className="wind-note">Connections apply to the currently live form definition.
     Save and publish outstanding draft changes before using new fields in mappings.</p>
     <FormConnections key={'connection-'+wid+'-'+live.id} wid={wid} csrf={csrf} role={role}
      form={live} onError={onError} onNotice={onNotice}/></>}
   <div className="wind-studio-workspace">
    <Card className="wind-surface">
     <div className="wind-section-head"><div><h2>Fields and stages</h2>
       <p>Up to 35 fields across eight stages. Field keys stay stable across revisions.</p></div></div>
     <div className="wind-actions">
      <label className="wind-inline">Field type<select aria-label="New field type" value={newType}
        onChange={e=>setNewType(e.target.value as FieldType)}>{TYPES.map(type=><option key={type} value={type}>{type}</option>)}</select></label>
      {draft.steps.length>0&&<label className="wind-inline">Stage<select aria-label="New field stage"
        value={targetStage||draft.steps[0].id} onChange={e=>setTargetStage(e.target.value)}>
        {draft.steps.map(step=><option key={step.id} value={step.id}>{step.title}</option>)}</select></label>}
      <Button size="sm" variant="outline" disabled={draft.fields.length>=35} onClick={addField}><Plus size={16}/> Add field</Button>
      <Button size="sm" variant="outline" disabled={draft.steps.length>=8} onClick={()=>{
       try{const result=addFormStage(draft) as Definition;
        update(result);setTargetStage(result.steps.at(-1)?.id||'');}catch(error){failure(error)}
       }}><Plus size={16}/> Add stage</Button>
     </div>
     {draft.steps.length===0?
      <div className="wind-field-stack">{draft.fields.map((item,index)=><div className="wind-field-item" key={item.id}>
       <Button size="sm" variant={fieldId===item.id?'default':'outline'} onClick={()=>setFieldId(item.id)}>
        {item.label} <small>{item.type}</small></Button>
       <Button size="xs" variant="ghost" aria-label={'Move '+item.label+' up'} disabled={index===0}
        onClick={()=>update(moveFormField(draft,item.id,-1) as Definition)}><ArrowUp size={14}/></Button>
       <Button size="xs" variant="ghost" aria-label={'Move '+item.label+' down'} disabled={index===draft.fields.length-1}
        onClick={()=>update(moveFormField(draft,item.id,1) as Definition)}><ArrowDown size={14}/></Button>
      </div>)}</div>:
      draft.steps.map(step=><section key={step.id} className="wind-stage-section">
       <div className="wind-section-head">
        <div className="wind-stage-details">
         <label>Stage title<Input value={step.title} onChange={e=>changeStage(step.id,{title:e.target.value})}/></label>
         <label>Stage description<Input value={step.description||''} maxLength={240}
          onChange={e=>changeStage(step.id,{description:e.target.value})}/></label>
        </div>
        <Button variant="ghost" size="xs" aria-label={'Remove stage '+step.title} onClick={()=>{
         if(!window.confirm('Remove this stage and reassign its fields?'))return;
         update(removeFormStage(draft,step.id) as Definition);
         if(targetStage===step.id)setTargetStage('');
        }}><Trash2 size={15}/></Button>
       </div>
       <div className="wind-field-stack">
        {draft.fields.filter(f=>f.step_id===step.id).map((item,index,stageFields)=>
         <div className="wind-field-item" key={item.id}>
          <Button size="sm" variant={fieldId===item.id?'default':'outline'} onClick={()=>setFieldId(item.id)}>
           {item.label} <small>{item.type}</small></Button>
          <Button size="xs" variant="ghost" aria-label={'Move '+item.label+' up'} disabled={index===0}
           onClick={()=>update(moveFormField(draft,item.id,-1) as Definition)}><ArrowUp size={14}/></Button>
          <Button size="xs" variant="ghost" aria-label={'Move '+item.label+' down'} disabled={index===stageFields.length-1}
           onClick={()=>update(moveFormField(draft,item.id,1) as Definition)}><ArrowDown size={14}/></Button>
         </div>)}
        {!draft.fields.some(f=>f.step_id===step.id)&&<p className="quiet">Add a field to this stage before publishing.</p>}
       </div>
      </section>)}
     {!draft.fields.length&&<div className="wind-empty"><FileText size={22}/><strong>No fields yet</strong><span>Choose a type and add your first field.</span></div>}
    </Card>
    <Card className="wind-surface wind-inspector">
     <div className="wind-section-head"><div><h2>Field configuration</h2>
      <p>Changes stay in the unpublished draft.</p></div></div>
     {!field?<p className="quiet">Select a field to edit its properties.</p>:<div className="wind-form">
      <div className="wind-note">Field ID: <code>{field.id}</code></div>
      <label>Label<Input value={field.label} onChange={e=>changeField({label:e.target.value})}/></label>
      <label>Type<select value={field.type} onChange={e=>changeField({type:e.target.value as FieldType})}>
        {TYPES.map(type=><option key={type} value={type}>{type}</option>)}</select></label>
      <label>Help text<Input value={field.help||''} onChange={e=>changeField({help:e.target.value})}/></label>
      <label>Placeholder<Input value={field.placeholder||''} onChange={e=>changeField({placeholder:e.target.value})}/></label>
      <label className="wind-inline"><input type="checkbox" checked={field.required}
       onChange={e=>changeField({required:e.target.checked})}/> Required field</label>
      {CHOICES.has(field.type)&&<label>Options (one per line)
        <textarea value={(field.options||[]).join('\n')} onChange={e=>
         changeField({options:e.target.value.split('\n').map(x=>x.trim()).filter(Boolean)})}/>
       </label>}
      <FormVisibilityEditor form={draft} fieldId={field.id} onChange={definition=>update(definition)}
       onError={onError}/>
      <Button size="sm" variant="outline" onClick={removeField}><Trash2 size={15}/> Remove field</Button>
     </div>}
    </Card>
   </div>
   <p className="wind-note">Definition changes remain draft-only until publication.
    Connections are saved separately through the existing governed mapping API and can be dry-run before activation.</p>
  </>}
 </div>;
}
