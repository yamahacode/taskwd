import test from 'node:test';
import assert from 'node:assert/strict';
import { toProcessGraph, addProcessStep, updateProcessStep, removeProcessStep, listForwardTargets } from './processCanvasModel.mjs';

const steps=[
 {key:'request',title:'Request',type:'form',next:'execute',routes:[{field:'severity',equals:'high',to:'approval'}]},
 {key:'approval',title:'Manager approval',type:'approval',on_reject:'rework'},
 {key:'rework',title:'Rework',type:'task'},
 {key:'execute',title:'Execute',type:'task'},
];

test('process canvas keeps authored step keys and shows forward-only conditional edges',()=>{
 const graph=toProcessGraph(steps);
 assert.deepEqual(graph.nodes.map(x=>x.id),['request','approval','rework','execute']);
 assert.ok(graph.edges.some(x=>x.source==='request'&&x.target==='approval'&&x.label==='severity = high'));
 assert.ok(graph.edges.some(x=>x.source==='request'&&x.target==='execute'));
 assert.ok(graph.edges.some(x=>x.source==='approval'&&x.target==='rework'&&x.label==='Reject'));
 assert.deepEqual(listForwardTargets(steps,1),['rework','execute']);
});

test('node inspector edits labels while preserving existing routes and form binding',()=>{
 const result=updateProcessStep(steps,'request',{title:'New request'});
 assert.equal(result[0].form_id,undefined);
 assert.deepEqual(result[0].routes,steps[0].routes);
 assert.equal(result[0].title,'New request');
 assert.equal(steps[0].title,'Request');
});

test('removing a target clears inbound route references safely',()=>{
 const result=removeProcessStep(steps,'approval');
 assert.equal(result.length,3);
 assert.equal(result[0].routes.length,0);
 assert.equal(result[0].next,'execute');
});

test('new step has a unique key and preserves maximum 24 step limit',()=>{
 const result=addProcessStep(steps,'task');
 assert.equal(result.length,5);
 assert.equal(result[4].type,'task');
 assert.ok(result[4].key.startsWith('step_'));
 assert.throws(()=>addProcessStep(Array.from({length:24},(_,i)=>({key:'step_'+i,title:'Step '+i,type:'task'})),'task'),/24/);
});
