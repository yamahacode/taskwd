import './canvasStyles';
import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { BaseCanvas, CanvasZoomControls, StageNode } from '@uipath/apollo-react/canvas';
import { Panel, ReactFlowProvider, type NodeProps } from '@uipath/apollo-react/canvas/xyflow/react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { ArrowDown, ArrowUp, ClipboardList, Plus, Save, Send, Trash2, Undo2 } from 'lucide-react';
import { addProcessStep, removeProcessStep, toProcessGraph, updateProcessStep, listForwardTargets } from './processCanvasModel.mjs';
import { isAdministrator } from './model.mjs';
import { addConditionalRoute, bindStepForm, changeStepType, moveProcessStep,
 parseRouteComparison, processAuthoringIssues, removeConditionalRoute,
 setFormMappingForSource, setStepAssignee, updateConditionalRoute } from './processAuthoringModel.mjs';

type Step={key:string;title:string;type:'task'|'form'|'approval'|'automation';assignee_id?:number;
  form_id?:number;form_version?:number;field_map?:Record<string,string>;required_fields?:string[];
  next?:string;on_reject?:string;routes?:{field:string;equals:string|number|boolean;to:string}[]};
type Definition={id:number;draft_revision:number;published_version:number;draft:{name:string;description:string;steps:Step[]}};
type FormField={id:string;label:string;type:string};
type Form={id:number;name:string;status:string;version?:number;fields?:FormField[]};
type Member={id:number;name:string;role:string};
type Snapshot={version:number;published_at:string;published_by:number;definition:{name:string;description:string;steps:Step[]}};
type FormSnapshot={version:number;definition_json:string};
type Props={wid:number;csrf:string;role:string;definitions:Definition[];forms:Form[];
  onChanged:()=>Promise<void>;onError:(message:string)=>void;onNotice:(message:string)=>void};
type Impact={valid:boolean;blockers:string[];active_instances:number;bound_forms:{step_key:string;form_id:number;form_version:number}[]};

function ApolloStageNode(props:NodeProps) {
 const details=(props.data as {stageDetails:{label:string;tasks:[];isReadOnly:boolean}}).stageDetails;
 return <StageNode id={props.id} selected={props.selected} dragging={props.dragging}
   width={props.width} stageDetails={details}/>;
}
const NODE_TYPES={stage:ApolloStageNode};

async function api<T>(url:string,csrf:string,options:RequestInit={}):Promise<T> {
 const method=options.method||'GET';
 const response=await fetch(url,{...options,credentials:'same-origin',headers:{
   ...(options.body?{'Content-Type':'application/json'}:{}),
   ...(method!=='GET'?{'X-CSRF-Token':csrf}:{}),...options.headers}});
 const body=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(body.error||'Request failed ('+response.status+')');
 return body as T;
}

export function ProcessStudio({wid,csrf,role,definitions,forms,onChanged,onError,onNotice}:Props) {
 const [selectedId,setSelectedId]=useState<number|null>(null);
 const [draft,setDraft]=useState<{name:string;description:string;steps:Step[]}|null>(null);
 const [nodeId,setNodeId]=useState<string|null>(null);
 const [busy,setBusy]=useState(false);
 const [dirty,setDirty]=useState(false);
 const [preflight,setPreflight]=useState<Impact|null>(null);
 const [members,setMembers]=useState<Member[]>([]);
 const [history,setHistory]=useState<Snapshot[]>([]);
 const [showHistory,setShowHistory]=useState(false);
 const [boundFields,setBoundFields]=useState<FormField[]>([]);
 const selected=definitions.find(item=>item.id===selectedId);
 const administrative=isAdministrator(role);
 useEffect(()=>{
  let live=true;
  if(!administrative)return;
  api<Member[]>('/api/w/'+wid+'/members',csrf).then(rows=>{if(live)setMembers(rows)})
   .catch(e=>{if(live)onError((e as Error).message)});
  return ()=>{live=false};
 },[wid,csrf,administrative,onError]);
 useEffect(()=>{
  let live=true;setHistory([]);setShowHistory(false);
  if(selectedId==null||!administrative)return;
  api<Snapshot[]>('/api/w/'+wid+'/process-definitions/'+selectedId+'/versions',csrf)
   .then(rows=>{if(live)setHistory(rows)})
   .catch(e=>{if(live)onError((e as Error).message)});
  return ()=>{live=false};
 },[wid,csrf,selectedId,administrative,onError]);
 useEffect(()=>{
   const current=definitions.find(item=>item.id===selectedId);
   if(current&&!dirty&&current.draft)setDraft(structuredClone(current.draft));
 },[definitions,selectedId,dirty]);
 useEffect(()=>{setSelectedId(null);setDraft(null);setNodeId(null);setDirty(false);setPreflight(null);setMembers([])},[wid]);
 const steps=draft?.steps||[];
 const graph=useMemo(()=>toProcessGraph(steps),[steps]);
 const active=steps.find(x=>x.key===nodeId);
 const activeIndex=steps.findIndex(x=>x.key===nodeId);
 const targets:string[]=listForwardTargets(steps,Math.max(0,activeIndex)) as string[];
 const publishedForms=forms.filter(item=>item.status==='published');
 const issues=processAuthoringIssues(draft);
 const activeForm=forms.find(form=>form.id===active?.form_id);
 useEffect(()=>{
  let live=true;
  setBoundFields([]);
  if(!active?.form_id)return;
  if(activeForm&&activeForm.version===active.form_version){
   setBoundFields((activeForm.fields||[]).filter(field=>field.type!=='file'));
   return;
  }
  api<FormSnapshot[]>('/api/forms/'+active.form_id+'/versions',csrf).then(versions=>{
   if(!live)return;
   const pinned=versions.find(version=>version.version===active.form_version);
   const definition=pinned?JSON.parse(pinned.definition_json) as {fields:FormField[]}:null;
   setBoundFields((definition?.fields||[]).filter(field=>field.type!=='file'));
  }).catch(e=>{if(live)onError((e as Error).message)});
  return ()=>{live=false};
 },[wid,csrf,active?.form_id,active?.form_version,activeForm?.version,forms,onError]);
 const replaceSteps=(updated:Step[])=>{
  if(!draft)return;
  setDraft({...draft,steps:updated});setDirty(true);setPreflight(null);
 };
 const mutate=(fn:()=>Step[])=>{
  try{replaceSteps(fn())}catch(error){failure(error)}
 };
 const shift=(delta:number)=>{
  if(!nodeId)return;
  mutate(()=>moveProcessStep(steps,nodeId,delta) as Step[]);
 };
 const restore=(item:Snapshot)=>execute(async()=>{
  if(!selected)return;
  if(!window.confirm('Replace the CURRENT draft with published version '+item.version+
   '? This creates an unpublished draft revision; existing instances and published versions remain unchanged.'))return;
  await api('/api/w/'+wid+'/process-definitions/'+selected.id,csrf,{
   method:'PATCH',body:JSON.stringify({...item.definition,expected_revision:selected.draft_revision})
  });
  setDraft(structuredClone(item.definition));setNodeId(item.definition.steps[0]?.key||null);
  setDirty(false);setPreflight(null);await onChanged();
  onNotice('Published version '+item.version+' restored as a new unpublished draft.');
 });
 const editing=(changes:Partial<Step>)=>{
  if(!nodeId)return;
  mutate(()=>updateProcessStep(steps,nodeId,changes) as Step[]);
 };
 const failure=(error:unknown)=>onError(error instanceof Error?error.message:'Process Studio action failed');
 const execute=async(fn:()=>Promise<void>)=>{
   setBusy(true);onError('');
   try{await fn()}catch(error){failure(error)}finally{setBusy(false)}
 };
 const create=()=>execute(async()=>{
   const data=await api<Definition>('/api/w/'+wid+'/process-definitions',csrf,{
     method:'POST',body:JSON.stringify({name:'New process',description:'',steps:[{key:'request',title:'Request',type:'task'}]})});
   await onChanged();setSelectedId(data.id);setDraft(data.draft);setNodeId(data.draft.steps[0].key);
   setDirty(false);setPreflight(null);onNotice('Process draft created.');
 });
 const save=()=>execute(async()=>{
   if(!selected||!draft)return;
   if(issues.length)throw new Error('Resolve process validation issues: '+issues.join('; '));
   await api('/api/w/'+wid+'/process-definitions/'+selected.id,csrf,{
     method:'PATCH',body:JSON.stringify({...draft,expected_revision:selected.draft_revision})});
   setDirty(false);setPreflight(null);await onChanged();onNotice('Process draft saved.');
 });
 const checkImpact=()=>execute(async()=>{
   if(!selected||dirty)throw new Error('Save the draft before checking publication impact.');
   const result=await api<Impact>('/api/w/'+wid+'/process-definitions/'+selected.id+'/impact',csrf);
   setPreflight(result);
 });
 const publish=()=>execute(async()=>{
   if(!selected||!preflight?.valid||dirty)throw new Error('Save and validate the draft before publishing.');
   if(preflight.active_instances>0&&!window.confirm(
      preflight.active_instances+' active instances will remain on their previous process versions. Publish a new version?'))return;
   await api('/api/w/'+wid+'/process-definitions/'+selected.id+'/publish',csrf,{
     method:'POST',body:JSON.stringify({expected_revision:selected.draft_revision})});
   await onChanged();
   setHistory(await api<Snapshot[]>('/api/w/'+wid+'/process-definitions/'+selected.id+'/versions',csrf));
   setPreflight(null);onNotice('New process version published.');
 });
 if(!administrative)return <p role="alert">Process editing requires workspace administrator permissions.</p>;
 return <div className="wind-studio" data-surface="admin-process-studio">
   <Card className="wind-surface">
     <div className="wind-section-head"><div><h2>Process Studio</h2>
       <p>Configure governed steps using Apollo nodes. Publishing preserves existing instances.</p></div>
       <Button size="sm" onClick={()=>void create()} disabled={busy}><Plus size={16}/> New process</Button>
     </div>
     <div className="wind-studio-register">
       {definitions.map(item=><Button key={item.id} size="xs" variant={selectedId===item.id?'default':'outline'}
         onClick={()=>{if(dirty&&!window.confirm('Discard your unsaved changes?'))return;
           setSelectedId(item.id);setDraft(structuredClone(item.draft));setNodeId(item.draft.steps[0]?.key||null);
           setDirty(false);setPreflight(null)}}>
         {item.draft.name} <Badge variant={item.published_version?'success':'secondary'}>
           {item.published_version?'v'+item.published_version:'Draft'}</Badge>
       </Button>)}
     </div>
   </Card>
   {draft&&selected&&<>
     <Card className="wind-surface">
       <div className="wind-section-head"><div><h2>Definition</h2><p>Unsaved edits never change published versions.</p></div>
         <div className="wind-actions">
           <Button size="sm" disabled={busy||!dirty||issues.length>0} variant="outline" onClick={()=>void save()}><Save size={16}/> Save draft</Button>
           <Button size="sm" disabled={busy||dirty||issues.length>0} variant="outline" onClick={()=>void checkImpact()}>Validate impact</Button>
           <Button size="sm" disabled={busy||dirty||!preflight?.valid} onClick={()=>void publish()}><Send size={16}/> Publish</Button>
           <Button size="sm" variant="outline" disabled={busy} onClick={()=>setShowHistory(!showHistory)}><Undo2 size={15}/> History</Button>
         </div>
       </div>
       <div className="wind-studio-fields">
         <label>Process name<Input value={draft.name} onChange={e=>{setDraft({...draft,name:e.target.value});setDirty(true);setPreflight(null)}}/></label>
         <label>Description<Input value={draft.description||''} onChange={e=>{setDraft({...draft,description:e.target.value});setDirty(true);setPreflight(null)}}/></label>
       </div>
       {issues.length>0&&<p className="wind-note" role="status">Resolve before saving: {issues.join('; ')}</p>}
       {showHistory&&<section className="wind-history" aria-label="Process published versions">
         {history.map(item=><div key={item.version}>
           <strong>Version {item.version}: {item.definition.name}</strong>
           <small>{item.published_at} · {item.definition.steps.length} steps</small>
           <Button size="xs" variant="outline" disabled={busy} onClick={()=>void restore(item)}>Restore as draft</Button>
         </div>)}
         {!history.length&&<p className="quiet">No published versions yet.</p>}
       </section>}
       {preflight&&<div className="wind-note" role="status">
         {preflight.valid?'Publication checks passed.':'Publishing blocked: '+preflight.blockers.join('; ')}
         {' '}Active instances pinned to previous versions: {preflight.active_instances}.
       </div>}
     </Card>
     <div className="wind-studio-workspace">
       <Card className="wind-surface">
         <div className="wind-section-head"><div><h2>Process canvas</h2>
           <p>Click an Apollo stage node to configure it. Connections reflect supported forward-only routing.</p></div>
           <Button size="xs" variant="outline" disabled={steps.length>=24} onClick={()=>{
             const updated=addProcessStep(steps);replaceSteps(updated as Step[]);setNodeId(updated.at(-1)!.key)}}><Plus size={15}/> Add step</Button>
         </div>
         <div className="wind-canvas" aria-label="Apollo process diagram">
           <ReactFlowProvider><BaseCanvas key={steps.map(step=>step.key).join("|")} nodes={graph.nodes} edges={graph.edges}
             nodeTypes={NODE_TYPES} onNodeClick={(_,node)=>setNodeId(node.id)}
             mode="view" fitView showBackground minZoom={0.25}>
             <Panel position="bottom-right"><CanvasZoomControls /></Panel>
           </BaseCanvas></ReactFlowProvider>
         </div>
         <p className="wind-note">Canvas positions are visual only; the ordered steps and configured forward routes define execution.</p>
       </Card>
       <Card className="wind-surface wind-inspector">
         <div className="wind-section-head"><div><h2>Node configuration</h2><p>Applies to the selected process step.</p></div></div>
         {!active?<p className="quiet">Select a node in the canvas to configure it.</p>:<form className="wind-form" onSubmit={(e:FormEvent)=>e.preventDefault()}>
           <div className="wind-note">Node key: <code>{active.key}</code> · Step {activeIndex+1} of {steps.length}</div>
           <div className="wind-actions">
             <Button size="xs" variant="outline" aria-label="Move step up"
              disabled={busy||activeIndex===0} onClick={()=>shift(-1)}><ArrowUp size={14}/> Up</Button>
             <Button size="xs" variant="outline" aria-label="Move step down"
              disabled={busy||activeIndex===steps.length-1} onClick={()=>shift(1)}><ArrowDown size={14}/> Down</Button>
           </div>
           <label>Step title<Input value={active.title} onChange={e=>editing({title:e.target.value})}/></label>
           <label>Step type<select value={active.type} onChange={e=>{
             const type=e.target.value as Step['type'];
             if(!nodeId)return;
             mutate(()=>changeStepType(steps,nodeId,type) as Step[])
           }}>
             <option value="task">Task</option><option value="form">Form</option>
             {activeIndex>0&&<><option value="approval">Approval</option><option value="automation">Automation (manual until adapter configured)</option></>}
           </select></label>
           <label>Explicit step assignee<select aria-label="Process step assignee"
             value={active.assignee_id||''} onChange={e=>{
              if(!nodeId)return;
              mutate(()=>setStepAssignee(steps,nodeId,e.target.value?Number(e.target.value):null) as Step[]);
             }}>
             <option value="">Automatic assignment</option>
             {members.filter(member=>member.role!=='viewer'&&
               (active.type!=='approval'||['owner','admin'].includes(member.role))).map(member=>
               <option key={member.id} value={member.id}>{member.name} ({member.role})</option>)}
           </select></label>
           <label>Attached published form<select aria-label="Attached published form" value={active.form_id||''} disabled={active.type==='automation'}
             onChange={e=>{
              if(!nodeId)return;
              const form=publishedForms.find(f=>f.id===Number(e.target.value));
              mutate(()=>bindStepForm(steps,nodeId,form?{id:form.id,version:form.version||1}:null) as Step[]);
             }}>
             <option value="">None</option>{publishedForms.map(f=><option key={f.id} value={f.id}>{f.name} · v{f.version}</option>)}
           </select></label>
           {active.form_id&&<div className="wind-note" role="status">
             Form version pinned: {active.form_version||'unknown'}.
             {activeForm?.version!==active.form_version&&activeForm?.version&&
              <Button size="xs" variant="outline" onClick={()=>{
               if(!nodeId)return;
               if(!window.confirm('Use the current form version? Existing mappings will be cleared and must be reviewed.'))return;
               mutate(()=>bindStepForm(steps,nodeId,{id:active.form_id!,version:activeForm.version!}) as Step[]);
              }}>Use latest v{activeForm.version}</Button>}
           </div>}
           {active.form_id&&<section className="wind-process-mappings" aria-label="Form field mappings">
             <h3>Form → process data</h3>
             <p className="quiet">Map published non-file form fields to process identifiers. Changes are committed when a field loses focus.</p>
             {boundFields.map(source=>{
              const destination=Object.keys(active.field_map||{}).find(key=>active.field_map?.[key]===source.id)||'';
              return <label key={active.key+':'+source.id+':'+active.form_version}>
               {source.label} (<code>{source.id}</code>)
               <Input aria-label={'Map '+source.label+' to process data'} defaultValue={destination}
                maxLength={64} placeholder="Optional process key" onBlur={e=>{
                 if(!nodeId||e.currentTarget.value.trim()===destination)return;
                 mutate(()=>setFormMappingForSource(steps,nodeId,source.id,e.currentTarget.value.trim()) as Step[]);
                }}/>
              </label>;
             })}
             {!boundFields.length&&<p className="quiet">No scalar fields in this pinned form version.</p>}
           </section>}
           <label>Default next step<select value={active.next||''} onChange={e=>editing({next:e.target.value||undefined})}>
             <option value="">Next in sequence / finish</option>{targets.map(t=><option value={t} key={t}>{t}</option>)}
           </select></label>
           {active.type==='approval'&&<label>Rejection route<select value={active.on_reject||''}
             onChange={e=>editing({on_reject:e.target.value||undefined})}>
             <option value="">Reject and end process</option>{targets.map(t=><option key={t} value={t}>{t}</option>)}
           </select></label>}
           <label>Required process fields (comma-separated)
             <Input value={(active.required_fields||[]).join(', ')}
               onChange={e=>editing({required_fields:e.target.value.split(',').map(x=>x.trim()).filter(Boolean)})}/>
           </label>
           <section className="wind-process-routes" aria-label="Conditional process routes">
             <div className="wind-section-head"><div><h3>Conditional routing</h3>
               <p>Up to eight comparisons per step. All destinations must be later steps.</p></div>
               <Button size="xs" variant="outline" disabled={busy||!targets.length||(active.routes||[]).length>=8}
                onClick={()=>{if(!nodeId)return;mutate(()=>addConditionalRoute(steps,nodeId) as Step[])}}>
                <Plus size={14}/> Add condition</Button>
             </div>
             {(active.routes||[]).map((route,index)=>{
               const comparisonType=typeof route.equals==='boolean'?'boolean':typeof route.equals==='number'?'number':'text';
               return <div className="wind-route-row" key={active.key+'-route-'+index}>
                 <label>Field<Input aria-label={'Route '+(index+1)+' field'} value={route.field} maxLength={64}
                   onChange={e=>{if(nodeId)mutate(()=>updateConditionalRoute(steps,nodeId,index,{field:e.target.value}) as Step[])}}/></label>
                 <label>Comparison type<select aria-label={'Route '+(index+1)+' comparison type'}
                   value={comparisonType} onChange={e=>{
                     if(!nodeId)return;
                     const kind=e.target.value;
                     const value=kind==='boolean'?false:kind==='number'?0:'';
                     mutate(()=>updateConditionalRoute(steps,nodeId,index,{equals:value}) as Step[]);
                   }}>
                   <option value="text">Text</option><option value="number">Number</option><option value="boolean">Yes / No</option>
                 </select></label>
                 <label>Equals{comparisonType==='boolean'?
                  <select aria-label={'Route '+(index+1)+' equals'} value={String(route.equals)}
                   onChange={e=>{if(nodeId)mutate(()=>updateConditionalRoute(steps,nodeId,index,
                    {equals:parseRouteComparison('boolean',e.target.value)}) as Step[])}}>
                   <option value="true">Yes</option><option value="false">No</option></select>:
                  <Input aria-label={'Route '+(index+1)+' equals'}
                   type={comparisonType==='number'?'number':'text'} value={String(route.equals)}
                   onChange={e=>{
                    if(!nodeId)return;
                    try{const equals=parseRouteComparison(comparisonType,e.target.value);
                     mutate(()=>updateConditionalRoute(steps,nodeId,index,{equals}) as Step[]);
                    }catch(error){failure(error)}
                   }}/>}</label>
                 <label>Destination<select aria-label={'Route '+(index+1)+' destination'}
                   value={route.to} onChange={e=>{if(nodeId)mutate(()=>
                    updateConditionalRoute(steps,nodeId,index,{to:e.target.value}) as Step[])}}>
                   {targets.map(t=><option key={t} value={t}>{steps.find(step=>step.key===t)?.title||t}</option>)}
                 </select></label>
                 <Button size="xs" variant="ghost" aria-label={'Remove route '+(index+1)}
                  onClick={()=>{if(nodeId)mutate(()=>removeConditionalRoute(steps,nodeId,index) as Step[])}}>
                  <Trash2 size={14}/></Button>
               </div>;
             })}
             {!(active.routes||[]).length&&<p className="quiet">No conditional routes; the default next step will be used.</p>}
           </section>
           <Button size="sm" variant="outline" disabled={steps.length<=1} onClick={()=>{
             if(activeIndex===0&&steps[1]?.type!=='task'&&steps[1]?.type!=='form'){
               onError('The first process step must remain a task or form.');return;}
             const updated=removeProcessStep(steps,active.key);replaceSteps(updated as Step[]);
             setNodeId(updated[0]?.key||null);
           }}><Trash2 size={15}/> Remove step</Button>
         </form>}
       </Card>
     </div>
   </>}
   {!draft&&<Card className="wind-surface wind-empty"><ClipboardList size={24}/>
     <strong>Select or create a process</strong><span>All process authoring stays in the administrator workspace.</span></Card>}
 </div>;
}
