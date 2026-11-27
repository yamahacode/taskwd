/** M3 date-only and task workflow presentation logic; Python API is the final authority. */
/** @typedef {{id:number,title:string,description?:string,status:string,priority:string,
 * work_item_id?:number|null,assigned_to?:number|null,due_date?:string|null,process?:object|null}} Task */
/** @typedef {{id:number,title:string,start_at:string,end_at:string,notes?:string}} Event */

export const canEditTask = (task,role) =>
 Boolean(task && role && role!=='viewer' && !task.process);

export function taskUpdatePayload(task,patch={}) {
 return {
  title:patch.title??task.title,
  description:patch.description??task.description??'',
  status:patch.status??task.status,
  priority:patch.priority??task.priority,
  work_item_id:Object.hasOwn(patch,'work_item_id')?patch.work_item_id:task.work_item_id??null,
  assigned_to:Object.hasOwn(patch,'assigned_to')?patch.assigned_to:task.assigned_to??null,
  due_date:Object.hasOwn(patch,'due_date')?patch.due_date:task.due_date??null
 };
}

export function taskBoardColumns(tasks) {
 const statuses=[['backlog','Backlog'],['todo','To do'],['progress','In progress'],['done','Done']];
 return statuses.map(([status,label])=>({
  status,label,tasks:tasks.filter(task=>task.status===status)
 }));
}
const dateOnly = date => date.toISOString().slice(0,10);
const utcDate = value=>new Date(value+'T00:00:00.000Z');
export function dateTodayLocal(date=new Date()){
 return [String(date.getFullYear()).padStart(4,'0'),String(date.getMonth()+1).padStart(2,'0'),
 String(date.getDate()).padStart(2,'0')].join('-');
}
export function myDayBuckets(tasks,today){
 const seven=utcDate(today);seven.setUTCDate(seven.getUTCDate()+7);
 const weekEnd=dateOnly(seven);
 const open=tasks.filter(task=>task.status!=='done');
 const has=(predicate)=>open.filter(predicate).sort((a,b)=>
  (a.due_date||'9999-99-99').localeCompare(b.due_date||'9999-99-99')||a.id-b.id);
 return [
  {id:'overdue',label:'Overdue',tasks:has(task=>Boolean(task.due_date&&task.due_date<today))},
  {id:'today',label:'Due today',tasks:has(task=>task.due_date===today)},
  {id:'week',label:'Next seven days',tasks:has(task=>Boolean(task.due_date&&task.due_date>today&&task.due_date<=weekEnd))},
  {id:'later',label:'Later',tasks:has(task=>Boolean(task.due_date&&task.due_date>weekEnd))},
  {id:'unscheduled',label:'Unscheduled',tasks:has(task=>!task.due_date)}
 ];
}
export function monthDates(month){
 if(!/^\d{4}-(0[1-9]|1[0-2])$/.test(month))return [];
 const start=utcDate(month+'-01'),first=start.getUTCDay();
 start.setUTCDate(start.getUTCDate()-((first+6)%7));
 const result=[];
 for(let i=0;i<42;i++){
  const date=dateOnly(start),inMonth=date.startsWith(month);
  result.push({date,inMonth});
  start.setUTCDate(start.getUTCDate()+1);
 }
 return result;
}
export function agendaForDate(tasks,events,date){
 return {
  tasks:tasks.filter(task=>task.due_date===date),
  events:events.filter(event=>event.start_at.slice(0,10)<=date&&
   event.end_at.slice(0,10)>=date).sort((a,b)=>a.start_at.localeCompare(b.start_at))
 };
}
export function validEventWindow(start,end){
 const pattern=/^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])T([0-2]\d):[0-5]\d$/;
 if(!pattern.test(start)||!pattern.test(end))return false;
 const valid=value=>{
  const parsed=new Date(value+':00Z');
  return !Number.isNaN(parsed.valueOf())&&parsed.toISOString().slice(0,16)===value;
 };
 return valid(start)&&valid(end)&&start<end;
}

// Payload for POST /api/w/:id/tasks from the New task dialog. `assignee` is '' (Unassigned) or a member id string.
export const newTaskPayload = (form, assignee) => ({
  title: String(form.title || '').trim(), description: form.description || '',
  priority: form.priority || 'medium', status: 'todo',
  assigned_to: assignee === '' || assignee == null ? null : Number(assignee),
  work_item_id: form.workItemId ?? null, due_date: form.dueDate || null,
});
