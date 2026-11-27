import {workflowConditionFields} from './workflowDraftModel.mjs';

/** Pure editor projections mirroring workflow_engine.py validation. The Python API remains authoritative. */
const TYPES=new Set(['text','number','choice']);
const KEY=/^[a-z][a-z0-9_]{0,31}$/;
const OUTPUT_SOURCES=new Set(['created_task_id','work_item_id']);
const asText=value=>String(value??'').trim();

function checkedControl(existing,control,index=-1){
 const key=asText(control.key).toLowerCase();
 const label=asText(control.label);
 const type=control.type||'text';
 const defaultValue=String(control.default??'').trim();
 if(!KEY.test(key))throw new Error('Control key must be a lowercase identifier (up to 32 characters).');
 if(existing.some((item,i)=>i!==index&&item.key===key))throw new Error('Control keys must be unique.');
 if(!label||label.length>80)throw new Error('Control label must have 1 to 80 characters.');
 if(!TYPES.has(type))throw new Error('Unsupported control type.');
 if(defaultValue.length>180)throw new Error('Control default is too long.');
 if(type==='number'&&(!defaultValue||!Number.isFinite(Number(defaultValue))))
   throw new Error('Number controls require a numeric default.');
 return {key,label,type,default:defaultValue};
}
export function addWorkflowControl(rule,control){
 const current=rule.custom_controls||[];
 if(current.length>=8)throw new Error('Use at most eight custom controls.');
 const next=checkedControl(current,control);
 return {...rule,custom_controls:[...current,next]};
}
export function patchWorkflowControl(rule,index,patch){
 const current=rule.custom_controls||[];
 if(!current[index])throw new Error('Unknown custom control.');
 const next=checkedControl(current,{...current[index],...patch},index);
 return {...rule,custom_controls:current.map((c,i)=>i===index?next:c)};
}
export function removeWorkflowControl(rule,index){
 const current=rule.custom_controls||[];
 if(!current[index])throw new Error('Unknown custom control.');
 return {...rule,custom_controls:current.filter((_,i)=>i!==index)};
}
export function compatibleChildWorkflows(rules,parent){
 return rules.filter(rule=>rule.id!==parent.id&&rule.trigger===parent.trigger&&!rule.archived_at);
}
export function setChildInputMapping(action,child,trigger,controlKey,source){
 const controls=child?.custom_controls||[];
 if(!controls.some(control=>control.key===controlKey))throw new Error('Unknown child custom control.');
 if(source&&!workflowConditionFields(trigger).includes(source))throw new Error('Invalid source field for this trigger.');
 const input_mapping={...(action.input_mapping||{})};
 if(source)input_mapping[controlKey]=source;
 else delete input_mapping[controlKey];
 if(Object.keys(input_mapping).length>12)throw new Error('Too many input mappings.');
 return {...action,input_mapping};
}
export function setChildOutputMapping(action,destination,source){
 if(!KEY.test(destination))throw new Error('Output destination must be a lowercase identifier.');
 if(!OUTPUT_SOURCES.has(source))throw new Error('Unsupported child output field.');
 const output_mapping={...(action.output_mapping||{}),[destination]:source};
 if(Object.keys(output_mapping).length>8)throw new Error('Use at most eight child output mappings.');
 return {...action,output_mapping};
}
export function removeChildOutputMapping(action,destination){
 const output_mapping={...(action.output_mapping||{})};
 delete output_mapping[destination];
 return {...action,output_mapping};
}
export function conditionValueChoices(field,trigger){
 if(field==='status')return trigger==='invoice_paid'?['paid','unpaid']:
   trigger==='integration_failed'?['pending','running','retry','done','dead']:
   ['backlog','todo','progress','done'];
 if(field==='priority')return ['low','medium','high','urgent'];
 if(field==='currency')return ['EUR','USD','GBP','CAD','AUD','INR'];
 return [];
}
export function conditionOperators(field,answerType){
 return field==='title'||field==='name'||field==='invoice_number'||field==='webhook_name'||
  (field.startsWith('answer:')&&['text','textarea','email'].includes(answerType))?
  ['is','is_not','contains']:['is','is_not'];
}

export function scopedFormConnection(action,formId){
 if(action.type!=='apply_form_connection')return action;
 if(!Number.isInteger(Number(formId))||Number(formId)<=0)
  throw new Error('Form connection requires a published form scope.');
 return {...action,form_id:Number(formId)};
}
