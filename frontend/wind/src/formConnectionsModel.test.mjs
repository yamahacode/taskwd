import test from 'node:test';
import assert from 'node:assert/strict';
import { defaultFormConnection, updateConnectionSection, connectionIssues,
  setPriorityMapping, setAssigneeMapping, normalizeConnection } from './formConnectionsModel.mjs';
const fields=[
 {id:'subject',label:'Subject',type:'text'},
 {id:'severity',label:'Severity',type:'select',options:['Low','High']},
 {id:'meeting_date',label:'Meeting date',type:'date'}];
test('connection defaults are disabled and contain all backend destination blocks',()=>{
 const config=defaultFormConnection();
 assert.equal(config.enabled,false);
 assert.equal(config.work_item.enabled,true);
 assert.equal(config.task.enabled,true);
 assert.equal(config.calendar.enabled,false);
 assert.ok(config.task.priority_map);
});
test('section editor does not mutate saved connection source',()=>{
 const original=defaultFormConnection();
 const updated=updateConnectionSection(original,'task',{title_field:'subject',priority_default:'high'});
 assert.equal(original.task.title_field,'');
 assert.equal(updated.task.title_field,'subject');
 assert.equal(updated.work_item.title_field,'');
});
test('choice mappings are limited to existing option values',()=>{
 const original=defaultFormConnection();
 const configured=updateConnectionSection(original,'task',{priority_field:'severity'});
 const next=setPriorityMapping(configured,fields,'High','urgent');
 assert.deepEqual(next.task.priority_map,{High:'urgent'});
 assert.throws(()=>setPriorityMapping(configured,fields,'Other','high'),/option/i);
 assert.throws(()=>setPriorityMapping(configured,fields,'Low','critical'),/priority/i);
 const chosen=updateConnectionSection(configured,'task',{assignee_mode:'field',assignee_field:'severity'});
 assert.deepEqual(setAssigneeMapping(chosen,fields,'High',7).task.assignee_map,{High:7});
});
test('activation guard requires a destination and valid calendar date and times',()=>{
 const none=defaultFormConnection();
 const first={...none,enabled:true,work_item:{...none.work_item,enabled:false},
  task:{...none.task,enabled:false}};
 assert.ok(connectionIssues(first,fields).some(x=>/destination/i.test(x)));
 const bad={...first,calendar:{...first.calendar,enabled:true,date_field:'subject'}};
 assert.ok(connectionIssues(bad,fields).some(x=>/date/i.test(x)));
});
test('normalization retains valid legacy managed workflows without dropping option maps',()=>{
 const saved=defaultFormConnection();
 saved.task.priority_field='severity';saved.task.priority_map={High:'urgent'};
 const normalized=normalizeConnection(saved);
 assert.deepEqual(normalized.task.priority_map,{High:'urgent'});
 assert.notEqual(normalized.task,saved.task);
});
