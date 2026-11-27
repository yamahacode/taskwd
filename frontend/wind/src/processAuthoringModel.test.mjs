import test from 'node:test';
import assert from 'node:assert/strict';
import { changeStepType, bindStepForm, setStepAssignee, addConditionalRoute,
 updateConditionalRoute, removeConditionalRoute, setProcessMapping, moveProcessStep, setFormMappingForSource, parseRouteComparison,
 processAuthoringIssues } from './processAuthoringModel.mjs';

const initial=[
 {key:'request',title:'Request',type:'task',required_fields:['severity'],next:'approve'},
 {key:'approve',title:'Approve',type:'approval',on_reject:'final'},
 {key:'final',title:'Finish',type:'task'}
];
test('changing a step to automation strips forbidden form and rejection properties',()=>{
 const result=changeStepType([{key:'start',type:'task'},
 {key:'approval',type:'approval',form_id:2,form_version:1,
  field_map:{severity:'level'},on_reject:'finish'}],'approval','automation')[1];
 assert.deepEqual(result,{key:'approval',type:'automation'});
});
test('changing approval to task removes rejection route but preserves valid form binding',()=>{
 const result=changeStepType([{key:'start',type:'task'},
 {key:'approval',type:'approval',form_id:2,form_version:3,
  field_map:{severity:'level'},on_reject:'finish'}],'approval','task')[1];
 assert.equal(result.on_reject,undefined);
 assert.equal(result.form_id,2);
 assert.equal(result.form_version,3);
});
test('unbinding forms removes mapping and version rather than submitting orphan fields',()=>{
 const steps=bindStepForm([{key:'request',type:'form',form_id:5,form_version:2,
  field_map:{ref:'lookup'}}],'request',null);
 assert.deepEqual(steps,[{key:'request',type:'form'}]);
});
test('binding a published form pins its version and resets mappings',()=>{
 const steps=bindStepForm([{key:'request',type:'form'}],'request',{id:9,version:4});
 assert.deepEqual(steps,[{key:'request',type:'form',form_id:9,form_version:4,field_map:{}}]);
});
test('clearing explicit assignee removes property; setting id enforces positive integer',()=>{
 const steps=[{key:'request',type:'task',assignee_id:4}];
 assert.deepEqual(setStepAssignee(steps,'request',null),[{key:'request',type:'task'}]);
 assert.equal(setStepAssignee(steps,'request',7)[0].assignee_id,7);
 assert.throws(()=>setStepAssignee(steps,'request',0),/assignee/i);
});
test('form mapping uses process-key to field-ID, clears old destination, blocks duplicates',()=>{
 const steps=[{key:'request',type:'form',form_id:9,form_version:2,field_map:{case:'lookup'}}];
 const next=setProcessMapping(steps,'request','case','severity');
 assert.deepEqual(next[0].field_map,{case:'severity'});
 const cleared=setProcessMapping(next,'request','case','');
 assert.deepEqual(cleared[0].field_map,{});
 assert.throws(()=>setProcessMapping(next,'request','invalid-key','level'),/identifier/i);
});
test('conditional routes preserve typed equals values and honor 8-route cap and forward-only targets',()=>{
 const withRoute=addConditionalRoute(initial,'request');
 assert.equal(withRoute[0].routes.length,1);
 assert.equal(withRoute[0].routes[0].to,'approve');
 const changed=updateConditionalRoute(withRoute,'request',0,{field:'severity',equals:true,to:'final'});
 assert.deepEqual(changed[0].routes,[{field:'severity',equals:true,to:'final'}]);
 assert.deepEqual(removeConditionalRoute(changed,'request',0)[0].routes,[]);
 assert.throws(()=>addConditionalRoute(initial,'final'),/later step/i);
 const full=[{...initial[0],routes:Array(8).fill({field:'severity',equals:'high',to:'approve'})},...initial.slice(1)];
 assert.throws(()=>addConditionalRoute(full,'request'),/8/);
 assert.throws(()=>updateConditionalRoute(withRoute,'request',0,{to:'request'}),/later step/i);
});
test('moving steps refuses to make process backward or first approval; does not mutate source',()=>{
 assert.throws(()=>moveProcessStep(initial,'approve',-1),/first/i);
 assert.throws(()=>moveProcessStep(initial,'approve',1),/later|forward/i);
 const plain=[{key:'a',type:'task'},{key:'b',type:'task'},{key:'c',type:'approval'}];
 assert.deepEqual(moveProcessStep(plain,'b',1).map(s=>s.key),['a','c','b']);
 assert.deepEqual(plain.map(s=>s.key),['a','b','c']);
});
test('preflight rejects invalid route names, missing form binding and repeated required keys',()=>{
 assert.deepEqual(processAuthoringIssues({name:'Valid',steps:initial}),[]);
 const bad={name:'',steps:[{key:'request',title:'',type:'form',
  field_map:{id:'x'},required_fields:['bad-name','bad-name'],
  routes:[{field:'bad-name',equals:'y',to:'request'}]}]};
 const issues=processAuthoringIssues(bad);
 assert.ok(issues.length>=4,issues.join(' | '));
});

test('form field mapping edits are authored by source field and can be cleared',()=>{
 const steps=[{key:'form',type:'form',form_id:8,form_version:1,
  field_map:{case:'request_no',priority:'severity'}}];
 const revised=setFormMappingForSource(steps,'form','request_no','case_reference');
 assert.deepEqual(revised[0].field_map,{priority:'severity',case_reference:'request_no'});
 const cleared=setFormMappingForSource(revised,'form','severity','');
 assert.deepEqual(cleared[0].field_map,{case_reference:'request_no'});
 assert.throws(()=>setFormMappingForSource(revised,'form','severity','bad-key'),/identifier/i);
});
test('conditional comparison editor preserves number and boolean types',()=>{
 assert.equal(parseRouteComparison('number','5'),5);
 assert.equal(parseRouteComparison('boolean','false'),false);
 assert.equal(parseRouteComparison('text','5'),'5');
 assert.throws(()=>parseRouteComparison('number','NaN'),/number/i);
});
