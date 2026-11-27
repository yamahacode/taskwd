import { useEffect, useState, type FormEvent } from 'react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { Plus, RefreshCw, Save, ShieldCheck, Trash2 } from 'lucide-react';
import { addWorkflowControl, patchWorkflowControl, removeWorkflowControl,
 compatibleChildWorkflows, setChildInputMapping, setChildOutputMapping,
 removeChildOutputMapping } from './workflowAdvancedModel.mjs';
import { workflowConditionFields } from './workflowDraftModel.mjs';

export type WorkflowControl={key:string;label:string;type:'text'|'number'|'choice';default:string};
export type WorkflowReference={id:number;name:string;trigger:string;custom_controls:WorkflowControl[];
 archived_at?:string|null};
export type OutgoingHook={id:number;name:string;enabled:boolean|number;target_url?:string};
export type WorkflowMember={id:number;name:string;role:string};
type Action={type:string;[key:string]:unknown};
const blankControl:WorkflowControl={key:'',label:'',type:'text',default:''};
const reportError=(onError:(s:string)=>void,error:unknown)=>onError(
 error instanceof Error?error.message:'Invalid workflow configuration');

export function WorkflowCustomControls({controls,onChange,onError}:{
 controls:WorkflowControl[];onChange:(controls:WorkflowControl[])=>void;onError:(message:string)=>void;
}){
 const [editing,setEditing]=useState<number|null>(null);
 const [form,setForm]=useState<WorkflowControl|null>(null);
 const begin=(index:number|null)=>{
  setEditing(index);
  setForm(index===null?{...blankControl}:{...controls[index]});
 };
 const save=(event:FormEvent)=>{
  event.preventDefault();
  if(!form)return;
  try{
   const current={custom_controls:controls};
   const updated=editing===null?addWorkflowControl(current,form):
    patchWorkflowControl(current,editing,form);
   onChange(updated.custom_controls as WorkflowControl[]);
   setEditing(null);setForm(null);
  }catch(error){reportError(onError,error)}
 };
 const remove=(index:number)=>{
  if(!window.confirm('Remove this draft custom control? Child workflow mappings may need review.'))return;
  try{onChange(removeWorkflowControl({custom_controls:controls},index).custom_controls as WorkflowControl[])}
  catch(error){reportError(onError,error)}
 };
 return <Card className="wind-surface" data-surface="workflow-custom-controls">
  <div className="wind-section-head"><div><h3>Workflow custom controls</h3>
   <p>Named inputs are available to linked parent workflows. Maximum eight controls.</p></div>
   <Button size="sm" variant="outline" disabled={controls.length>=8||form!==null}
    onClick={()=>begin(null)}><Plus size={15}/> Add custom control</Button></div>
  {controls.map((control,index)=><div className="wind-register-row" key={control.key}>
   <div><strong>{control.label}</strong><small>{control.key} · {control.type} · default {control.default||'empty'}</small></div>
   <Button size="xs" variant="outline" onClick={()=>begin(index)}>Edit</Button>
   <Button size="xs" variant="ghost" aria-label={'Remove control '+control.key}
    onClick={()=>remove(index)}><Trash2 size={14}/></Button>
  </div>)}
  {!controls.length&&<p className="quiet">No custom controls. Linked workflows can use defaults or map entity fields.</p>}
  {form&&<form className="wind-form" onSubmit={save} data-surface="workflow-control-editor">
   <label>Control key<Input value={form.key} maxLength={32} required
    onChange={e=>setForm({...form,key:e.target.value})}/></label>
   <label>Control label<Input value={form.label} maxLength={80} required
    onChange={e=>setForm({...form,label:e.target.value})}/></label>
   <label>Control type<select aria-label="Control type" value={form.type}
    onChange={e=>setForm({...form,type:e.target.value as WorkflowControl['type']})}>
    <option value="text">Text</option><option value="number">Number</option>
    <option value="choice">Choice</option></select></label>
   <label>Control default<Input aria-label="Control default" value={form.default} maxLength={180}
    onChange={e=>setForm({...form,default:e.target.value})}/></label>
   <div className="wind-actions"><Button type="submit"><Save size={15}/> Save custom control</Button>
    <Button type="button" variant="outline" onClick={()=>setForm(null)}>Cancel</Button></div>
  </form>}
 </Card>;
}

export function WorkflowActionAdvanced({action,parentId,trigger,rules,hooks,members,scopedFormId,
 onChange,onError,scopedFormName}:{
 action:Action;parentId:number;trigger:string;rules:WorkflowReference[];hooks:OutgoingHook[];
 members:WorkflowMember[];scopedFormId?:number|null;scopedFormName?:string;
 onChange:(action:Action)=>void;onError:(message:string)=>void;
}){
 const [newOutput,setNewOutput]=useState('');
 const [outputSource,setOutputSource]=useState('created_task_id');
 const children=compatibleChildWorkflows(rules,{id:parentId,trigger}) as WorkflowReference[];
 const child=children.find(rule=>rule.id===Number(action.workflow_id));
 const inputMapping=(action.input_mapping||{}) as Record<string,string>;
 const outputMapping=(action.output_mapping||{}) as Record<string,string>;
 const change=(patch:Record<string,unknown>)=>onChange({...action,...patch});
 const mapInput=(key:string,source:string)=>{
  try{onChange(setChildInputMapping(action,child,trigger,key,source))}
  catch(error){reportError(onError,error)}
 };
 const addOutput=(event:FormEvent)=>{
  event.preventDefault();
  try{
   onChange(setChildOutputMapping(action,newOutput.trim(),outputSource));
   setNewOutput('');
  }catch(error){reportError(onError,error)}
 };
 if(action.type==='assign_task')return <label>Assign to member<select value={String(action.user_id||'')}
  onChange={e=>change({user_id:e.target.value?Number(e.target.value):null})}>
  <option value="">Select an authorized workspace member</option>
  {members.map(member=><option key={member.id} value={member.id}>{member.name} ({member.role})</option>)}
 </select></label>;
 if(action.type==='send_webhook')return <div className="wind-form">
  <label>Outgoing webhook<select aria-label="Outgoing webhook" value={String(action.hook_id||'')}
   onChange={e=>change({hook_id:e.target.value?Number(e.target.value):null})}>
   <option value="">Choose an enabled webhook</option>
   {hooks.filter(h=>Boolean(h.enabled)).map(h=><option value={h.id} key={h.id}>{h.name}</option>)}
  </select></label>
  <p className="wind-note">Only enabled destinations configured in the existing workspace are available. Delivery is queued by the Python backend.</p>
 </div>;
 if(action.type==='apply_form_connection')return <label>Connected form
  <select value={String(action.form_id||'')}
   onChange={e=>change({form_id:Number(e.target.value)||null})}>
   <option value="">Choose the form in the submission trigger</option>
   {scopedFormId&&<option value={scopedFormId}>{scopedFormName||'Form #'+scopedFormId}</option>}
  </select>
  <span className="wind-note">Only the published form selected by the Form is condition is permitted.</span>
 </label>;
 if(action.type!=='run_workflow')return null;
 return <div className="wind-form" data-surface="workflow-child-mapping">
  <label>Child workflow<select aria-label="Child workflow" value={String(action.workflow_id||'')} onChange={e=>{
   change({workflow_id:e.target.value?Number(e.target.value):null,input_mapping:{},output_mapping:{}});
  }}>
   <option value="">Choose a workflow with the same trigger</option>
   {children.map(rule=><option key={rule.id} value={rule.id}>{rule.name}</option>)}
  </select></label>
  {child&&<>
   <h4>Child input mappings</h4>
   <p className="wind-note">Each child control can use its own default or read a field from this workflow's trigger entity.</p>
   {child.custom_controls.map(control=><label key={control.key}>
    {'Map '+control.key+' from'}<select aria-label={'Map '+control.key+' from'} value={inputMapping[control.key]||''}
     onChange={e=>mapInput(control.key,e.target.value)}>
     <option value="">Use child default</option>
     {workflowConditionFields(trigger).map(field=><option key={field} value={field}>{field}</option>)}
    </select></label>)}
   {!child.custom_controls.length&&<p className="quiet">This child has no configurable inputs.</p>}
  </>}
  <h4>Child output mappings</h4>
  <p className="wind-note">Map created_task_id or work_item_id into a lowercase parent variable for later text templates.</p>
  {Object.entries(outputMapping).map(([key,value])=><div className="wind-register-row" key={key}>
   <div><strong>{key}</strong><small>{value}</small></div>
   <Button variant="ghost" size="xs" aria-label={'Remove output '+key}
    onClick={()=>onChange(removeChildOutputMapping(action,key))}><Trash2 size={14}/></Button>
  </div>)}
  <form className="wind-form" onSubmit={addOutput}>
   <label>Output destination<Input value={newOutput} maxLength={32}
    onChange={e=>setNewOutput(e.target.value)} placeholder="follow_up_id"/></label>
   <label>Output source<select aria-label="Output source" value={outputSource} onChange={e=>setOutputSource(e.target.value)}>
    <option value="created_task_id">created_task_id</option>
    <option value="work_item_id">work_item_id</option></select></label>
   <Button type="submit" variant="outline" size="sm" disabled={!newOutput.trim()||Object.keys(outputMapping).length>=8}>
    <Plus size={14}/> Add output mapping</Button>
  </form>
  <label>Child failure policy<select aria-label="Child failure policy" value={String(action.on_failure||'fail')}
   onChange={e=>change({on_failure:e.target.value})}>
   <option value="fail">Fail parent on child error</option>
   <option value="continue">Continue parent after child error</option>
  </select></label>
 </div>;
}

type Approval={has_draft:boolean;approved:boolean;edited_by?:number;approved_by?:number;base_version?:number};
export function WorkflowApproval({workflowId,csrf,role,dirty,revision,onError,onNotice}:{
 workflowId:number;csrf:string;role:string;dirty:boolean;revision:number;
 onError:(message:string)=>void;onNotice:(message:string)=>void;
}){
 const [state,setState]=useState<Approval|null>(null);
 const [busy,setBusy]=useState(false);
 const [refresh,setRefresh]=useState(0);
 const endpoint='/api/workflows/'+workflowId+'/approval';
 useEffect(()=>{
  let live=true;setState(null);
  fetch(endpoint,{credentials:'same-origin'}).then(async response=>{
   const result=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(result.error||'Cannot load approval status');
   if(live)setState(result as Approval);
  }).catch(error=>{if(live)onError((error as Error).message)});
  return ()=>{live=false};
 },[endpoint,revision,refresh,onError]);
 const approve=async()=>{
  if(role!=='owner'||dirty||!state?.has_draft||state.approved)return;
  setBusy(true);
  try{
   const response=await fetch(endpoint,{method:'POST',credentials:'same-origin',
    headers:{'X-CSRF-Token':csrf}});
   const result=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(result.error||'Approval failed');
   onNotice('Exact saved workflow draft approved.');
   setRefresh(value=>value+1);
  }catch(error){reportError(onError,error)}finally{setBusy(false)}
 };
 return <div className="wind-note" data-surface="workflow-approval">
  <div className="wind-section-head"><div><strong>Workflow draft approval</strong>
   <p>{state===null?'Checking approval…':!state.has_draft?'No saved draft':
    state.approved?'Saved draft approved':'Saved draft awaiting approval'}</p></div>
   <Button size="xs" variant="ghost" aria-label="Refresh workflow approval" onClick={()=>setRefresh(x=>x+1)}>
    <RefreshCw size={14}/></Button></div>
  {dirty&&<p>Unsaved edits are not covered by any existing approval.</p>}
  {state?.has_draft&&<p>Revision {state.base_version||'?'} · {state.approved?
   'Approver #'+state.approved_by:'No matching approval recorded'}</p>}
  {role==='owner'&&state?.has_draft&&!state.approved&&
   <Button size="sm" variant="outline" disabled={busy||dirty}
    onClick={()=>void approve()}><ShieldCheck size={15}/> Approve saved draft</Button>}
  <small>Approval, when required by workspace policy, must come from a different authorized user. The server enforces the exact saved definition.</small>
 </div>;
}
