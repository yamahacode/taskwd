import test from 'node:test';
import assert from 'node:assert/strict';
import {addWorkflowControl,patchWorkflowControl,removeWorkflowControl,
 compatibleChildWorkflows,setChildInputMapping,setChildOutputMapping,
 removeChildOutputMapping,conditionValueChoices,conditionOperators,scopedFormConnection} from './workflowAdvancedModel.mjs';

test('custom controls conform to Python key, type, uniqueness and numeric defaults',()=>{
 const initial={custom_controls:[]};
 const one=addWorkflowControl(initial,{key:'review_count',label:'Review count',type:'number',default:'0'});
 assert.equal(one.custom_controls[0].key,'review_count');
 assert.deepEqual(initial.custom_controls,[]);
 assert.throws(()=>addWorkflowControl(one,{key:'review_count',label:'Duplicate',type:'text',default:''}),/unique/i);
 assert.throws(()=>addWorkflowControl(initial,{key:'wrong-key',label:'Bad',type:'text',default:''}),/key/i);
 assert.throws(()=>addWorkflowControl(initial,{key:'count',label:'Count',type:'number',default:'abc'}),/numeric/i);
 assert.throws(()=>addWorkflowControl(initial,{key:'empty',label:'Empty',type:'number',default:''}),/numeric/i);
 let max=initial;
 for(let i=0;i<8;i++)max=addWorkflowControl(max,{key:'control_'+i,label:'Control '+i,type:'text',default:''});
 assert.throws(()=>addWorkflowControl(max,{key:'extra',label:'Extra',type:'text',default:''}),/eight/i);
});
test('existing controls are updated/removed without mutating earlier definition',()=>{
 const original={custom_controls:[{key:'notes',label:'Notes',type:'text',default:'draft'}]};
 const updated=patchWorkflowControl(original,0,{label:'Review notes'});
 assert.equal(original.custom_controls[0].label,'Notes');
 assert.equal(updated.custom_controls[0].label,'Review notes');
 assert.deepEqual(removeWorkflowControl(updated,0).custom_controls,[]);
});
test('eligible child workflows match trigger and exclude self and archived rules',()=>{
 const parent={id:3,trigger:'task_created'};
 const items=[{id:3,trigger:'task_created'},{id:4,trigger:'task_created',custom_controls:[]},
  {id:5,trigger:'invoice_paid'},{id:6,trigger:'task_created',archived_at:'2025-01-01'}];
 assert.deepEqual(compatibleChildWorkflows(items,parent).map(item=>item.id),[4]);
});
test('child input mapping uses only declared controls and fields, and supports removing mapping',()=>{
 const action={type:'run_workflow',workflow_id:4,input_mapping:{},output_mapping:{},on_failure:'fail'};
 const child={id:4,custom_controls:[{key:'site',label:'Site',type:'text'}]};
 const mapped=setChildInputMapping(action,child,'task_created','site','title');
 assert.deepEqual(mapped.input_mapping,{site:'title'});
 assert.deepEqual(action.input_mapping,{});
 assert.deepEqual(setChildInputMapping(mapped,child,'task_created','site','').input_mapping,{});
 assert.throws(()=>setChildInputMapping(action,child,'task_created','missing','title'),/control/i);
 assert.throws(()=>setChildInputMapping(action,child,'task_created','site','invoice_number'),/field/i);
});
test('child output mapping validates target names and source fields',()=>{
 const base={type:'run_workflow',output_mapping:{}};
 const mapped=setChildOutputMapping(base,'follow_up_id','created_task_id');
 assert.deepEqual(mapped.output_mapping,{follow_up_id:'created_task_id'});
 assert.deepEqual(removeChildOutputMapping(mapped,'follow_up_id').output_mapping,{});
 assert.throws(()=>setChildOutputMapping(base,'Bad-ID','created_task_id'),/destination/i);
 assert.throws(()=>setChildOutputMapping(base,'tracking_id','made_up'),/output/i);
});
test('condition editors only offer backend valid operators and values',()=>{
 assert.deepEqual(conditionValueChoices('status','task_created'),['backlog','todo','progress','done']);
 assert.deepEqual(conditionValueChoices('status','invoice_paid'),['paid','unpaid']);
 assert.deepEqual(conditionValueChoices('currency','invoice_paid'),['EUR','USD','GBP','CAD','AUD','INR']);
 assert.deepEqual(conditionOperators('title'),['is','is_not','contains']);
 assert.deepEqual(conditionOperators('priority'),['is','is_not']);
 assert.deepEqual(conditionOperators('answer:notes','text'),['is','is_not','contains']);
 assert.deepEqual(conditionOperators('answer:approved','checkbox'),['is','is_not']);
});

test('form connection actions use the same scoped form as the submission trigger',()=>{
 const action={type:'apply_form_connection',form_id:null};
 assert.deepEqual(scopedFormConnection(action,42),{type:'apply_form_connection',form_id:42});
 assert.equal(action.form_id,null);
 assert.throws(()=>scopedFormConnection(action,0),/scope/i);
});

test('integration failure status uses delivery states, never task states',()=>{
 assert.deepEqual(conditionValueChoices('status','integration_failed'),
  ['pending','running','retry','done','dead']);
});
