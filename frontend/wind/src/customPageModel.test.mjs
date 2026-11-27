import test from 'node:test';
import assert from 'node:assert/strict';
import { visiblePages, canEditPage, encodePageValues, relationRecordsPath } from './customPageModel.mjs';

const pages=[
 {id:1,name:'Staff',read_roles:['owner','admin','member'],write_roles:['owner','admin','member']},
 {id:2,name:'Restricted',read_roles:['owner','admin'],write_roles:['owner','admin']},
 {id:3,name:'Archived',read_roles:['member'],write_roles:['member'],archived_at:'2026-01-01'}
];

test('only authorized, non-archived custom pages appear',()=>{
 assert.deepEqual(visiblePages(pages,'member').map(p=>p.id),[1]);
 assert.deepEqual(visiblePages(pages,'viewer'),[]);
});
test('writing requires explicit write permission and readable page',()=>{
 assert.equal(canEditPage(pages[0],'member'),true);
 assert.equal(canEditPage({...pages[0],write_roles:[]},'member'),false);
 assert.equal(canEditPage(pages[2],'member'),false);
 assert.equal(canEditPage(pages[0],'viewer'),false);
});
test('typed custom-page records preserve nullable booleans and decimals',()=>{
 const fields=[{key:'label',type:'text',required:true},{key:'amount',type:'number'},{key:'active',type:'boolean'},{key:'parent',type:'relation'}];
 assert.deepEqual(encodePageValues(fields,{label:'Record',amount:'12.5',active:null,parent:'7'}),{label:'Record',amount:12.5,active:null,parent:7});
 assert.deepEqual(encodePageValues(fields,{label:'Record',active:false,amount:'',parent:''}),{label:'Record',amount:null,active:false,parent:null});
});
test('page records reject invalid numeric fields and missing required values',()=>{
 const fields=[{key:'label',type:'text',required:true},{key:'amount',type:'number'}];
 assert.throws(()=>encodePageValues(fields,{label:'x',amount:'NaN'}),/number/i);
 assert.throws(()=>encodePageValues(fields,{label:'',amount:'2'}),/required/i);
});

test('relation target resolution stays within authorized pages for members',()=>{
 const sources=[{id:11,collection_id:71,read_roles:['owner','admin','member']},
  {id:12,collection_id:72,read_roles:['owner','admin']},
  {id:13,collection_id:73,read_roles:['member'],archived_at:'2026-01-01'}];
 assert.equal(relationRecordsPath(71,sources,'member',4),'/api/w/4/pages/11/records');
 assert.equal(relationRecordsPath(72,sources,'member',4),null);
 assert.equal(relationRecordsPath(73,sources,'member',4),null);
 assert.equal(relationRecordsPath(undefined,sources,'member',4),null);
});
test('administrator relations can target ordinary Data Setup collections',()=>{
 assert.equal(relationRecordsPath(91,[], 'owner',4),'/api/w/4/data-setup/91/records');
 assert.equal(relationRecordsPath(91,[], 'admin',4),'/api/w/4/data-setup/91/records');
 assert.equal(relationRecordsPath(91,[], 'viewer',4),null);
});
