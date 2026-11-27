/** Backend-aligned, immutable edits for the bounded TaskAFDY rule workflow editor. */
export const workflowTriggers={
 task_created:'Task created',task_status_changed:'Task status changed',
 task_priority_changed:'Task priority changed',task_due_today:'Task due today',
 task_due_soon:'Task due in 1–3 days',task_overdue:'Task overdue',
 approval_required:'Process approval required',integration_failed:'Outgoing webhook delivery failed',
 work_item_created:'Work Item created',invoice_paid:'Invoice marked paid',
 form_submitted:'Internal form submitted',webhook_received:'Incoming webhook received'
};
const taskTriggers=new Set(['task_created','task_status_changed','task_priority_changed','task_due_today','task_due_soon','task_overdue','approval_required']);
const fieldsByEntity={
 tasks:['status','priority','title','work_item_id','assigned_to'],
 work_item_created:['name'],invoice_paid:['status','currency','invoice_number'],
 form_submitted:['form_id','submitted_by'],webhook_received:['webhook_name','webhook_id'],integration_failed:['hook_id','attempts','status']
};
export function workflowConditionFields(trigger){
 return [...(taskTriggers.has(trigger)?fieldsByEntity.tasks:fieldsByEntity[trigger]||[])];
}
export function allowedWorkflowActions(trigger){
 if(['approval_required','integration_failed'].includes(trigger))return ['create_alert','run_workflow'];
 if(taskTriggers.has(trigger))return ['set_status','set_priority','add_comment','assign_task','create_task','run_workflow','send_webhook','create_alert'];
 if(trigger==='form_submitted')return ['create_work_item','create_task','set_review_status','apply_form_connection','run_workflow','send_webhook','create_alert'];
 if(trigger==='webhook_received')return ['create_work_item','create_task','run_workflow','send_webhook','create_alert'];
 return ['create_task','run_workflow','send_webhook','create_alert'];
}
export function workflowAction(type){
 const known={
  set_status:{type,value:'progress'},set_priority:{type,value:'high'},
  add_comment:{type,body:'Please review this task.'},
  assign_task:{type,user_id:null},
  create_task:{type,title:'Follow-up task',priority:'medium'},
  create_work_item:{type,name:'New work item',description:''},
  set_review_status:{type,value:'in_review'},
  apply_form_connection:{type,form_id:null},
  run_workflow:{type,workflow_id:null,input_mapping:{},output_mapping:{},on_failure:'fail'},
  send_webhook:{type,hook_id:null},
  create_alert:{type,severity:'warning',title:'Attention required',message:'Review this item',recipient:'actor',user_id:null,escalate_after_minutes:0}
 };
 if(!Object.hasOwn(known,type))throw new Error('Unsupported action type');
 return known[type];
}
export function newWorkflowRule(){
 return {name:'New workflow',description:'',trigger:'task_created',conditions:[],
  actions:[workflowAction('set_priority')],enabled:false,child_only:false,custom_controls:[]};
}
export function changeWorkflowTrigger(rule,trigger,formId){
 if(!Object.hasOwn(workflowTriggers,trigger))throw new Error('Invalid workflow trigger');
 if(trigger===rule.trigger)return rule;
 const action=['task_due_today','task_due_soon','task_overdue',
   'approval_required','integration_failed'].includes(trigger)?'create_alert':
   taskTriggers.has(trigger)?'set_priority':'create_task';
 const conditions=trigger==='form_submitted'&&Number.isInteger(formId)&&formId>0?
  [{field:'form_id',operator:'is',value:formId}]:[];
 const initial=workflowAction(action);
 if(action==='create_alert')initial.recipient=trigger==='integration_failed'?'owners':'assignee';
 return {...rule,trigger,conditions,actions:[initial]};
}
/** Keep the initial condition value aligned across draft creation and inspector edits. */
export function workflowDefaultConditionValue(field,trigger){
 if(field==='status')return trigger==='integration_failed'?'dead':
   trigger==='invoice_paid'?'unpaid':'todo';
 const defaults={priority:'medium',form_id:1,submitted_by:1,assigned_to:1,
  work_item_id:1,webhook_id:1,invoice_number:'',currency:'EUR'};
 return defaults[field]??'';
}
export function addWorkflowCondition(rule){
 if(rule.conditions.length>=6)throw new Error('Use at most six conditions.');
 const field=workflowConditionFields(rule.trigger)[0];
 if(!field)throw new Error('This trigger has no editable condition fields.');
 return {...rule,conditions:[...rule.conditions,{field,operator:'is',
  value:workflowDefaultConditionValue(field,rule.trigger)}]};
}
export function patchWorkflowCondition(rule,index,patch){
 return {...rule,conditions:rule.conditions.map((c,i)=>i===index?{...c,...patch}:c)};
}
export function removeWorkflowCondition(rule,index){
 if(rule.trigger==='form_submitted'&&rule.conditions[index]?.field==='form_id')
   throw new Error('Form submission workflows require a form scope.');
 return {...rule,conditions:rule.conditions.filter((_,i)=>i!==index)};
}
export function addWorkflowAction(rule,type){
 if(rule.actions.length>=8)throw new Error('Use at most eight actions.');
 if(!allowedWorkflowActions(rule.trigger).includes(type))throw new Error('Action unavailable for this trigger');
 const action=workflowAction(type);
 if(type==='create_alert'&&['task_due_today','task_due_soon','task_overdue','approval_required'].includes(rule.trigger))action.recipient='assignee';
 if(type==='create_alert'&&['webhook_received','integration_failed'].includes(rule.trigger))action.recipient='owners';
 return {...rule,actions:[...rule.actions,action]};
}
export function patchWorkflowAction(rule,index,patch){
 return {...rule,actions:rule.actions.map((a,i)=>i===index?{...a,...patch}:a)};
}
export function moveWorkflowAction(rule,index,delta){
 const next=index+delta;if(next<0||next>=rule.actions.length)return rule;
 const actions=[...rule.actions];[actions[index],actions[next]]=[actions[next],actions[index]];
 return {...rule,actions};
}
export function removeWorkflowAction(rule,index){
 if(rule.actions.length===1)throw new Error('Workflows require at least one action.');
 return {...rule,actions:rule.actions.filter((_,i)=>i!==index)};
}
