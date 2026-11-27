import test from 'node:test';
import assert from 'node:assert/strict';
import { filterWorkItems, workItemProgress, canEditWorkItems } from './workItemModel.mjs';

const items=[{id:1,name:'Site rollout',description:'North site',color:'#009FE3'},
 {id:2,name:'Audit',description:'Annual review',color:'#009FE3'}];
const tasks=[{id:10,work_item_id:1,status:'done'},{id:11,work_item_id:1,status:'todo'},
 {id:12,work_item_id:2,status:'progress'},{id:13,work_item_id:null,status:'todo'}];
test('work item search includes name and description without mutating inputs',()=>{
 assert.deepEqual(filterWorkItems(items,'north').map(x=>x.id),[1]);
 assert.deepEqual(filterWorkItems(items,'AUDIT').map(x=>x.id),[2]);
 assert.equal(items.length,2);
});
test('progress only counts tasks belonging to the selected work item',()=>{
 assert.deepEqual(workItemProgress(tasks,1),{total:2,completed:1,open:1});
 assert.deepEqual(workItemProgress(tasks,2),{total:1,completed:0,open:1});
});
test('viewers cannot edit work items, members can',()=>{
 assert.equal(canEditWorkItems('viewer'),false);
 assert.equal(canEditWorkItems('member'),true);
 assert.equal(canEditWorkItems('admin'),true);
});
