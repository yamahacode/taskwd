import test from 'node:test';
import assert from 'node:assert/strict';
import { visibleFormFields, fieldsInStage, cleanFormAnswers } from './formSubmissionModel.mjs';

const fields=[
 {id:'service',type:'select',options:['IT','HR'],show_if:null,step_id:'request',required:true},
 {id:'detail',type:'select',options:['Hardware','Software'],show_if:{field:'service',equals:'IT'},step_id:'request',required:true},
 {id:'reason',type:'text',show_if:{field:'detail',equals:'Hardware'},step_id:'confirm',required:false},
 {id:'policy',type:'checkbox',show_if:null,step_id:'confirm',required:true}
];
test('hidden parent does not activate a dependent field with stale answers',()=>{
 const form={fields,steps:[{id:'request'},{id:'confirm'}]};
 assert.deepEqual(visibleFormFields(form,{service:'HR',detail:'Hardware'}).map(x=>x.id),['service','policy']);
});
test('multi-stage navigation includes only visible fields in the active stage',()=>{
 const form={fields,steps:[{id:'request'},{id:'confirm'}]};
 assert.deepEqual(fieldsInStage(form,0,{service:'IT'}).map(x=>x.id),['service','detail']);
 assert.deepEqual(fieldsInStage(form,1,{service:'IT'}).map(x=>x.id),['policy']);
});
test('submissions discard invisible answers without mutating input',()=>{
 const form={fields,steps:[]};
 const answers={service:'HR',detail:'Hardware',policy:true};
 assert.deepEqual(cleanFormAnswers(form,answers),{service:'HR',policy:true});
 assert.equal(answers.detail,'Hardware');
});

test('visible untouched checkbox and choice defaults activate matching dependent fields',()=>{
 const form={fields:[
  {id:'approved',type:'checkbox'},
  {id:'reason',type:'text',show_if:{field:'approved',equals:false},required:true},
  {id:'category',type:'select',options:['normal','urgent']},
  {id:'details',type:'text',show_if:{field:'category',equals:''}}
 ]};
 assert.deepEqual(visibleFormFields(form,{}).map(x=>x.id),
  ['approved','reason','category','details']);
});
