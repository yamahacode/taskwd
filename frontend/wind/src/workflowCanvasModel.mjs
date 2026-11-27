/** Read-only XYFlow projection of a bounded TaskAFDY workflow rule.
 * Conditions are AND-combined and actions execute sequentially; there is no graph branching.
 */
export function toWorkflowGraph(rule) {
 const descriptions=[
  {id:'trigger',label:'Trigger: '+String(rule.trigger||'not configured'),kind:'trigger'},
  ...(rule.conditions||[]).map((condition,i)=>({
    id:'condition-'+i,
    label:'Condition: '+condition.field+' '+condition.operator+' '+String(condition.value??''),
    kind:'condition'
  })),
  ...(rule.actions||[]).map((action,i)=>({
    id:'action-'+i,label:'Action: '+String(action.type||'unknown').replaceAll('_',' '),kind:'action'
  }))
 ];
 return {
  nodes:descriptions.map((item,index)=>({
    id:item.id,type:'stage',position:{x:index*380,y:100+(index%2)*36},
    data:{stageDetails:{label:item.label,tasks:[],isReadOnly:true},kind:item.kind}
  })),
  edges:descriptions.slice(1).map((item,index)=>({
    id:'workflow-'+index,source:descriptions[index].id,target:item.id,
    type:'smoothstep',style:{stroke:'var(--color-border-deep)'}
  }))
 };
}
