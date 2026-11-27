import test from 'node:test';
import assert from 'node:assert/strict';
import { newWorkflowRule, changeWorkflowTrigger, addWorkflowCondition,
  addWorkflowAction, moveWorkflowAction, patchWorkflowAction, removeWorkflowAction,
  allowedWorkflowActions, workflowConditionFields, workflowDefaultConditionValue } from './workflowDraftModel.mjs';

test('new workflow draft is paused and uses a supported task trigger',()=>{
 const rule=newWorkflowRule();
 assert.equal(rule.enabled,false);
 assert.equal(rule.trigger,'task_created');
 assert.equal(rule.actions[0].type,'set_priority');
});
test('trigger changes discard incompatible task rules and actions',()=>{
 let rule=newWorkflowRule();
 rule=addWorkflowCondition(rule);
 rule=changeWorkflowTrigger(rule,'invoice_paid');
 assert.deepEqual(rule.conditions,[]);
 assert.deepEqual(rule.actions,[{type:'create_task',title:'Follow-up task',priority:'medium'}]);
 assert.ok(allowedWorkflowActions('invoice_paid').includes('create_task'));
 assert.ok(allowedWorkflowActions('invoice_paid').includes('run_workflow'));
 assert.ok(allowedWorkflowActions('invoice_paid').includes('send_webhook'));
});
test('form submission rules require a scoped form condition',()=>{
 const rule=changeWorkflowTrigger(newWorkflowRule(),'form_submitted',9);
 assert.equal(rule.conditions[0].field,'form_id');
 assert.equal(rule.conditions[0].value,9);
 assert.ok(workflowConditionFields('form_submitted').includes('form_id'));
});
test('actions preserve their order and stable values',()=>{
 let rule=newWorkflowRule();
 rule=addWorkflowAction(rule,'create_task');
 rule=patchWorkflowAction(rule,1,{title:'Review failure'});
 const moved=moveWorkflowAction(rule,1,-1);
 assert.equal(moved.actions[0].title,'Review failure');
 assert.equal(rule.actions[1].title,'Review failure');
 const removed=removeWorkflowAction(moved,0);
 assert.equal(removed.actions.length,1);
});
test('limits reject invalid additions and enforce at least one action',()=>{
 let rule=newWorkflowRule();
 assert.throws(()=>removeWorkflowAction(rule,0),/one action/);
 for(let i=0;i<6;i++)rule=addWorkflowCondition(rule);
 assert.throws(()=>addWorkflowCondition(rule),/six/);
 for(let i=1;i<8;i++)rule=addWorkflowAction(rule,'set_priority');
 assert.throws(()=>addWorkflowAction(rule,'set_priority'),/eight/);
});

test('create alert is available from task, form and webhook rules',()=>{
 for(const trigger of ['task_created','form_submitted','webhook_received']){
  assert.ok(allowedWorkflowActions(trigger).includes('create_alert'));
  const next=addWorkflowAction(changeWorkflowTrigger(newWorkflowRule(),trigger,1),'create_alert');
  const alert=next.actions.at(-1);
  assert.deepEqual(alert,{type:'create_alert',severity:'warning',title:'Attention required',
   message:'Review this item',recipient:trigger==='webhook_received'?'owners':'actor',user_id:null,escalate_after_minutes:0});
 }
});

test('scheduled deadline alerts default to the task assignee',()=>{
 const rule=changeWorkflowTrigger(newWorkflowRule(),'task_due_today');
 assert.equal(addWorkflowAction(rule,'create_alert').actions.at(-1).recipient,'assignee');
});

test('operational P0 triggers expose alert actions and safe recipients',()=>{
 for(const trigger of ['task_due_soon','task_overdue','approval_required','integration_failed']){
  const draft=changeWorkflowTrigger(newWorkflowRule(),trigger);
  assert.ok(allowedWorkflowActions(trigger).includes('create_alert'));
  assert.equal(draft.actions[0].type, 'create_alert');
  const alert=draft.actions[0].type==='create_alert'?draft.actions[0]:addWorkflowAction(draft,'create_alert').actions.at(-1);
  assert.equal(alert.recipient,trigger==='integration_failed'?'owners':'assignee');
 }
});

test('status defaults use the delivery domain for integration failures',()=>{
 assert.equal(workflowDefaultConditionValue('status','integration_failed'),'dead');
 assert.equal(workflowDefaultConditionValue('status','invoice_paid'),'unpaid');
 assert.equal(workflowDefaultConditionValue('status','task_created'),'todo');
 assert.equal(addWorkflowCondition(changeWorkflowTrigger(newWorkflowRule(),'invoice_paid')).conditions[0].value,'unpaid');
});
