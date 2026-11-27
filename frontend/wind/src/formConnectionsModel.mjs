/** Python form_connections.defaults/validate wire-compatible state transforms. */
const priorities=['low','medium','high','urgent'];
const sections=new Set(['work_item','task','calendar']);
export const defaultFormConnection=()=>({
 enabled:false,
 work_item:{enabled:true,title_field:'',description_field:'',existing_id:null},
 task:{enabled:true,title_field:'',priority_field:'',priority_map:{},priority_default:'medium',
  assignee_mode:'none',assignee_id:null,assignee_field:'',assignee_map:{},due_date_field:''},
 calendar:{enabled:false,title_field:'',date_field:'',start_time:'09:00',end_time:'09:30'}
});
export function normalizeConnection(raw){
 const base=defaultFormConnection();
 for(const key of sections){
  base[key]={...base[key],...(raw?.[key]||{})};
 }
 base.enabled=Boolean(raw?.enabled);
 base.task.priority_map={...raw?.task?.priority_map};
 base.task.assignee_map={...raw?.task?.assignee_map};
 return base;
}
export function updateConnectionSection(config,section,patch){
 if(!sections.has(section))throw new Error('Unknown connection destination');
 const next=normalizeConnection(config);
 const merged={...next[section],...patch};
 if(section==='task'){
  merged.priority_map={...next.task.priority_map,...(patch.priority_map||{})};
  merged.assignee_map={...next.task.assignee_map,...(patch.assignee_map||{})};
  if(patch.priority_field!==undefined&&patch.priority_field!==next.task.priority_field)
   merged.priority_map={};
  if(patch.assignee_field!==undefined&&patch.assignee_field!==next.task.assignee_field)
   merged.assignee_map={};
  if(patch.assignee_mode&&patch.assignee_mode!=='fixed')merged.assignee_id=null;
  if(patch.assignee_mode&&patch.assignee_mode!=='field'){
   merged.assignee_field='';merged.assignee_map={};
  }
 }
 if(section==='work_item'&&merged.enabled)merged.existing_id=null;
 next[section]=merged;
 return next;
}
const currentOptions=(config,fields,key)=>{
 const id=config.task[key];
 const field=fields.find(field=>field.id===id);
 if(!field||!['select','radio'].includes(field.type))throw new Error('Choose a valid choice field before mapping options');
 return field.options||[];
};
export function setPriorityMapping(config,fields,option,priority){
 if(!currentOptions(config,fields,'priority_field').includes(option))throw new Error('Unknown priority option');
 if(priority&&!priorities.includes(priority))throw new Error('Invalid task priority');
 const next=normalizeConnection(config);
 if(priority)next.task.priority_map[option]=priority;
 else delete next.task.priority_map[option];
 return next;
}
export function setAssigneeMapping(config,fields,option,memberId){
 if(!currentOptions(config,fields,'assignee_field').includes(option))throw new Error('Unknown assignee option');
 if(memberId!==null&&(!Number.isInteger(memberId)||memberId<1))throw new Error('Invalid assignee');
 const next=normalizeConnection(config);
 if(memberId===null)delete next.task.assignee_map[option];
 else next.task.assignee_map[option]=memberId;
 return next;
}
export function connectionIssues(config,fields){
 const errors=[];
 const byId=Object.fromEntries(fields.map(field=>[field.id,field]));
 if(config.enabled&&!['work_item','task','calendar'].some(target=>config[target].enabled))
  errors.push('Enable at least one destination to activate a connection');
 const validField=(id,types,label)=>{
  if(id&&(!byId[id]||!types.includes(byId[id].type)))errors.push(label+' uses an invalid form field');
 };
 for(const kind of ['work_item','task','calendar']){
  if(!config[kind]||typeof config[kind].enabled!=='boolean')errors.push('Invalid destination settings: '+kind);
 }
 validField(config.work_item?.title_field,['text','textarea','select','radio'],'Work Item title');
 validField(config.work_item?.description_field,['text','textarea'],'Work Item description');
 if(config.work_item?.enabled&&config.work_item?.existing_id)
  errors.push('Creating a Work Item cannot also choose an existing Work Item');
 if(!config.work_item?.enabled&&config.work_item?.existing_id&&!config.task?.enabled)
  errors.push('An existing Work Item requires a generated task');
 validField(config.task?.title_field,['text','textarea','select','radio'],'Task title');
 validField(config.task?.priority_field,['select','radio'],'Task priority');
 validField(config.task?.due_date_field,['date'],'Task due date');
 validField(config.task?.assignee_field,['select','radio'],'Task assignee');
 if(!priorities.includes(config.task?.priority_default))
  errors.push('Choose a valid default task priority');
 if(config.task?.assignee_mode==='field'&&!config.task?.assignee_field)
  errors.push('Choose a team choice field for dynamic assignment');
 if(config.task?.assignee_mode==='fixed'&&!(config.task?.assignee_id>0))
  errors.push('Choose a member for fixed assignment');
 validField(config.calendar?.title_field,['text','textarea','select','radio'],'Calendar title');
 validField(config.calendar?.date_field,['date'],'Calendar date');
 if(config.calendar?.enabled&&!config.calendar?.date_field)
  errors.push('Select a date field for calendar creation');
 const time=/^([01]\d|2[0-3]):[0-5]\d$/;
 if(!time.test(config.calendar?.start_time||'')||!time.test(config.calendar?.end_time||'')||
  config.calendar.start_time>=config.calendar.end_time)
  errors.push('Calendar start/end times must be valid and ordered');
 return errors;
}
