import test from 'node:test';
import assert from 'node:assert/strict';
import { newFormDraft, addFormField, patchFormField, removeFormField,
  moveFormField, addFormStage, removeFormStage, formPublishIssues } from './formDraftModel.mjs';

test('new form drafts are unpublished and allow a member to submit after publication',()=>{
 const form=newFormDraft('Asset request');
 assert.deepEqual(form.submit_roles,['owner','admin','member']);
 assert.equal(form.status,'draft');
 assert.deepEqual(form.steps,[]);
});
test('field creation preserves immutable IDs and supports validated choices',()=>{
 let form=newFormDraft('Equipment');
 form=addFormField(form,'select');
 assert.equal(form.fields[0].id,'field_1');
 assert.deepEqual(form.fields[0].options,['Option 1','Option 2']);
 const updated=patchFormField(form,'field_1',{label:'Type of request',required:true});
 assert.equal(updated.fields[0].id,'field_1');
 assert.equal(form.fields[0].label,'New select field');
});
test('stages do not reassign fields incorrectly, including removing a stage',()=>{
 let form=addFormField(newFormDraft('Service'),'text');
 form=addFormStage(form);
 assert.equal(form.steps.length,2);
 assert.equal(form.fields[0].step_id,form.steps[0].id);
 form=addFormField(form,'textarea',form.steps[1].id);
 form=removeFormStage(form,form.steps[0].id);
 assert.equal(form.steps.length,1);
 assert.deepEqual(form.fields.map(x=>x.step_id),[form.steps[0].id,form.steps[0].id]);
});
test('removing a source choice clears dependent conditional visibility',()=>{
 let form=addFormField(newFormDraft('Intake'),'select');
 form=addFormField(form,'text');
 form=patchFormField(form,'field_2',{show_if:{field:'field_1',equals:'Option 1'}});
 form=removeFormField(form,'field_1');
 assert.equal(form.fields.length,1);
 assert.equal(form.fields[0].show_if,null);
});
test('field reorder stays inside stages to preserve backend field-order constraints',()=>{
 let form=addFormField(newFormDraft('Checks'),'text');
 form=addFormStage(form);
 form=addFormField(form,'text',form.steps[1].id);
 assert.deepEqual(moveFormField(form,'field_2',-1).fields.map(x=>x.id),['field_1','field_2']);
});
test('publishing refuses empty and invalid stage definitions before API call',()=>{
 let form=newFormDraft('Example');
 assert.ok(formPublishIssues(form).some(x=>x.includes('field')));
 form=addFormField(form,'text');
 assert.equal(formPublishIssues(form).length,0);
 form=addFormStage(form);
 assert.ok(formPublishIssues(form).some(x=>x.includes('stage')));
});

test('adding a field into an earlier stage keeps all fields in nondecreasing stage order',()=>{
 let form=addFormStage(newFormDraft('Intake'));
 form=addFormField(form,'text',form.steps[0].id);
 form=addFormField(form,'text',form.steps[1].id);
 form=addFormField(form,'email',form.steps[0].id);
 assert.deepEqual(form.fields.map(x=>x.step_id),
  [form.steps[0].id,form.steps[0].id,form.steps[1].id]);
});
