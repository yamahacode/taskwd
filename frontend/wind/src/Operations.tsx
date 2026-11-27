import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { ArrowLeft, ArrowRight, Check, ClipboardList, FileText, RefreshCw } from 'lucide-react';
import { canStartProcess, isAdministrator } from './model.mjs';
import { cleanFormAnswers, fieldsInStage } from './formSubmissionModel.mjs';

type Step = { key:string; title:string; type:string; form_id?:number; required_fields?:string[] };
type Definition = { id:number; published_version:number; draft?:{name:string}; definition?:{name:string;steps:Step[]} };
type Instance = { id:number; definition_id:number; process_name:string; status:string; version:number; current_step_key:string; created_at:string };
type Detail = Instance & { started_by:number; definition:{name:string;steps:Step[]};
  task_links:{id:number;step_instance_id:number;task_id:number;assigned_to:number|null;task_status:string}[];
  step_instances:{id:number;step_key:string;status:string}[];
  events:{id:number;event_type:string;created_at:string}[] };
type Field = { id:string; label:string; type:string; required:boolean; step_id?:string; options?:string[]; show_if?:{field?:string;equals?:unknown;not_equals?:unknown;all?:Field['show_if'][];any?:Field['show_if'][]}|null };
type Form = { id:number; name:string; status:string; description?:string; version?:number;
  fields:Field[]; steps?:{id:string;title:string;description?:string}[]; submit_roles?:string[]; submitted_id?:number|null;
  autofill?:{collection_id:number;lookup_form_field:string;lookup_record_field:string;field_map:Record<string,string>}|null };
type Props = { mode:'processes'|'forms'; wid:number; csrf:string; role:string; userId:number;
  definitions:Definition[]; forms:Form[]; onChanged:()=>Promise<void>; onError:(message:string)=>void; onNotice:(message:string)=>void };

async function api<T>(url:string, csrf:string, options:RequestInit={}):Promise<T> {
  const method=options.method||'GET';
  const response=await fetch(url,{...options,credentials:'same-origin',headers:{
    ...(options.body?{'Content-Type':'application/json'}:{}),
    ...(method!=='GET'?{'X-CSRF-Token':csrf}:{}),...options.headers}});
  const body=await response.json().catch(()=>({}));
  if(!response.ok) throw new Error(body.error||'Request failed ('+response.status+')');
  return body as T;
}
const key=()=>crypto.randomUUID();

function AnswerFields({fields,answers,onChange,onUpload,disabled=false}:{fields:Field[];answers:Record<string,unknown>;
  onChange:(answers:Record<string,unknown>)=>void;onUpload:(fieldId:string,file:File)=>Promise<void>;disabled?:boolean}) {
  const update=(id:string,value:unknown)=>onChange({...answers,[id]:value});
  return <div className="wind-form wind-fields">
    {fields.map(field=><label key={field.id}>
      {field.label}{field.required?' *':''}
      {field.type==='textarea' ? <textarea value={String(answers[field.id]??'')}
        onChange={e=>update(field.id,e.target.value)} required={field.required} disabled={disabled}/> :
      field.type==='select' ? <select aria-label={field.label} value={String(answers[field.id]??'')}
        onChange={e=>update(field.id,e.target.value)} required={field.required} disabled={disabled}>
        <option value="">Choose…</option>{(field.options||[]).map(option=><option key={option} value={option}>{option}</option>)}
      </select> :
      field.type==='radio' ? <span className="wind-radio-options">
        {(field.options||[]).map(option=><span key={option}><input name={field.id} type="radio"
          value={option} disabled={disabled} checked={answers[field.id]===option}
          onChange={()=>update(field.id,option)} required={field.required}/>{option}</span>)}</span> :
      field.type==='checkbox' ? <input type="checkbox" checked={answers[field.id]===true}
        onChange={e=>update(field.id,e.target.checked)} required={field.required} disabled={disabled}/> :
      field.type==='file' ? <>
        <input type="file" accept=".pdf,.png,.jpg,.jpeg,.txt" disabled={disabled}
          required={field.required&&typeof answers[field.id]!=='number'}
          onChange={e=>{const file=e.target.files?.[0];if(file)void onUpload(field.id,file)}}/>
        {typeof answers[field.id]==='number'&&<small className="wind-note">File uploaded and linked to this submission.</small>}
      </> :
      <Input type={['number','email','date'].includes(field.type)?field.type:'text'}
        value={String(answers[field.id]??'')} onChange={e=>update(field.id,e.target.value)}
        required={field.required} disabled={disabled}/>}
    </label>)}
  </div>;
}

export function Operations({mode,wid,csrf,role,userId,definitions,forms,onChanged,onError,onNotice}:Props) {
  const [instances,setInstances]=useState<Instance[]>([]);
  const [selected,setSelected]=useState<Detail|null>(null);
  const [form,setForm]=useState<Form|null>(null);
  const [boundForm,setBoundForm]=useState<Form|null>(null);
  const [answers,setAnswers]=useState<Record<string,unknown>>({});
  const [required,setRequired]=useState<Record<string,string>>({});
  const [lookupValue,setLookupValue]=useState('');
  const [formStage,setFormStage]=useState(0);
  const [busy,setBusy]=useState(false);
  const [loading,setLoading]=useState(false);
  const base='/api/w/'+wid;

  const reload=useCallback(async()=>{
    if(mode!=='processes')return;
    setLoading(true);
    try{setInstances(await api<Instance[]>(base+'/process-instances',csrf));}
    catch(error){onError((error as Error).message)}
    finally{setLoading(false)}
  },[mode,base,csrf,onError]);
  useEffect(()=>{void reload()},[reload]);
  useEffect(()=>{setSelected(null);setForm(null);setBoundForm(null);setAnswers({});setLookupValue('');setFormStage(0)},[wid,mode]);

  const perform=async(fn:()=>Promise<void>)=>{
    setBusy(true);onError('');
    try{await fn();await onChanged();}
    catch(error){onError((error as Error).message)}
    finally{setBusy(false)}
  };
  const openInstance=async(id:number)=>{
    await perform(async()=>{
      const detail=await api<Detail>(base+'/process-instances/'+id,csrf);
      setSelected(detail);setAnswers({});setRequired({});setBoundForm(null);setFormStage(0);
      const step=detail.definition.steps.find(x=>x.key===detail.current_step_key);
      if(detail.status==='active'&&step?.form_id){
        setBoundForm(await api<Form>(base+'/process-instances/'+id+'/form',csrf));
      }
    });
  };
  const start=(definition:Definition)=>perform(async()=>{
    const started=await api<Instance>(base+'/process-instances',csrf,{
      method:'POST',body:JSON.stringify({definition_id:definition.id,idempotency_key:key()})});
    await reload();await openInstance(started.id);onNotice('Process started.');
  });
  const current=selected?.definition.steps.find(step=>step.key===selected.current_step_key);
  const activeStep=selected?.step_instances.find(step=>step.status==='active'&&step.step_key===selected.current_step_key);
  const assigned=selected?.task_links.some(link=>link.step_instance_id===activeStep?.id&&link.assigned_to===userId);
  const canAct=selected?.status==='active'&&role!=='viewer'&&(isAdministrator(role)||assigned);
  const canApprove=canAct&&isAdministrator(role)&&selected?.started_by!==userId;
  const submitForm=(isBound:boolean)=>perform(async()=>{
    if(!form&&!boundForm)return;
    const target=isBound?boundForm!:form!;
    const url=isBound?base+'/process-instances/'+selected!.id+'/form-submissions':base+'/forms/'+target.id+'/submissions';
    const visibleAnswers=cleanFormAnswers(target,answers);
    await api(url,csrf,{method:'POST',body:JSON.stringify(isBound?{answers:visibleAnswers,idempotency_key:key()}:{answers:visibleAnswers})});
    onNotice('Form submitted.');setAnswers({});
    if(isBound){await openInstance(selected!.id)}else setForm(null);
  });
  const advance=(decision:'complete'|'approve'|'reject')=>perform(async()=>{
    if(!selected||!current)return;
    await api(base+'/process-instances/'+selected.id+'/advance',csrf,{
      method:'POST',body:JSON.stringify({expected_step_key:current.key,decision,idempotency_key:key(),data:required})});
    onNotice(decision==='reject'?'Decision recorded.':'Step completed.');
    await reload();await openInstance(selected.id);
  });
  const openForm=(id:number)=>perform(async()=>{
    const result=await api<Form>(base+'/forms/'+id,csrf);setForm(result);setAnswers({});setLookupValue('');setFormStage(0);
  });

  const lookup=()=>perform(async()=>{
    if(!form?.autofill||!lookupValue.trim())throw new Error('Enter the form lookup value.');
    const current=form;
    const result=await api<{answers:Record<string,unknown>;lookup_form_field:string}>(
      base+'/forms/'+current.id+'/autofill',csrf,{
       method:'POST',body:JSON.stringify({lookup_value:lookupValue.trim()})
      });
    setAnswers(previous=>({...previous,[result.lookup_form_field]:lookupValue.trim(),...result.answers}));
    onNotice('Authorized autofill values applied. Review them before submission.');
  });
  const upload=async(isBound:boolean,fieldId:string,file:File)=>{
    await perform(async()=>{
      if(file.size>512*1024)throw new Error('Files must be 512 KB or smaller.');
      if(!['application/pdf','image/png','image/jpeg','text/plain'].includes(file.type))
        throw new Error('Upload a PDF, PNG, JPEG or plain-text file.');
      const bytes=new Uint8Array(await file.arrayBuffer());
      let binary='';
      for(const byte of bytes)binary+=String.fromCharCode(byte);
      const url=isBound?base+'/process-instances/'+selected!.id+'/form-upload':
        base+'/forms/'+form!.id+'/uploads';
      const uploaded=await api<{id:number}>(url,csrf,{method:'POST',
        body:JSON.stringify({field_id:fieldId,filename:file.name,
          content_type:file.type,data_base64:btoa(binary)})});
      setAnswers(previous=>({...previous,[fieldId]:uploaded.id}));
      onNotice('File attached to this form.');
    });
  };
  const currentFormFields=(item:Form)=>fieldsInStage(item,formStage,answers) as Field[];
  const currentFormTitle=(item:Form)=>item.steps?.[formStage]?.title;
  const advanceFormStage=(direction:number,event:React.MouseEvent<HTMLButtonElement>)=>{
    if(direction>0){
      const formElement=event.currentTarget.closest('form');
      if(formElement&&!formElement.reportValidity())return;
    }
    setFormStage(index=>Math.max(0,index+direction));
  };

  if(mode==='forms')return <Card className="wind-surface" data-surface="operator-forms">
    <div className="wind-section-head"><div><h2>Forms available to you</h2>
      <p>Submit published forms. Administrators manage definitions separately.</p></div></div>
    {form ? <section className="wind-detail">
      <Button size="sm" variant="ghost" onClick={()=>{setForm(null);setAnswers({})}}><ArrowLeft size={16}/> All forms</Button>
      <h2>{form.name}</h2><p className="quiet">{form.description}</p>
      {form.autofill&&<div className="wind-autofill-lookup" data-surface="operator-form-autofill">
        <label>Lookup record<Input value={lookupValue} maxLength={200}
          onChange={e=>setLookupValue(e.target.value)} placeholder="Unique record identifier"/></label>
        <Button type="button" size="sm" variant="outline" disabled={busy||!lookupValue.trim()}
         onClick={()=>void lookup()}>Apply autofill</Button>
        <p className="quiet">Only data you are authorized to read may be used. Verify all populated values.</p>
      </div>}
      <form onSubmit={e=>{e.preventDefault();void submitForm(false)}}>
        {form.steps?.length?<p className="wind-note">Stage {formStage+1} of {form.steps.length}: {currentFormTitle(form)}</p>:null}
        <AnswerFields fields={currentFormFields(form)} answers={answers} onChange={setAnswers}
          onUpload={(fieldId,file)=>upload(false,fieldId,file)} disabled={busy}/>
        <div className="wind-actions">
          {formStage>0&&<Button type="button" variant="outline" onClick={e=>advanceFormStage(-1,e)}>Previous</Button>}
          {form.steps?.length&&formStage<form.steps.length-1?
            <Button type="button" onClick={e=>advanceFormStage(1,e)}>Next stage <ArrowRight size={15}/></Button>:
            <Button type="submit" disabled={busy||role==='viewer'}>Submit form</Button>}
        </div>
      </form>
    </section>:
    forms.filter(item=>item.status==='published'&&(!item.submit_roles||item.submit_roles.includes(role)))
      .map(item=><div className="wind-register-row" key={item.id}>
        <FileText size={18}/><div><strong>{item.name}</strong><small>Published v{item.version||1}</small></div>
        <Button size="sm" variant="outline" disabled={busy||role==='viewer'} onClick={()=>void openForm(item.id)}>Open <ArrowRight size={15}/></Button>
      </div>)}
    {!form&&!forms.some(item=>item.status==='published'&&(!item.submit_roles||item.submit_roles.includes(role)))&&
      <div className="wind-empty"><FileText size={24}/><strong>No available forms</strong><span>Published forms will appear here.</span></div>}
  </Card>;

  return <div className="wind-operation-grid" data-surface="operator-processes">
    <Card className="wind-surface">
      <div className="wind-section-head"><div><h2>Start a process</h2><p>Choose an available published process.</p></div></div>
      {definitions.filter(item=>item.published_version>0).map(item=><div className="wind-register-row" key={item.id}>
        <ClipboardList size={18}/><div><strong>{item.definition?.name||item.draft?.name||'Process '+item.id}</strong>
        <small>Published version {item.published_version}</small></div>
        <Button size="xs" disabled={busy||!canStartProcess(role,item)} onClick={()=>void start(item)}>Start</Button>
      </div>)}
      {!definitions.some(item=>item.published_version>0)&&<p className="quiet">No published processes are available.</p>}
    </Card>
    <Card className="wind-surface">
      <div className="wind-section-head"><div><h2>Process instances</h2><p>Track work and decisions.</p></div>
        <Button size="xs" variant="ghost" onClick={()=>void reload()} disabled={loading}><RefreshCw size={15}/> Refresh</Button></div>
      {instances.map(item=><div className="wind-register-row" key={item.id}>
        <div><strong>{item.process_name}</strong><small>#{item.id} · {item.current_step_key} · v{item.version}</small></div>
        <Badge variant={item.status==='completed'?'success':'secondary'}>{item.status}</Badge>
        <Button size="xs" variant="outline" onClick={()=>void openInstance(item.id)}>View</Button>
      </div>)}
      {!instances.length&&<div className="wind-empty"><ClipboardList size={24}/><strong>No process instances</strong><span>Start a published process to begin.</span></div>}
    </Card>
    {selected&&<Card className="wind-surface wind-detail wind-operation-full" data-surface="process-execution">
      <div className="wind-section-head"><div><h2>{selected.definition.name}</h2>
        <p>Instance #{selected.id} · Version {selected.version} · {selected.status}</p></div>
        <Button size="xs" variant="ghost" onClick={()=>{setSelected(null);setBoundForm(null)}}>Close</Button></div>
      <ol className="wind-step-list">{selected.definition.steps.map(step=><li key={step.key}
        aria-current={step.key===selected.current_step_key?'step':undefined}>
          <span>{step.title}</span><small>{step.type}</small>
        </li>)}</ol>
      {selected.status==='active'&&current&&<div className="wind-step-action">
        <h3>Current step: {current.title}</h3>
        {boundForm&&!boundForm.submitted_id&&<form onSubmit={e=>{e.preventDefault();void submitForm(true)}}>
          <p className="quiet">Submit the version-pinned form before completing this step.</p>
          {boundForm.steps?.length?<p className="wind-note">Stage {formStage+1} of {boundForm.steps.length}: {currentFormTitle(boundForm)}</p>:null}
          <AnswerFields fields={currentFormFields(boundForm)} answers={answers} onChange={setAnswers}
            onUpload={(fieldId,file)=>upload(true,fieldId,file)} disabled={busy||!canAct}/>
          <div className="wind-actions">
            {formStage>0&&<Button type="button" variant="outline" onClick={e=>advanceFormStage(-1,e)}>Previous</Button>}
            {boundForm.steps?.length&&formStage<boundForm.steps.length-1?
              <Button type="button" disabled={!canAct} onClick={e=>advanceFormStage(1,e)}>Next stage <ArrowRight size={15}/></Button>:
              <Button type="submit" disabled={busy||!canAct}>Submit step form</Button>}
          </div>
        </form>}
        {boundForm?.submitted_id&&<p className="wind-note"><Check size={15}/> Required form submitted (#{boundForm.submitted_id}).</p>}
        {(current.required_fields||[]).filter(name=>!boundForm).map(name=><label className="wind-field" key={name}>
          {name}<Input value={required[name]||''} onChange={e=>setRequired({...required,[name]:e.target.value})}/>
        </label>)}
        <div className="wind-actions">
          {current.type==='approval'?<>
            <Button disabled={busy||!canApprove} onClick={()=>void advance('approve')}>Approve</Button>
            <Button variant="outline" disabled={busy||!canApprove} onClick={()=>void advance('reject')}>Reject</Button>
            {!canApprove&&<p className="quiet">Approval requires an independent administrator.</p>}
          </>:<Button disabled={busy||!canAct||(Boolean(boundForm)&&!boundForm?.submitted_id)}
            onClick={()=>void advance('complete')}>Complete step <ArrowRight size={15}/></Button>}
        </div>
      </div>}
      <h3>History</h3><div className="wind-history">{selected.events.map(event=><div key={event.id}>
        <strong>{event.event_type.replaceAll('_',' ')}</strong><small>{event.created_at}</small>
      </div>)}</div>
    </Card>}
  </div>;
}
