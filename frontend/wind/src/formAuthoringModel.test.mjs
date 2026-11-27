import test from 'node:test';
import assert from 'node:assert/strict';
import { visibilityEditor, setVisibilityMode, addVisibilityRule,
 updateVisibilityRule, removeVisibilityRule, formAdvancedIssues, createAutofill,
 changeAutofillSource, setAutofillFieldMapping } from './formAuthoringModel.mjs';

const form={name:'Asset request',description:'',status:'draft',submit_roles:['member'],autofill:null,
 steps:[],fields:[
  {id:'region',type:'select',label:'Region',options:['North','South'],required:true,show_if:null},
  {id:'rush',type:'checkbox',label:'Rush?',required:false,show_if:null},
  {id:'details',type:'textarea',label:'Details',required:false,show_if:null}
 ]};
test('visibility editor round trips nested AND/OR and negative comparisons',()=>{
 const nested={...form,fields:form.fields.map(f=>f.id==='details'?{...f,show_if:{any:[
   {field:'region',not_equals:'North'},{field:'rush',equals:true}
 ]}}:f)};
 assert.deepEqual(visibilityEditor(nested,'details'),{mode:'any',rules:[
  {field:'region',not_equals:'North'},{field:'rush',equals:true}
 ]});
 assert.deepEqual(setVisibilityMode(nested,'details','always').fields[2].show_if,null);
});
test('visibility rule authoring accepts earlier choice fields only and max 8',()=>{
 const first=setVisibilityMode(form,'details','all');
 assert.deepEqual(first.fields[2].show_if,{all:[{field:'region',equals:'North'}]});
 const two=addVisibilityRule(first,'details');
 assert.equal(two.fields[2].show_if.all.length,2);
 const changed=updateVisibilityRule(two,'details',1,{field:'rush',equals:true});
 assert.deepEqual(changed.fields[2].show_if.all[1],{field:'rush',equals:true});
 const removed=removeVisibilityRule(changed,'details',0);
 assert.deepEqual(removed.fields[2].show_if,{all:[{field:'rush',equals:true}]});
 assert.throws(()=>setVisibilityMode(form,'region','all'),/earlier/i);
 let max=first;
 for(let i=1;i<8;i++)max=addVisibilityRule(max,'details');
 assert.throws(()=>addVisibilityRule(max,'details'),/8/);
});
test('source field comparisons cannot point at later fields or invalid choice',()=>{
 assert.throws(()=>updateVisibilityRule(setVisibilityMode(form,'details','all'),'details',0,{field:'details',equals:'anything'}),/earlier/i);
 assert.throws(()=>updateVisibilityRule(setVisibilityMode(form,'details','all'),'details',0,{field:'region',equals:'East'}),/option/i);
});
test('autofill configuration maps current collection columns onto non-file form fields',()=>{
 const collection={id:8,name:'Equipment',fields:[
  {key:'sku',type:'text'},{key:'location',type:'text'},{key:'active',type:'boolean'}]};
 const draft=createAutofill({...form,fields:[...form.fields,{id:'asset_code',type:'text',label:'Asset'}]},collection);
 assert.equal(draft.collection_id,8);
 assert.equal(draft.lookup_form_field,'region');
 assert.equal(draft.lookup_record_field,'sku');
 const configured=changeAutofillSource(draft,{lookup_form_field:'region',lookup_record_field:'sku'});
 const mapped=setAutofillFieldMapping(configured,'details','location');
 assert.equal(mapped.field_map.details,'location');
 assert.deepEqual(setAutofillFieldMapping(mapped,'details','').field_map,{});
});
test('advanced validation catches invalid grouped visibility and autofill mapping',()=>{
 const bad={...form,fields:form.fields.map(f=>f.id==='details'?{...f,
  show_if:{all:[{field:'region',equals:'East'}]}}:f),
  autofill:{collection_id:9,lookup_form_field:'region',lookup_record_field:'code',field_map:{details:'invalid'}}};
 const collection={id:9,name:'Items',fields:[{key:'code',type:'text'}]};
 const issues=formAdvancedIssues(bad,[collection]);
 assert.ok(issues.some(x=>/visibility/i.test(x)));
 assert.ok(issues.some(x=>/autofill/i.test(x)));
});

test('changing autofill lookup preserves the explicitly filtered map',()=>{
 const old={collection_id:2,lookup_form_field:'a',lookup_record_field:'code',field_map:{b:'column'}};
 const next=changeAutofillSource(old,{lookup_form_field:'b',field_map:{}});
 assert.deepEqual(next.field_map,{});
 assert.deepEqual(old.field_map,{b:'column'});
});
