import './canvasStyles';
import { useEffect, useMemo, useState } from 'react';
import { BaseCanvas, CanvasZoomControls, StageNode } from '@uipath/apollo-react/canvas';
import { Panel, ReactFlowProvider, type NodeProps } from '@uipath/apollo-react/canvas/xyflow/react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { ArrowDown, ArrowUp, Plus, RefreshCw, Save, Send, Trash2, Undo2, Workflow } from 'lucide-react';
import { toWorkflowGraph } from './workflowCanvasModel.mjs';
import { addWorkflowAction, addWorkflowCondition, allowedWorkflowActions, changeWorkflowTrigger,
 moveWorkflowAction, newWorkflowRule, patchWorkflowAction, patchWorkflowCondition,
 removeWorkflowAction, removeWorkflowCondition, workflowConditionFields, workflowTriggers,
 workflowDefaultConditionValue } from './workflowDraftModel.mjs';
import { isAdministrator } from './model.mjs';
import { conditionOperators, conditionValueChoices, scopedFormConnection } from './workflowAdvancedModel.mjs';
import { WorkflowApproval, WorkflowCustomControls, WorkflowActionAdvanced,
 type WorkflowControl, type WorkflowMember, type OutgoingHook } from './WorkflowAdvanced';

type Condition={field:string;operator:string;value:string|number};
type Action={type:string;[key:string]:unknown};
type RuleDefinition={name:string;description:string;trigger:string;enabled:boolean;
 child_only:boolean;custom_controls:WorkflowControl[];
 conditions:Condition[];actions:Action[]};
type Rule=RuleDefinition&{id:number;version?:number};
type FormItem={id:number;name:string;status:string};
type Pending={base_version:number;definition:RuleDefinition};
type History={version:number;created_at:string};
type Impact={blocked:boolean;blockers:string[];pending_workflow_jobs:number;checks:string[]};
type Run={id:number;workflow_name:string;result:string;trigger_type:string;created_at:string;
 details?:string;parent_workflow?:string|null;workflow_version?:number|null;entity_id?:number};
type WorkflowJob={id:number;workflow_id:number;status:string;attempts:number;max_attempts:number;
 last_error?:string;created_at:string;finished_at?:string|null};
type Delivery={id:number;hook_id:number;status:string;attempts:number;last_error?:string;
 response_status?:number|null;created_at:string;finished_at?:string|null};
type ScopedField={id:string;label:string;type:string;options?:string[]};
type WorkItemReference={id:number;name:string};
type IncomingHook={id:number;name:string;enabled:boolean|number};
type Props={wid:number;csrf:string;role:string;forms:FormItem[];
 onError:(message:string)=>void;onNotice:(message:string)=>void};
const STATUSES=['backlog','todo','progress','done'];
const PRIORITIES=['low','medium','high','urgent'];
const TYPE_CHOICES=['set_status','set_priority','add_comment','assign_task','create_task','create_work_item',
 'set_review_status','run_workflow','send_webhook','apply_form_connection','create_alert'];

function ApolloWorkflowNode(props:NodeProps) {
 const stageDetails=(props.data as {stageDetails:{label:string;tasks:[];isReadOnly:boolean}}).stageDetails;
 return <StageNode id={props.id} selected={props.selected} dragging={props.dragging}
   width={props.width} stageDetails={stageDetails}/>;
}
const NODE_TYPES={stage:ApolloWorkflowNode};
const pickDefinition=(rule:Rule):RuleDefinition=>({
 name:rule.name,description:rule.description,trigger:rule.trigger,enabled:rule.enabled,
 child_only:rule.child_only,custom_controls:rule.custom_controls||[],
 conditions:rule.conditions,actions:rule.actions
});
async function api<T>(url:string,csrf:string,opts:RequestInit={}):Promise<T> {
 const method=opts.method||'GET';
 const response=await fetch(url,{...opts,credentials:'same-origin',headers:{
   ...(opts.body?{'Content-Type':'application/json'}:{}),
   ...(method!=='GET'?{'X-CSRF-Token':csrf}:{}),...opts.headers}});
 const body=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(body.error||'Request failed ('+response.status+')');
 return body as T;
}
export function WorkflowStudio({wid,csrf,role,forms,onError,onNotice}:Props){
 const [rules,setRules]=useState<Rule[]>([]);
 const [runs,setRuns]=useState<Run[]>([]);
 const [hooks,setHooks]=useState<OutgoingHook[]>([]);
 const [jobs,setJobs]=useState<WorkflowJob[]>([]);
 const [deliveries,setDeliveries]=useState<Delivery[]>([]);
 const [scopedFields,setScopedFields]=useState<ScopedField[]>([]);
 const [workItems,setWorkItems]=useState<WorkItemReference[]>([]);
 const [incomingHooks,setIncomingHooks]=useState<IncomingHook[]>([]);
 const [members,setMembers]=useState<WorkflowMember[]>([]);
 const [approvalRevision,setApprovalRevision]=useState(0);
 const [selectedId,setSelectedId]=useState<number|null>(null);
 const [draft,setDraft]=useState<RuleDefinition|null>(null);
 const [baseVersion,setBaseVersion]=useState<number|null>(null);
 const [selectedNode,setSelectedNode]=useState<string|null>(null);
 const [history,setHistory]=useState<History[]>([]);
 const [showHistory,setShowHistory]=useState(false);
 const [dirty,setDirty]=useState(false);
 const [impact,setImpact]=useState<Impact|null>(null);
 const [busy,setBusy]=useState(false);
 const [refresh,setRefresh]=useState(0);
 const [newActionType,setNewActionType]=useState('create_task');
 const [sampleId,setSampleId]=useState('');
 const [preview,setPreview]=useState<unknown|null>(null);
 const live=rules.find(x=>x.id===selectedId);
 const graph=useMemo(()=>draft?toWorkflowGraph(draft):{nodes:[],edges:[]},[draft]);
 const admin=isAdministrator(role);
 const workflowUrl='/api/w/'+wid+'/workflows';
 const versionsFor=(id:number)=>'/api/workflows/'+id;
 const report=(error:unknown)=>onError(error instanceof Error?error.message:'Workflow Builder operation failed');
 const run=async(fn:()=>Promise<void>)=>{setBusy(true);onError('');try{await fn()}catch(error){report(error)}finally{setBusy(false)}};
 const load=async()=>{
  const [definitions,events,hookList,people,jobList,deliveryList,items,incoming]=await Promise.all([api<Rule[]>(workflowUrl,csrf),
   api<Run[]>('/api/w/'+wid+'/workflow-runs',csrf),
   api<OutgoingHook[]>('/api/w/'+wid+'/outgoing-hooks',csrf),
   api<WorkflowMember[]>('/api/w/'+wid+'/members',csrf),
   api<WorkflowJob[]>('/api/w/'+wid+'/workflow-jobs',csrf),
   api<Delivery[]>('/api/w/'+wid+'/outgoing-deliveries',csrf),
   api<WorkItemReference[]>('/api/w/'+wid+'/work-items',csrf),
   api<IncomingHook[]>('/api/w/'+wid+'/webhooks',csrf)]);
  setRules(definitions);setRuns(events);setHooks(hookList);setMembers(people);
  setJobs(jobList);setDeliveries(deliveryList);setWorkItems(items);setIncomingHooks(incoming);
  return definitions;
 };
 useEffect(()=>{
  let mounted=true;
  Promise.all([api<Rule[]>(workflowUrl,csrf),api<Run[]>('/api/w/'+wid+'/workflow-runs',csrf),
   api<OutgoingHook[]>('/api/w/'+wid+'/outgoing-hooks',csrf),api<WorkflowMember[]>('/api/w/'+wid+'/members',csrf),
   api<WorkflowJob[]>('/api/w/'+wid+'/workflow-jobs',csrf),api<Delivery[]>('/api/w/'+wid+'/outgoing-deliveries',csrf),
   api<WorkItemReference[]>('/api/w/'+wid+'/work-items',csrf),api<IncomingHook[]>('/api/w/'+wid+'/webhooks',csrf)])
   .then(([definitions,events,hookList,people,jobList,deliveryList,items,incoming])=>{
     if(!mounted)return;
     setRules(definitions);setRuns(events);setHooks(hookList);setMembers(people);
     setJobs(jobList);setDeliveries(deliveryList);setWorkItems(items);setIncomingHooks(incoming);
     setSelectedId(id=>id&&definitions.some(x=>x.id===id)?id:null);
   }).catch(e=>{if(mounted)report(e)});
  return ()=>{mounted=false};
 },[wid,csrf,refresh]);
 useEffect(()=>{setSelectedId(null);setDraft(null);setSelectedNode(null);setBaseVersion(null);
   setDirty(false);setImpact(null)},[wid]);
 const open=async(id:number)=>{
  await run(async()=>{
   const [item,pending,versions]=await Promise.all([
    api<Rule>(versionsFor(id),csrf),
    api<Pending|null>(versionsFor(id)+'/draft',csrf),
    api<History[]>(versionsFor(id)+'/versions',csrf)
   ]);
   setSelectedId(id);setDraft(pending?.definition||pickDefinition(item));
   setBaseVersion(pending?.base_version??versions[0]?.version??1);
   setHistory(versions);setDirty(false);setImpact(null);setSelectedNode('trigger');setShowHistory(false);setPreview(null);
   setApprovalRevision(value=>value+1);
  });
 };
 const make=()=>run(async()=>{
  const created=await api<{id:number}>(workflowUrl,csrf,{
   method:'POST',body:JSON.stringify(newWorkflowRule())});
  await load();
  const item=await api<Rule>(versionsFor(created.id),csrf);
  setSelectedId(created.id);setDraft(pickDefinition(item));setBaseVersion(1);
  setSelectedNode('trigger');setDirty(false);setImpact(null);setHistory([]);
  onNotice('Workflow created, paused until published and enabled.');
 });
 const change=(updated:RuleDefinition)=>{setDraft(updated);setDirty(true);setImpact(null);setPreview(null)};
 const save=()=>run(async()=>{
  if(!live||!draft)return;
  const saved=await api<Pending>(versionsFor(live.id)+'/draft',csrf,{
   method:'POST',body:JSON.stringify(draft)});
  setDraft(saved.definition);setBaseVersion(saved.base_version);setDirty(false);setImpact(null);
  setApprovalRevision(value=>value+1);
  onNotice('Workflow draft saved. Active rule unchanged.');
 });
 const review=()=>run(async()=>{
  if(!live||!draft) return;
  const saved=await api<Pending>(versionsFor(live.id)+'/draft',csrf,{
   method:'POST',body:JSON.stringify(draft)});
  const check=await api<Impact>(versionsFor(live.id)+'/impact',csrf,{
   method:'POST',body:JSON.stringify(saved.definition)});
  setDraft(saved.definition);setBaseVersion(saved.base_version);setDirty(false);setImpact(check);
  setApprovalRevision(value=>value+1);
  if(check.blocked)throw new Error(check.blockers.join('; '));
  onNotice('Workflow activation checks passed.');
 });
 const publish=()=>run(async()=>{
  if(!live||!impact||impact.blocked||dirty||baseVersion===null)return;
  if(!window.confirm('Publish this workflow version? Enabled rules may react to future events.'))return;
  await api(versionsFor(live.id)+'/publish',csrf,{
   method:'POST',body:JSON.stringify({expected_version:baseVersion})});
  await load();onNotice('Workflow version published.');await open(live.id);
 });
 const rollback=(version:number)=>run(async()=>{
  if(!live||!window.confirm('Restore workflow version '+version+' as a new version?'))return;
  await api(versionsFor(live.id)+'/rollback',csrf,{method:'POST',body:JSON.stringify({version})});
  await load();onNotice('Workflow version restored.');await open(live.id);
 });
 const simulate=()=>run(async()=>{
  if(!draft||!sampleId||!Number.isInteger(Number(sampleId))||Number(sampleId)<1)
    throw new Error('Enter an existing sample entity ID.');
  const result=await api<unknown>(workflowUrl+'/preview',csrf,{
   method:'POST',body:JSON.stringify({workflow:draft,entity_id:Number(sampleId)})});
  setPreview(result);onNotice('Read-only preview complete. No operational data changed.');
 });
 const conditionIndex=selectedNode?.startsWith('condition-')?Number(selectedNode.slice(10)):-1;
 const actionIndex=selectedNode?.startsWith('action-')?Number(selectedNode.slice(7)):-1;
 const condition=conditionIndex>=0?draft?.conditions[conditionIndex]:undefined;
 const action=actionIndex>=0?draft?.actions[actionIndex]:undefined;
 const patchCondition=(patch:Partial<Condition>)=>{
  if(!draft||conditionIndex<0)return;
  change(patchWorkflowCondition(draft,conditionIndex,patch));
 };
 const patchAction=(patch:Record<string,unknown>)=>{
  if(!draft||actionIndex<0)return;
  change(patchWorkflowAction(draft,actionIndex,patch));
 };
 const formScopes=forms.filter(item=>item.status==='published');
 const formScope=draft?.conditions.find(x=>x.field==='form_id')?.value;
 useEffect(()=>{
  let live=true;
  if(draft?.trigger!=='form_submitted'||!Number(formScope)){
   setScopedFields([]);return ()=>{live=false};
  }
  api<{fields:ScopedField[]}>('/api/w/'+wid+'/forms/'+Number(formScope),csrf)
   .then(item=>{if(live)setScopedFields((item.fields||[]).filter(field=>field.type!=='file'))})
   .catch(error=>{if(live)report(error)});
  return ()=>{live=false};
 },[wid,csrf,draft?.trigger,formScope]);
 const selectableFields=draft?[
  ...workflowConditionFields(draft.trigger),
  ...(draft.trigger==='form_submitted'?scopedFields.map(field=>'answer:'+field.id):[])
 ]:[];
 const answerField=condition?.field.startsWith('answer:')?
  scopedFields.find(field=>'answer:'+field.id===condition.field):undefined;
 const setTrigger=(trigger:string)=>{
  if(!draft)return;
  try{
   if(trigger==='form_submitted'&&!formScopes.length)throw new Error('Publish a form before using this trigger.');
   change(changeWorkflowTrigger(draft,trigger,formScopes[0]?.id));
   setSelectedNode('trigger');
  }catch(error){report(error)}
 };
 const addCondition=()=>{
  if(!draft)return;
  try{const next=addWorkflowCondition(draft);change(next);setSelectedNode('condition-'+(next.conditions.length-1))}
  catch(error){report(error)}
 };
 const addAction=()=>{
  if(!draft)return;
  try{
   const next=addWorkflowAction(draft,newActionType);
   const scoped=newActionType==='apply_form_connection'?
    {...next,actions:next.actions.map((item:Action,index:number)=>index===next.actions.length-1?
      scopedFormConnection(item,formScope):item)}:next;
   change(scoped);setSelectedNode('action-'+(scoped.actions.length-1));
  }
  catch(error){report(error)}
 };
 const onErrorMessage='The backend validates rule schemas, child workflow cycles, workspace scope, and permissions before publication.';
 if(!admin)return <p role="alert">Workflow configuration requires administrator permissions.</p>;
 return <div className="wind-studio" data-surface="admin-workflow-canvas">
  <Card className="wind-surface">
   <div className="wind-section-head"><div><h2>Workflow Builder</h2>
    <p>Build bounded automations with Apollo nodes. Versioned publishing protects active rules.</p></div>
    <div className="wind-actions"><Button size="sm" disabled={busy} onClick={()=>void make()}><Plus size={16}/> New workflow</Button>
    <Button size="sm" variant="outline" onClick={()=>setRefresh(x=>x+1)}><RefreshCw size={16}/> Refresh</Button></div>
   </div>
   <div className="wind-studio-register">{rules.map(rule=><Button key={rule.id} size="sm" disabled={busy}
    variant={selectedId===rule.id?'default':'outline'}
    onClick={()=>{if(dirty&&!window.confirm('Discard unsaved workflow edits?'))return;void open(rule.id)}}>
    {rule.name}<Badge variant={rule.enabled?'success':'secondary'}>{rule.enabled?'Enabled':'Paused'}</Badge></Button>)}</div>
  </Card>
  {!draft||!live?<Card className="wind-surface wind-empty"><Workflow size={24}/><strong>Select or create a workflow</strong>
   <span>Only administrators can author automations.</span></Card>:<>
   <Card className="wind-surface">
    <div className="wind-section-head"><div><h2>{draft.name}</h2><p>Edits are private until published.</p></div>
      <div className="wind-actions">
       <Button size="sm" variant="outline" disabled={busy||!dirty} onClick={()=>void save()}><Save size={15}/> Save draft</Button>
       <Button size="sm" variant="outline" disabled={busy} onClick={()=>void review()}>Review impact</Button>
       <Button size="sm" disabled={busy||dirty||!impact||impact.blocked} onClick={()=>void publish()}><Send size={15}/> Publish</Button>
       <Button size="sm" variant="outline" onClick={()=>setShowHistory(!showHistory)}><Undo2 size={15}/> Versions</Button>
      </div></div>
    <div className="wind-studio-fields">
     <label>Workflow name<Input value={draft.name} onChange={e=>change({...draft,name:e.target.value})}/></label>
     <label>Description<Input value={draft.description} onChange={e=>change({...draft,description:e.target.value})}/></label>
    </div>
    <div className="wind-actions">
     <label className="wind-inline"><input type="checkbox" checked={draft.enabled}
      onChange={e=>change({...draft,enabled:e.target.checked})}/> Enabled after publishing</label>
     <label className="wind-inline"><input type="checkbox" checked={draft.child_only}
      onChange={e=>change({...draft,child_only:e.target.checked})}/> Child-only workflow</label>
    </div>
    {impact&&<div className="wind-note" role="status">
     {impact.blocked?'Activation blocked: '+impact.blockers.join('; '):'Activation checks passed.'}
     {' '}In-flight workflow jobs: {impact.pending_workflow_jobs}.
    </div>}
    <WorkflowApproval workflowId={live.id} csrf={csrf} role={role} dirty={dirty} revision={approvalRevision}
      onError={onError} onNotice={onNotice}/>
    {showHistory&&<div className="wind-history" aria-label="Workflow versions">
     {history.map(item=><div key={item.version}><strong>Version {item.version}</strong>
      <small>{item.created_at}</small><Button size="xs" variant="outline" onClick={()=>void rollback(item.version)}>Restore as new version</Button>
      </div>)}</div>}
   </Card>
   <WorkflowCustomControls controls={draft.custom_controls}
     onChange={controls=>change({...draft,custom_controls:controls})} onError={onError}/>
   <div className="wind-studio-workspace">
    <Card className="wind-surface">
     <div className="wind-section-head"><div><h2>Workflow canvas</h2>
      <p>Trigger → all conditions must match → actions execute in order.</p></div></div>
     <div className="wind-canvas" aria-label="Apollo workflow diagram">
      <ReactFlowProvider><BaseCanvas key={live.id} nodes={graph.nodes} edges={graph.edges}
       nodeTypes={NODE_TYPES} onNodeClick={(_,node)=>setSelectedNode(node.id)}
       mode="view" fitView showBackground minZoom={0.25}>
       <Panel position="bottom-right"><CanvasZoomControls/></Panel>
      </BaseCanvas></ReactFlowProvider>
     </div>
     <div className="wind-actions">
      <Button size="sm" variant="outline" onClick={addCondition} disabled={draft.conditions.length>=6}><Plus size={15}/> Add condition</Button>
      <label className="wind-inline">Action<select aria-label="New workflow action type"
       value={newActionType} onChange={e=>setNewActionType(e.target.value)}>
       {allowedWorkflowActions(draft.trigger).filter(x=>TYPE_CHOICES.includes(x)).map(type=><option key={type} value={type}>{type.replaceAll('_',' ')}</option>)}
      </select></label>
      <Button size="sm" variant="outline" onClick={addAction} disabled={draft.actions.length>=8||!allowedWorkflowActions(draft.trigger).includes(newActionType)}><Plus size={15}/> Add action</Button>
     </div>
     <div className="wind-actions">
      <label className="wind-inline">Sample entity ID<Input aria-label="Sample entity ID" value={sampleId}
       onChange={e=>setSampleId(e.target.value)} placeholder="Existing record ID"/></label>
      <Button size="sm" variant="outline" disabled={busy||!sampleId} onClick={()=>void simulate()}>Preview rule (no writes)</Button>
     </div>
     {preview!==null&&<pre className="wind-rule-preview">{JSON.stringify(preview,null,2)}</pre>}
     <p className="wind-note">Canvas nodes cannot be rewired into branches. The Python rules engine governs all behavior and validates definitions before publishing.</p>
    </Card>
    <Card className="wind-surface wind-inspector">
     <div className="wind-section-head"><div><h2>Node configuration</h2><p>Select a node to edit the rule.</p></div></div>
     {selectedNode==='trigger'&&<div className="wind-form">
      <label>Event trigger<select value={draft.trigger} onChange={e=>setTrigger(e.target.value)}>
       {Object.entries(workflowTriggers).map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select></label>
      {draft.trigger==='form_submitted'&&<label>Form scope<select value={String(formScope||'')}
       onChange={e=>{
        const other=draft.conditions.filter(x=>x.field!=='form_id');
        change({...draft,conditions:[{field:'form_id',operator:'is',value:Number(e.target.value)},...other]});
       }}>{formScopes.map(f=><option key={f.id} value={f.id}>{f.name}</option>)}</select></label>}
     </div>}
     {condition&&<div className="wind-form">
      <h3>Condition {conditionIndex+1}</h3>
      <label>Field<select value={condition.field} onChange={e=>{
       const field=e.target.value;
       const initial=['form_id','submitted_by','webhook_id','work_item_id','assigned_to'].includes(field)?
        (field==='form_id'?(Number(formScope)||formScopes[0]?.id||0):
         ['submitted_by','assigned_to'].includes(field)?(members[0]?.id||0):
         field==='work_item_id'?(workItems[0]?.id||0):
         field==='webhook_id'?(incomingHooks[0]?.id||0):0):
        workflowDefaultConditionValue(field,draft.trigger);
       const formField=scopedFields.find(item=>field==='answer:'+item.id);
       patchCondition({field,value:formField?(formField.type==='checkbox'?'false':formField.options?.[0]||''):initial,operator:'is'});
      }}>{[...new Set([...selectableFields,condition.field])].map(f=><option key={f} value={f}>
       {f.startsWith('answer:')?'Answer: '+(scopedFields.find(item=>'answer:'+item.id===f)?.label||f.slice(7)):f}
      </option>)}</select></label>
      <label>Comparison<select value={condition.operator} onChange={e=>patchCondition({operator:e.target.value})}>
       {conditionOperators(condition.field,answerField?.type).map(op=><option key={op} value={op}>{op}</option>)}</select></label>
      <label>Value{condition.field==='form_id'?<select value={String(condition.value)} onChange={e=>patchCondition({value:Number(e.target.value)})}>
       {formScopes.map(f=><option key={f.id} value={f.id}>{f.name}</option>)}</select>:
       ['assigned_to','submitted_by'].includes(condition.field)?<select value={String(condition.value)}
        onChange={e=>patchCondition({value:Number(e.target.value)})}>
        <option value="">Select a workspace member</option>
        {members.map(member=><option key={member.id} value={member.id}>{member.name}</option>)}</select>:
       condition.field==='work_item_id'?<select value={String(condition.value)}
        onChange={e=>patchCondition({value:Number(e.target.value)})}>
        <option value="">Select a work item</option>
        {workItems.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select>:
       condition.field==='webhook_id'?<select value={String(condition.value)}
        onChange={e=>patchCondition({value:Number(e.target.value)})}>
        <option value="">Select an incoming webhook</option>
        {incomingHooks.map(hook=><option key={hook.id} value={hook.id}>{hook.name}</option>)}</select>:
       answerField&&['select','radio'].includes(answerField.type)?<select value={String(condition.value)}
        onChange={e=>patchCondition({value:e.target.value})}>
        {(answerField.options||[]).map(option=><option key={option} value={option}>{option}</option>)}</select>:
       answerField?.type==='checkbox'?<select value={String(condition.value)}
        onChange={e=>patchCondition({value:e.target.value})}>
        <option value="false">Unchecked</option><option value="true">Checked</option></select>:
       conditionValueChoices(condition.field,draft.trigger).length?<select value={String(condition.value)}
        onChange={e=>patchCondition({value:e.target.value})}>
        {conditionValueChoices(condition.field,draft.trigger).map(choice=><option key={choice} value={choice}>{choice}</option>)}</select>:
       <Input value={String(condition.value??'')} onChange={e=>patchCondition({value:
        ['webhook_id','work_item_id'].includes(condition.field)?Number(e.target.value):e.target.value})}/>}</label>
      <Button size="sm" variant="outline" onClick={()=>{
       try{change(removeWorkflowCondition(draft,conditionIndex));setSelectedNode('trigger')}catch(error){report(error)}
      }}><Trash2 size={15}/> Remove condition</Button>
     </div>}
     {action&&<div className="wind-form">
      <h3>Action {actionIndex+1}</h3>
      <label>Action type<select value={action.type} onChange={e=>{
       const type=e.target.value;
       const generated=addWorkflowAction({...draft,actions:draft.actions.filter((_,i)=>i!==actionIndex)},type);
       const nextAction=generated.actions.at(-1)!;
       try{
        const replacement=type==='apply_form_connection'?scopedFormConnection(nextAction,formScope):nextAction;
        change({...draft,actions:draft.actions.map((a,i)=>i===actionIndex?replacement:a)});
       }catch(error){report(error)}
      }}>{allowedWorkflowActions(draft.trigger).map(x=><option key={x} value={x}>{x.replaceAll('_',' ')}</option>)}</select></label>
      {(action.type==='set_status'||action.type==='set_priority'||action.type==='set_review_status')&&<label>Value<select
       value={String(action.value||'')} onChange={e=>patchAction({value:e.target.value})}>
       {(action.type==='set_status'?STATUSES:action.type==='set_priority'?PRIORITIES:['in_review','completed','rejected'])
        .map(value=><option key={value} value={value}>{value}</option>)}
      </select></label>}
      {action.type==='add_comment'&&<label>Comment<Input value={String(action.body||'')}
       onChange={e=>patchAction({body:e.target.value})}/></label>}
      {action.type==='create_alert'&&<div className="wind-form" data-surface="workflow-alert-config">
       <label>Severity<select aria-label="Alert severity" value={String(action.severity||'warning')}
        onChange={e=>patchAction({severity:e.target.value})}>
        <option value="critical">Critical</option><option value="warning">Warning</option><option value="info">Information</option>
       </select></label>
       <label>Alert title<Input value={String(action.title||'')} maxLength={140}
        onChange={e=>patchAction({title:e.target.value})}/></label>
       <label>Alert message<Input value={String(action.message||'')} maxLength={600}
        onChange={e=>patchAction({message:e.target.value})}/></label>
       <label>Notify<select aria-label="Alert recipient" value={String(action.recipient||'actor')}
        onChange={e=>patchAction({recipient:e.target.value,user_id:null})}>
        {!['task_due_today','task_due_soon','task_overdue','webhook_received','integration_failed'].includes(draft.trigger)&&<option value="actor">Triggering user</option>}
        {['task_created','task_status_changed','task_priority_changed',
          'task_due_today','task_due_soon','task_overdue','approval_required'].includes(draft.trigger)&&
         <option value="assignee">Task assignee</option>}
        <option value="member">Specific workspace member</option>
        <option value="owners">Workspace owners</option><option value="admins">Owners and administrators</option>
       </select></label>
       {action.recipient==='member'&&<label>Recipient member<select aria-label="Alert recipient member"
        value={String(action.user_id||'')} onChange={e=>patchAction({user_id:e.target.value?Number(e.target.value):null})}>
        <option value="">Choose member</option>
        {members.map(member=><option key={member.id} value={member.id}>{member.name} ({member.role})</option>)}
       </select></label>}
       <label>Escalate if unacknowledged after (minutes; 0 disables)<Input type="number"
        min={0} max={10080} step={1} value={Number(action.escalate_after_minutes??0)}
        onChange={e=>patchAction({escalate_after_minutes:Number(e.target.value)})}/></label>
       <p className="wind-note">Alerts are stored in the selected recipients’ in-app inbox. They are not sent by email or Teams.</p>
      </div>}
      {action.type==='create_task'&&<>
       <label>Task title<Input value={String(action.title||'')} onChange={e=>patchAction({title:e.target.value})}/></label>
       <label>Priority<select value={String(action.priority||'medium')} onChange={e=>patchAction({priority:e.target.value})}>
        {PRIORITIES.map(p=><option key={p} value={p}>{p}</option>)}</select></label></>}
      {action.type==='create_work_item'&&<>
       <label>Name<Input value={String(action.name||'')} onChange={e=>patchAction({name:e.target.value})}/></label>
       <label>Description<Input value={String(action.description||'')}
        onChange={e=>patchAction({description:e.target.value})}/></label></>}
      {['assign_task','send_webhook','run_workflow','apply_form_connection'].includes(action.type)&&
       <WorkflowActionAdvanced action={action} parentId={live.id} trigger={draft.trigger}
        rules={rules} hooks={hooks} members={members} scopedFormId={Number(formScope)||null}
        scopedFormName={formScopes.find(item=>item.id===Number(formScope))?.name}
        onChange={next=>patchAction(next)} onError={onError}/>}
      <div className="wind-actions">
       <Button size="xs" variant="outline" onClick={()=>{change({...draft,actions:moveWorkflowAction(draft,actionIndex,-1).actions});setSelectedNode('action-'+(actionIndex-1))}}
        disabled={actionIndex===0}><ArrowUp size={14}/> Move up</Button>
       <Button size="xs" variant="outline" onClick={()=>{change({...draft,actions:moveWorkflowAction(draft,actionIndex,1).actions});setSelectedNode('action-'+(actionIndex+1))}}
        disabled={actionIndex===draft.actions.length-1}><ArrowDown size={14}/> Move down</Button>
       <Button size="xs" variant="outline" disabled={draft.actions.length===1} onClick={()=>{
        try{change(removeWorkflowAction(draft,actionIndex));setSelectedNode('trigger')}catch(error){report(error)}
       }}><Trash2 size={14}/> Remove</Button>
      </div>
     </div>}
     {!selectedNode&&<p className="quiet">Select an Apollo node to edit its trigger, condition, or action.</p>}
     <p className="wind-note">{onErrorMessage}</p>
    </Card>
   </div>
   <Card className="wind-surface" data-surface="workflow-run-diagnostics">
    <div className="wind-section-head"><div><h2>Recent executions and diagnostics</h2>
     <p>Read-only records from the Python workflow and durable delivery engines.</p></div></div>
    <h3>Workflow execution history</h3>
    <div className="wind-history">{runs.slice(0,12).map(record=><details key={record.id}>
     <summary><strong>{record.workflow_name}</strong> · {record.result} · {record.created_at}</summary>
     <p>Run #{record.id} · {record.trigger_type} · version {record.workflow_version||'unknown'}
      {record.parent_workflow?' · parent '+record.parent_workflow:''}</p>
     {record.details&&<pre className="wind-rule-preview">{record.details}</pre>}
    </details>)}{!runs.length&&<p className="quiet">No workflow runs yet.</p>}</div>
    <h3>Durable workflow jobs</h3>
    <div className="wind-history">{jobs.slice(0,12).map(job=><details key={job.id}>
     <summary>Job #{job.id} · {job.status} · attempts {job.attempts}/{job.max_attempts}</summary>
     <p>Workflow #{job.workflow_id} · {job.created_at}</p>
     {job.last_error&&<pre className="wind-rule-preview">{job.last_error}</pre>}
    </details>)}{!jobs.length&&<p className="quiet">No queued workflow jobs.</p>}</div>
    <h3>Outgoing webhook deliveries</h3>
    <div className="wind-history">{deliveries.slice(0,12).map(delivery=><details key={delivery.id}>
     <summary>Delivery #{delivery.id} · {delivery.status} · attempts {delivery.attempts}</summary>
     <p>Hook #{delivery.hook_id} · {delivery.created_at} · HTTP {delivery.response_status||'—'}</p>
     {delivery.last_error&&<pre className="wind-rule-preview">{delivery.last_error}</pre>}
    </details>)}{!deliveries.length&&<p className="quiet">No outgoing deliveries.</p>}</div>
    <p className="wind-note">Jobs and webhooks retry only under the existing backend schedule. No unverified manual retry endpoint is exposed.</p>
   </Card>
  </>}
 </div>;
}
