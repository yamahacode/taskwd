/** Browser-visible form projection matching backend's left-to-right conditional checks. */
export function visibleFormFields(form,answers){
 const normalized={};
 const fields=[];
 const matches=rule=>{
  if(!rule)return true;
  if(Array.isArray(rule.all))return rule.all.every(matches);
  if(Array.isArray(rule.any))return rule.any.some(matches);
  if(!rule.field || !Object.hasOwn(normalized,rule.field))return false;
  return Object.hasOwn(rule,'equals')?normalized[rule.field]===rule.equals:
    normalized[rule.field]!==rule.not_equals;
 };
 for(const field of form.fields||[]){
  if(!matches(field.show_if))continue;
  fields.push(field);
  // Match Python's visible-field defaults before evaluating dependent rules.
  // Hidden fields are intentionally omitted from normalized.
  if(Object.hasOwn(answers,field.id))normalized[field.id]=answers[field.id];
  else if(field.type==='checkbox')normalized[field.id]=false;
  else if(['select','radio'].includes(field.type))normalized[field.id]='';
 }
 return fields;
}
export function fieldsInStage(form,index,answers){
 const visible=visibleFormFields(form,answers);
 if(!form.steps?.length)return visible;
 const stage=form.steps[index];
 if(!stage)return [];
 return visible.filter(field=>field.step_id===stage.id);
}
export function cleanFormAnswers(form,answers){
 const visible=visibleFormFields(form,answers);
 return Object.fromEntries(visible.filter(x=>Object.hasOwn(answers,x.id))
   .map(x=>[x.id,answers[x.id]]));
}
