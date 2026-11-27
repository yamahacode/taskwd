import test from 'node:test';
import assert from 'node:assert/strict';
import { resolveBoardDrop, isFreshBoardMove } from './taskBoardDragModel.mjs';

const tasks=[
 {id:17,title:'Review build',status:'todo',process:null},
 {id:18,title:'Approval step',status:'todo',process:{instance_id:4}},
 {id:19,title:'In progress',status:'progress',process:null}
];

test('drop resolves an authorized regular task and target column',()=>{
 assert.deepEqual(resolveBoardDrop(tasks,'member','17','progress'),{task:tasks[0],status:'progress'});
 assert.deepEqual(resolveBoardDrop(tasks,'owner','19','done'),{task:tasks[2],status:'done'});
});
test('drop rejects users who may only view the board',()=>{
 assert.equal(resolveBoardDrop(tasks,'viewer','17','progress'),null);
});
test('drop cannot bypass bound process task restrictions',()=>{
 assert.equal(resolveBoardDrop(tasks,'admin','18','done'),null);
});
test('drop rejects malformed or stale task identifiers and invalid columns',()=>{
 for(const value of ['','0','17junk',' 17','-17','Infinity','0017']){
  assert.equal(resolveBoardDrop(tasks,'owner',value,'done'),null);
 }
 assert.equal(resolveBoardDrop(tasks,'owner','999','done'),null);
 assert.equal(resolveBoardDrop(tasks,'owner','17','unauthorized'),null);
 assert.equal(resolveBoardDrop(tasks,'owner','17','todo'),null);
});

test('stale board card cannot overwrite a newer server status',()=>{
 const shown={id:17,status:'todo',process:null};
 const current={...shown,status:'progress'};
 assert.equal(isFreshBoardMove(shown,current,'member','done'),false);
 assert.equal(isFreshBoardMove(shown,{...shown},'member','done'),true);
 assert.equal(isFreshBoardMove(shown,{...shown,process:{instance_id:1}},'owner','done'),false);
 assert.equal(isFreshBoardMove(shown,{...shown},'viewer','done'),false);
 assert.equal(isFreshBoardMove(shown,{...shown},'member','todo'),false);
});
