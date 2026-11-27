import test from 'node:test';
import assert from 'node:assert/strict';
import {validateCollectionDraft,encodeRecordValues} from './dataSetupModel.mjs';

test('collection draft requires unique lowercase keys and compatible select choices',()=>{
 const draft={name:'Requests',slug:'requests',fields:[{key:'status',label:'Status',type:'select',required:true,options:['New','Closed']}]};
 assert.equal(validateCollectionDraft(draft).fields[0].key,'status');
 assert.throws(()=>validateCollectionDraft({...draft,fields:[...draft.fields,...draft.fields]}),/unique/i);
 assert.throws(()=>validateCollectionDraft({...draft,slug:'Bad Slug'}),/slug/i);
});

test('record encoder coerces boolean and finite numeric inputs according to schema',()=>{
 const fields=[{key:'approved',type:'boolean'},{key:'cost',type:'number'},{key:'notes',type:'text'}];
 assert.deepEqual(encodeRecordValues(fields,{approved:true,cost:'12.5',notes:'ok'}),{approved:true,cost:12.5,notes:'ok'});
 assert.throws(()=>encodeRecordValues(fields,{approved:false,cost:'nan',notes:''}),/number/i);
});

test('required boolean unchecked is false rather than missing',()=>{
 const fields=[{key:'approved',type:'boolean',required:true},{key:'amount',type:'number',required:true}];
 assert.deepEqual(encodeRecordValues(fields,{amount:'12.5'}),{approved:false,amount:12.5});
 assert.deepEqual(encodeRecordValues(fields,{approved:false,amount:'1.25'}),{approved:false,amount:1.25});
});

test('select choices preserve editing whitespace and normalize only when saving',()=>{
 const raw={name:'Request',slug:'request',fields:[{key:'status',label:'Status',type:'select',
   options:['  In progress  ','New','']} ]};
 assert.deepEqual(validateCollectionDraft(raw).fields[0].options,['In progress','New']);
 assert.deepEqual(raw.fields[0].options,['  In progress  ','New','']);
 assert.throws(()=>validateCollectionDraft({...raw,fields:[{...raw.fields[0],options:['New',' New ']}]}),/unique/i);
});

test('editing unrelated fields preserves explicitly stored nullable booleans',()=>{
 const fields=[{key:'approved',type:'boolean',required:false},{key:'notes',type:'text'}];
 assert.deepEqual(encodeRecordValues(fields,{approved:null,notes:'updated'}),{approved:null,notes:'updated'});
 assert.deepEqual(encodeRecordValues(fields,{notes:'new'}),{approved:false,notes:'new'});
 assert.deepEqual(encodeRecordValues(fields,{approved:false,notes:'changed'}),{approved:false,notes:'changed'});
});
