/** Safe front-end transforms for existing Python process_foundation.validate contract.
 * Backend validates workspace assignees, bound form versions and all publish conditions.
 */
const identifier=/^[A-Za-z_][A-Za-z0-9_]*$/;
const cloneStep=step=>({...step,
 ...(step.field_map?{field_map:{...step.field_map}}:{}),
 ...(step.routes?{routes:step.routes.map(route=>({...route}))}:{})});
function transform(steps,key,transformer){
 return steps.map(step=>step.key===key?transformer(cloneStep(step)):step);
}
export function changeStepType(steps,key,type){
 if(!['task','approval','form','automation'].includes(type))throw new Error('Unsupported step type');
 if(steps[0]?.key===key&&type!=='task'&&type!=='form')throw new Error('First step must be a task or form');
 return transform(steps,key,step=>{
  step.type=type;
  if(type!=='approval')delete step.on_reject;
  if(type==='automation'){
   delete step.form_id;delete step.form_version;delete step.field_map;
  }
  if(step.field_map===undefined)delete step.field_map;
  return step;
 });
}
export function bindStepForm(steps,key,form){
 return transform(steps,key,step=>{
  delete step.form_id;delete step.form_version;delete step.field_map;
  if(form){
   if(step.type==='automation')throw new Error('Automation steps cannot attach forms');
   if(!Number.isInteger(form.id)||form.id<1||!Number.isInteger(form.version)||form.version<1)
    throw new Error('Choose a published form with a valid version');
   step.form_id=form.id;step.form_version=form.version;step.field_map={};
  }
  return step;
 });
}
export function setStepAssignee(steps,key,userId){
 if(userId!==null&&(!Number.isInteger(userId)||userId<1))throw new Error('Choose a valid assignee');
 return transform(steps,key,step=>{
  if(userId===null)delete step.assignee_id;
  else step.assignee_id=userId;
  return step;
 });
}
export function setProcessMapping(steps,key,destination,source){
 return transform(steps,key,step=>{
  if(!step.form_id)throw new Error('Attach a published form before editing mappings');
  if(!identifier.test(destination)||destination.length>64)throw new Error('Mapping destination must be an identifier');
  const fieldMap={...step.field_map};
  delete fieldMap[destination];
  if(source){
   if(typeof source!=='string')throw new Error('Choose a valid form source field');
   if(Object.entries(fieldMap).some(([other,value])=>other!==destination&&value===source))
    throw new Error('Form field is already mapped to another process key');
   fieldMap[destination]=source;
  }
  if(Object.keys(fieldMap).length>30)throw new Error('At most 30 process mappings are allowed');
  step.field_map=fieldMap;
  return step;
 });
}
const future=(steps,key)=>{
 const index=steps.findIndex(step=>step.key===key);
 if(index<0)throw new Error('Step not found');
 return steps.slice(index+1).map(step=>step.key);
};
export function addConditionalRoute(steps,key){
 const later=future(steps,key);
 if(!later.length)throw new Error('A conditional route requires a later step');
 return transform(steps,key,step=>{
  const routes=step.routes||[];
  if(routes.length>=8)throw new Error('At most 8 conditional routes per step');
  step.routes=[...routes,{field:'',equals:'',to:later[0]}];
  return step;
 });
}
export function updateConditionalRoute(steps,key,index,changes){
 const later=future(steps,key);
 return transform(steps,key,step=>{
  if(!step.routes?.[index])throw new Error('Route not found');
  const route={...step.routes[index],...changes};
  if(!later.includes(route.to))throw new Error('Route must target a later step');
  if(!['string','number','boolean'].includes(typeof route.equals)||(
   typeof route.equals==='number'&&!Number.isFinite(route.equals)))
   throw new Error('Invalid comparison value');
  step.routes=step.routes.map((r,i)=>i===index?route:r);
  return step;
 });
}
export function removeConditionalRoute(steps,key,index){
 return transform(steps,key,step=>{
  step.routes=(step.routes||[]).filter((_,i)=>i!==index);
  return step;
 });
}
export function moveProcessStep(steps,key,delta){
 const from=steps.findIndex(step=>step.key===key),to=from+delta;
 if(from<0||to<0||to>=steps.length||!Number.isInteger(delta))return steps;
 const moved=[...steps];const [entry]=moved.splice(from,1);moved.splice(to,0,entry);
 if(!['task','form'].includes(moved[0]?.type))
  throw new Error('First step must remain a task or form');
 for(let i=0;i<moved.length;i++){
  const step=moved[i],later=new Set(moved.slice(i+1).map(x=>x.key));
  if(step.next&&!later.has(step.next))throw new Error('Every next step must remain forward');
  if(step.on_reject&&!later.has(step.on_reject))throw new Error('Rejection route must target a later step');
  if((step.routes||[]).some(route=>!later.has(route.to)))
   throw new Error('Conditional route must target a later step');
 }
 return moved;
}
export function processAuthoringIssues(definition){
 const issues=[];
 if(!String(definition?.name||'').trim())issues.push('Process name is required');
 const steps=definition?.steps||[];
 if(!steps.length||steps.length>24)issues.push('Processes require 1–24 steps');
 if(steps[0]&&!['task','form'].includes(steps[0].type))issues.push('First step must be task or form');
 const names=new Set();
 for(let i=0;i<steps.length;i++){
  const step=steps[i],later=new Set(steps.slice(i+1).map(x=>x.key));
  if(!/^[a-z][a-z0-9_]*$/.test(step.key)||step.key.length>40||names.has(step.key))
   issues.push('Invalid or repeated step key: '+step.key);
  names.add(step.key);
  if(!String(step.title||'').trim())issues.push('Step title is required: '+step.key);
  if(step.type==='automation'&&step.form_id)issues.push('Automation step cannot attach a form');
  if(!step.form_id&&(step.form_version!==undefined||step.field_map!==undefined))
   issues.push('Form mapping or version requires an attached form: '+step.key);
  if(step.next&&!later.has(step.next))issues.push('Next step must be later: '+step.key);
  if(step.on_reject&&(step.type!=='approval'||!later.has(step.on_reject)))
   issues.push('Invalid rejection route: '+step.key);
  const required=step.required_fields||[];
  if(required.length>12||new Set(required).size!==required.length||
   required.some(x=>typeof x!=='string'||!identifier.test(x)||x.length>64))
   issues.push('Invalid required process fields: '+step.key);
  const routes=step.routes||[];
  if(routes.length>8)issues.push('At most 8 routes: '+step.key);
  for(const route of routes){
   if(!identifier.test(route.field)||route.field.length>64||!later.has(route.to)||
     !['string','number','boolean'].includes(typeof route.equals))
    issues.push('Invalid conditional route: '+step.key);
  }
  if(step.field_map&&Object.entries(step.field_map).some(([dest,source])=>
    !identifier.test(dest)||dest.length>64||typeof source!=='string'||!source))
   issues.push('Invalid form field mapping: '+step.key);
 }
 return issues;
}

/** Editing a mapping row is keyed by its non-file form field rather than its destination. */
export function setFormMappingForSource(steps,key,source,destination){
 const step=steps.find(x=>x.key===key);
 if(!step?.form_id)throw new Error('Attach a form before setting mappings');
 const current=Object.entries(step.field_map||{}).find(([_,value])=>value===source)?.[0];
 let updated=steps;
 if(current)updated=setProcessMapping(updated,key,current,'');
 if(!destination)return updated;
 return setProcessMapping(updated,key,destination,source);
}
export function parseRouteComparison(type,value){
 if(type==='boolean')return value==='true';
 if(type==='text')return String(value);
 if(type==='number'){
  const parsed=Number(value);
  if(!String(value).trim()||!Number.isFinite(parsed))throw new Error('Provide a finite number');
  return parsed;
 }
 throw new Error('Unsupported comparison type');
}
