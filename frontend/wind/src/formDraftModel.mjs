/** Immutable Apollo Form Builder draft transforms. Python remains the validation authority. */
const types=new Set(['text','textarea','email','number','date','select','radio','checkbox','file']);
const choices=new Set(['select','radio']);
const keyFor=(existing,prefix)=>{
  const seen=new Set(existing);let i=1;
  while(seen.has(prefix+'_'+i))i++;
  return prefix+'_'+i;
};
export function newFormDraft(name='New form'){
 return {name,description:'',status:'draft',submit_roles:['owner','admin','member'],
   fields:[],steps:[],autofill:null};
}
export function addFormField(form,type='text',stageId){
 if(!types.has(type))throw new Error('Unsupported form field type');
 if(form.fields.length>=35)throw new Error('Forms support at most 35 fields.');
 const id=keyFor(form.fields.map(f=>f.id),'field');
 const step=form.steps.length?(stageId||form.steps.at(-1).id):undefined;
 if(step&&!form.steps.some(s=>s.id===step))throw new Error('Invalid form stage');
 const entry={id,type,label:'New '+type+' field',required:false,help:'',
   placeholder:'',options:choices.has(type)?['Option 1','Option 2']:[],show_if:null,...(step?{step_id:step}:{})};
 // Fields must follow stage order; append at the end of the selected stage.
 const order=form.steps.map(s=>s.id);
 const stageIndex=step?order.indexOf(step):-1;
 const nextStageIndex=step?form.fields.findIndex(f=>order.indexOf(f.step_id)>stageIndex):-1;
 const index=step&&nextStageIndex>=0?nextStageIndex:form.fields.length;
 const fields=[...form.fields];fields.splice(index,0,entry);
 return {...form,fields};
}
export function patchFormField(form,id,patch){
 if(!form.fields.some(f=>f.id===id))return form;
 const fields=form.fields.map(f=>{
  if(f.id!==id)return f;
  const allowed=['label','help','placeholder','required','options','show_if','type'];
  const next={...f};
  for(const key of allowed)if(Object.prototype.hasOwnProperty.call(patch,key))next[key]=patch[key];
  if(next.type!==f.type){
   next.options=choices.has(next.type)?['Option 1','Option 2']:[];
   next.show_if=null;
  }
  return next;
 });
 return {...form,fields};
}
function references(condition,id){
 if(!condition)return false;
 if(condition.field===id)return true;
 return [...(condition.all||[]),...(condition.any||[])].some(c=>references(c,id));
}
export function removeFormField(form,id){
 return {...form,fields:form.fields.filter(f=>f.id!==id).map(f=>references(f.show_if,id)?{...f,show_if:null}:f)};
}
export function moveFormField(form,id,delta){
 const index=form.fields.findIndex(f=>f.id===id),next=index+delta;
 if(index<0||next<0||next>=form.fields.length)return form;
 if(form.fields[index].step_id!==form.fields[next].step_id)return form;
 const fields=[...form.fields];[fields[index],fields[next]]=[fields[next],fields[index]];
 return {...form,fields};
}
export function addFormStage(form){
 if(form.steps.length>=8)throw new Error('Forms support at most 8 stages.');
 const steps=form.steps.length?[...form.steps]:[{id:'stage_1',title:'Stage 1',description:''}];
 const id=keyFor(steps.map(s=>s.id),'stage');
 const next={id,title:'Stage '+(steps.length+1),description:''};
 return {...form,steps:[...steps,next],fields:form.fields.map(f=>({...f,step_id:f.step_id||steps[0].id}))};
}
export function removeFormStage(form,id){
 if(!form.steps.some(s=>s.id===id))return form;
 if(form.steps.length===1)return {...form,steps:[],fields:form.fields.map(({step_id,...f})=>f)};
 const index=form.steps.findIndex(s=>s.id===id);
 const replacement=index===0?form.steps[1].id:form.steps[index-1].id;
 return {...form,steps:form.steps.filter(s=>s.id!==id),
  fields:form.fields.map(f=>f.step_id===id?{...f,step_id:replacement}:f)};
}
export function formPublishIssues(form){
 const issues=[];
 if(!String(form.name||'').trim())issues.push('Form name is required.');
 if(form.fields.length<1)issues.push('At least one field is required.');
 if(form.fields.length>35)issues.push('At most 35 fields are supported.');
 if(!form.submit_roles?.length)issues.push('Choose at least one submitter role.');
 if(form.steps?.length){
  const ids=new Set(form.steps.map(s=>s.id));
  for(const step of form.steps){
   if(!form.fields.some(f=>f.step_id===step.id))issues.push('Each form stage needs a field: '+step.title);
  }
  for(const field of form.fields)if(!ids.has(field.step_id))issues.push('Field '+field.id+' has no stage.');
 }
 for(const f of form.fields){
  if(!String(f.label||'').trim())issues.push('A field label is required.');
  if(choices.has(f.type)&&(!(f.options?.length>=2)||f.options.length>20))issues.push(f.label+' needs 2–20 options.');
 }
 return issues;
}
