/** Pure backend-compatible model for the Apollo process canvas.
 * The persisted definition is the ordered step array; XYFlow positions are view-only.
 */
export function listForwardTargets(steps,index) {
 return steps.slice(index+1).map(x=>x.key);
}
export function toProcessGraph(steps) {
 const nodes=steps.map((step,index)=>({
   id:step.key,type:'stage',position:{x:index*380,y:100+(index%2)*36},
   data:{stageDetails:{label:step.title,tasks:[],isReadOnly:true},
     stepType:step.type,stepKey:step.key},
 }));
 const edges=[];
 const seen=new Set();
 const connect=(source,target,label,tag)=>{
   if (!target || !steps.some((x,i)=>x.key===target&&i>steps.findIndex(s=>s.key===source)))return;
   const id=source+'-'+tag+'-'+target;
   if(seen.has(id))return;
   seen.add(id);
   edges.push({id,source,target,type:'smoothstep',animated:false,
     label:label||undefined,style:{stroke:'var(--color-border-deep)'}});
 };
 steps.forEach((step,index)=>{
   const next=index+1<steps.length?steps[index+1].key:null;
   connect(step.key,step.next===undefined?next:step.next,'','default');
   if(step.type==='approval')connect(step.key,step.on_reject,'Reject','reject');
   for(const [idx,route] of (step.routes||[]).entries()){
     connect(step.key,route.to,route.field+' = '+String(route.equals),'route-'+idx);
   }
 });
 return {nodes,edges};
}
export function addProcessStep(steps,type='task') {
 if(steps.length>=24)throw new Error('Processes support at most 24 steps.');
 if(!['task','form','approval','automation'].includes(type))throw new Error('Unsupported step type');
 const existing=new Set(steps.map(x=>x.key));
 let count=1;while(existing.has('step_'+count))count++;
 return [...steps,{key:'step_'+count,title:'New '+type+' step',type}];
}
export function updateProcessStep(steps,key,patch) {
 return steps.map(step=>step.key===key?{...step,...patch}:step);
}
export function removeProcessStep(steps,key) {
 if(steps.length<2)throw new Error('A process requires at least one step');
 const filtered=steps.filter(step=>step.key!==key);
 if(filtered.length===steps.length)return steps;
 return filtered.map(step=>{
   const copy={...step};
   if(copy.next===key)delete copy.next;
   if(copy.on_reject===key)delete copy.on_reject;
   if(copy.routes)copy.routes=copy.routes.filter(route=>route.to!==key);
   return copy;
 });
}
