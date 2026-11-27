/** Governed form editor projections; server forms.validate_definition remains authoritative. */
const choiceTypes=new Set(['select','radio','checkbox']);
const lookupTypes=new Set(['text','email','number','select']);
const keyRe=/^[a-z][a-z0-9_]*$/;
const copyForm=(form,id,change)=>({...form,fields:form.fields.map(field=>
 field.id===id?{...field,show_if:change(field.show_if)}:field)});
function earlierChoices(form,id){
 const index=form.fields.findIndex(field=>field.id===id);
 if(index<0)throw new Error('Form field does not exist');
 return form.fields.slice(0,index).filter(field=>choiceTypes.has(field.type));
}
function defaultAtom(field){
 return {field:field.id,equals:field.type==='checkbox'?true:field.options?.[0]||''};
}
export function visibilityEditor(form,id){
 const field=form.fields.find(entry=>entry.id===id);
 if(!field)throw new Error('Field not found');
 const when=field.show_if;
 if(!when)return {mode:'always',rules:[]};
 if(Array.isArray(when.all))return {mode:'all',rules:when.all};
 if(Array.isArray(when.any))return {mode:'any',rules:when.any};
 return {mode:'all',rules:[when]};
}
function applyRules(form,id,mode,rules){
 return copyForm(form,id,()=>mode==='always'||!rules.length?null:{[mode]:rules});
}
export function setVisibilityMode(form,id,mode){
 if(!['always','all','any'].includes(mode))throw new Error('Invalid visibility mode');
 if(mode==='always')return applyRules(form,id,'always',[]);
 const sources=earlierChoices(form,id);
 if(!sources.length)throw new Error('Visibility needs an earlier choice or checkbox field');
 const previous=visibilityEditor(form,id).rules;
 return applyRules(form,id,mode,previous.length?previous:[defaultAtom(sources[0])]);
}
export function addVisibilityRule(form,id){
 const current=visibilityEditor(form,id);
 if(current.mode==='always')throw new Error('Choose AND or OR to add visibility rules');
 if(current.rules.length>=8)throw new Error('At most 8 visibility rules');
 const sources=earlierChoices(form,id);
 if(!sources.length)throw new Error('Visibility needs an earlier choice or checkbox field');
 return applyRules(form,id,current.mode,[...current.rules,defaultAtom(sources[0])]);
}
export function updateVisibilityRule(form,id,index,patch){
 const current=visibilityEditor(form,id);
 if(!current.rules[index])throw new Error('Visibility rule does not exist');
 const sources=earlierChoices(form,id);
 const raw=current.rules[index];
 const parent=sources.find(field=>field.id===(patch.field||raw.field));
 if(!parent)throw new Error('Visibility must depend on an earlier choice or checkbox');
 const comparison=('not_equals' in patch)?'not_equals':
  ('equals' in patch)?'equals':
  ('not_equals' in raw)?'not_equals':'equals';
 const candidate=Object.hasOwn(patch,comparison)?patch[comparison]:
  parent.id===raw.field?raw[comparison]:defaultAtom(parent).equals;
 if(parent.type==='checkbox'&&typeof candidate!=='boolean')
  throw new Error('Checkbox comparison must be yes or no');
 if(parent.type!=='checkbox'&&!parent.options?.includes(candidate))
  throw new Error('Visibility comparison needs a valid option');
 const rule={field:parent.id,[comparison]:candidate};
 return applyRules(form,id,current.mode,current.rules.map((entry,i)=>i===index?rule:entry));
}
export function removeVisibilityRule(form,id,index){
 const current=visibilityEditor(form,id);
 if(!current.rules[index])throw new Error('Visibility rule does not exist');
 return applyRules(form,id,current.mode,current.rules.filter((_,i)=>i!==index));
}
export function createAutofill(form,collection){
 const lookup=form.fields.find(f=>lookupTypes.has(f.type));
 const source=collection.fields.find(f=>lookupTypes.has(f.type));
 if(!lookup||!source)throw new Error('Autofill needs compatible lookup fields');
 return {collection_id:collection.id,lookup_form_field:lookup.id,
  lookup_record_field:source.key,field_map:{}};
}
export function changeAutofillSource(config,patch){
 return {...config,...patch,field_map:{...(Object.hasOwn(patch,'field_map')?patch.field_map:config.field_map)}};
}
export function setAutofillFieldMapping(config,target,source){
 const field_map={...config.field_map};
 delete field_map[target];
 if(source)field_map[target]=source;
 return {...config,field_map};
}
export function formAdvancedIssues(form,collections=[]){
 const issues=[];
 const fields=form.fields||[],byId=Object.fromEntries(fields.map(field=>[field.id,field]));
 for(let index=0;index<fields.length;index++){
  const field=fields[index],rules=visibilityEditor(form,field.id).rules;
  if(rules.length>8)issues.push('Visibility rules exceed eight for '+field.id);
  for(const rule of rules){
   const parent=fields.slice(0,index).find(f=>f.id===rule.field);
   if(!parent||!choiceTypes.has(parent.type)){
    issues.push('Visibility depends on an invalid or later field: '+field.id);continue;
   }
   const key=Object.hasOwn(rule,'equals')?'equals':'not_equals';
   const expected=rule[key];
   if(parent.type==='checkbox'?typeof expected!=='boolean':!parent.options?.includes(expected))
    issues.push('Visibility option is invalid: '+field.id);
  }
 }
 const conf=form.autofill;
 if(!conf)return issues;
 const source=collections.find(c=>c.id===conf.collection_id);
 if(!source){
  issues.push('Autofill source collection is unavailable');return issues;
 }
 const formLookup=byId[conf.lookup_form_field];
 const sourceLookup=source.fields.find(field=>field.key===conf.lookup_record_field);
 if(!formLookup||!lookupTypes.has(formLookup.type)||!sourceLookup||!lookupTypes.has(sourceLookup.type))
  issues.push('Autofill lookup requires valid form and source fields');
 const map=conf.field_map||{};
 if(!Object.keys(map).length||Object.keys(map).length>20)
  issues.push('Autofill requires 1–20 mapped fields');
 for(const [targetId,sourceId] of Object.entries(map)){
  const target=byId[targetId],column=source.fields.find(field=>field.key===sourceId);
  if(!target||targetId===conf.lookup_form_field||target.type==='file'||!column){
   issues.push('Autofill references an unavailable form or source field');continue;
  }
  if(target.type==='checkbox'&&column.type!=='boolean'||
   ['select','radio'].includes(target.type)&&!['text','select'].includes(column.type)||
   !['checkbox','select','radio'].includes(target.type)&&['relation','boolean'].includes(column.type))
   issues.push('Autofill source type is incompatible with target '+target.label);
 }
 return issues;
}
