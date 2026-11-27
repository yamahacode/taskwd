import test from 'node:test';
import assert from 'node:assert/strict';
import { toWorkflowGraph } from './workflowCanvasModel.mjs';

test('workflow visualizes actual trigger, all-conditions, then ordered actions',()=>{
 const graph=toWorkflowGraph({trigger:'task_created',
  conditions:[{field:'priority',operator:'is',value:'high'},{field:'status',operator:'is not',value:'done'}],
  actions:[{type:'create_task',title:'Review item'},{type:'send_webhook',hook_id:7}]});
 assert.deepEqual(graph.nodes.map(x=>x.id),['trigger','condition-0','condition-1','action-0','action-1']);
 assert.equal(graph.edges.length,4);
 assert.equal(graph.edges.at(-1).target,'action-1');
 assert.equal(graph.nodes[1].data.stageDetails.label,'Condition: priority is high');
 assert.equal(graph.nodes[3].data.stageDetails.label,'Action: create task');
});
test('empty condition list connects trigger directly to first action',()=>{
 const graph=toWorkflowGraph({trigger:'form_submitted',conditions:[],actions:[{type:'create_work_item'}]});
 assert.deepEqual(graph.edges.map(e=>[e.source,e.target]),[['trigger','action-0']]);
});
test('canvas conversion does not rewrite the existing workflow rule',()=>{
 const rule={trigger:'task_created',conditions:[],actions:[{type:'set_priority',value:'high'}]};
 const original=JSON.stringify(rule);
 toWorkflowGraph(rule);
 assert.equal(JSON.stringify(rule),original);
});
