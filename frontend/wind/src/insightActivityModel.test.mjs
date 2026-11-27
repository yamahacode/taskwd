import test from 'node:test';
import assert from 'node:assert/strict';
import { workItemHealth,taskInsights, filterActivity} from './insightActivityModel.mjs';

test('insights count task statuses and completion without billing metrics',()=>{
 const rows=[{status:'done',due_date:'2026-11-01'},{status:'progress',due_date:'2026-11-03'},
 {status:'todo',due_date:'2026-10-30'},{status:'backlog'}];
 const result=taskInsights(rows,'2026-11-01');
 assert.equal(result.total,4);
 assert.equal(result.completed,1);
 assert.equal(result.completionRate,25);
 assert.equal(result.overdue,1);
 assert.deepEqual(result.statuses.map(x=>x.count),[1,1,1,1]);
 assert.equal('invoices' in result,false);
});

test('activity filtering searches actor, action and target',()=>{
 const rows=[{id:2,actor_name:'Ana',action:'completed task',target_title:'Review'},
 {id:1,actor_name:'Ben',action:'published form',target_title:'Intake'}];
 assert.deepEqual(filterActivity(rows,'ben').map(x=>x.id),[1]);
 assert.deepEqual(filterActivity(rows,'task').map(x=>x.id),[2]);
 assert.equal(filterActivity(rows,'').length,2);
});

test('workItemHealth reports done/total per work item and ignores unlinked tasks',()=>{
 const rows=workItemHealth([{id:1,name:'A'},{id:2,name:'B'}],[
  {work_item_id:1,status:'done'},{work_item_id:1,status:'todo'},{work_item_id:null,status:'done'}]);
 assert.deepEqual(rows,[{id:1,name:'A',total:2,done:1,percent:50},{id:2,name:'B',total:0,done:0,percent:0}]);
});
