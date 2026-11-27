import { useEffect, useState, type FormEvent } from 'react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { Check, ClipboardCheck, MessageSquare, Plus, Save, Trash2, X } from 'lucide-react';
import { ModalShell } from './ModalShell';
import { canEditTask, taskUpdatePayload } from './taskWorkspaceModel.mjs';

export type OperationalTask={id:number;title:string;description?:string;status:string;priority:string;
 assigned_to:number|null;assignee_name?:string;work_item_id?:number|null;work_item_name?:string;
 due_date?:string|null;process?:{instance_id:number}|null;created_at?:string;updated_at?:string};
type Draft={title:string;description:string;status:string;priority:string;
 assigned_to:number|null;work_item_id:number|null;due_date:string|null};
type Member={id:number;name:string;role:string};
type WorkItem={id:number;name:string};
type Checklist={id:number;label:string;done:number|boolean};
type Comment={id:number;user_id:number;author:string;body:string;created_at:string};
type Props={wid:number;csrf:string;role:string;userId:number;task:OperationalTask;
 onClose:()=>void;onChanged:()=>Promise<void>;onError:(message:string)=>void;
 onNotice:(message:string)=>void;onOpenProcess:()=>void};
async function request<T>(url:string,csrf:string,opts:RequestInit={}):Promise<T>{
 const response=await fetch(url,{...opts,credentials:'same-origin',headers:{
  ...(opts.body?{'Content-Type':'application/json'}:{}),
  ...(opts.method&&opts.method!=='GET'?{'X-CSRF-Token':csrf}:{}),...opts.headers}});
 const body=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(body.error||'Request failed ('+response.status+')');
 return body as T;
}
export function TaskDetails({wid,csrf,role,userId,task,onClose,onChanged,onError,onNotice,onOpenProcess}:Props){
 const [details,setDetails]=useState<OperationalTask>(task);
 const [draft,setDraft]=useState<Draft>(taskUpdatePayload(task) as Draft);
 const [members,setMembers]=useState<Member[]>([]);
 const [items,setItems]=useState<WorkItem[]>([]);
 const [checklist,setChecklist]=useState<Checklist[]>([]);
 const [comments,setComments]=useState<Comment[]>([]);
 const [newChecklist,setNewChecklist]=useState('');
 const [newComment,setNewComment]=useState('');
 const [editing,setEditing]=useState(false);
 const [busy,setBusy]=useState(false);
 const [loading,setLoading]=useState(true);
 const writable=role!=='viewer';
 const editable=canEditTask(details,role);
 const base='/api/tasks/'+task.id;
 useEffect(()=>{
  let live=true;
  setLoading(true);setEditing(false);setDetails(task);setDraft(taskUpdatePayload(task) as Draft);
  setChecklist([]);setComments([]);setMembers([]);setItems([]);
  Promise.all([
   request<OperationalTask>(base,csrf),request<Checklist[]>(base+'/checklist',csrf),
   request<Comment[]>(base+'/comments',csrf),
   request<Member[]>('/api/w/'+wid+'/members',csrf),
   request<WorkItem[]>('/api/w/'+wid+'/work-items',csrf)
  ]).then(([value,checks,notes,team,work])=>{
   if(!live)return;
   setDetails(value);setDraft(taskUpdatePayload(value) as Draft);
   setChecklist(checks);setComments(notes);setMembers(team);setItems(work);
  }).catch(err=>{if(live)onError((err as Error).message)})
   .finally(()=>{if(live)setLoading(false)});
  return ()=>{live=false};
 },[wid,csrf,task.id,base,onError]);
 const update=(patch:Partial<Draft>)=>setDraft(previous=>({...previous,...patch}));
 const perform=async(fn:()=>Promise<void>)=>{
  setBusy(true);onError('');
  try{await fn()}catch(err){onError((err as Error).message)}finally{setBusy(false)}
 };
 const save=(event:FormEvent)=>{
  event.preventDefault();
  if(!editable||!draft.title.trim())return;
  void perform(async()=>{
   const actual=await request<OperationalTask>(base,csrf);
   if(actual.process)throw new Error('Process-bound tasks must be updated through the process step.');
   const payload=taskUpdatePayload(actual,{...draft,title:draft.title.trim()});
   await request(base,csrf,{method:'PATCH',body:JSON.stringify(payload)});
   const current=await request<OperationalTask>(base,csrf);
   setDetails(current);setDraft(taskUpdatePayload(current) as Draft);
   setEditing(false);await onChanged();onNotice('Task details saved.');
  });
 };
 const remove=()=>{
  if(!editable||!window.confirm('Delete this task permanently? This cannot be undone.'))return;
  void perform(async()=>{
   const actual=await request<OperationalTask>(base,csrf);
   if(actual.process)throw new Error('A task bound to a process cannot be deleted.');
   await request(base,csrf,{method:'DELETE'});
   onClose();await onChanged();onNotice('Task deleted.');
  });
 };
 const addCheck=(event:FormEvent)=>{
  event.preventDefault();if(!writable||!newChecklist.trim())return;
  void perform(async()=>{
   await request(base+'/checklist',csrf,{method:'POST',
    body:JSON.stringify({label:newChecklist.trim()})});
   setChecklist(await request<Checklist[]>(base+'/checklist',csrf));setNewChecklist('');
  });
 };
 const toggleCheck=(check:Checklist)=>{
  if(!writable)return;
  void perform(async()=>{
   await request(base+'/checklist/'+check.id,csrf,{method:'PATCH',
    body:JSON.stringify({done:!Boolean(check.done)})});
   setChecklist(await request<Checklist[]>(base+'/checklist',csrf));
  });
 };
 const removeCheck=(check:Checklist)=>{
  if(!writable)return;
  void perform(async()=>{
   await request(base+'/checklist/'+check.id,csrf,{method:'DELETE'});
   setChecklist(await request<Checklist[]>(base+'/checklist',csrf));
  });
 };
 const addComment=(event:FormEvent)=>{
  event.preventDefault();if(!writable||!newComment.trim())return;
  void perform(async()=>{
   await request(base+'/comments',csrf,{method:'POST',body:JSON.stringify({body:newComment.trim()})});
   setComments(await request<Comment[]>(base+'/comments',csrf));setNewComment('');
  });
 };
 const removeComment=(comment:Comment)=>{
  if(!writable||(comment.user_id!==userId&&role!=='owner'&&role!=='admin'))return;
  if(!window.confirm('Delete this comment?'))return;
  void perform(async()=>{
   await request(base+'/comments/'+comment.id,csrf,{method:'DELETE'});
   setComments(await request<Comment[]>(base+'/comments',csrf));
  });
 };
 return <ModalShell onClose={onClose} fallbackFocusSelector='button[aria-current="page"]'>
  <Card className="wind-modal wind-task-dialog" role="dialog" aria-modal="true"
   aria-labelledby="task-detail-heading" data-surface="task-details">
   <div className="wind-modal-head"><div>
    <p className="overline">TASK #{task.id}</p>
    <h2 id="task-detail-heading">{details.title}</h2>
    </div><Button size="xs" variant="ghost" aria-label="Close task details" onClick={onClose}><X size={18}/></Button>
   </div>
   {loading&&<p role="status">Loading task details…</p>}
   {details.process&&<p className="wind-note">This task belongs to a governed process. Use the process step controls to change its status or assignment.</p>}
   <div className="wind-actions">
    <Badge variant={details.status==='done'?'success':'secondary'}>{details.status}</Badge>
    <Badge variant="outline">{details.priority}</Badge>
    {editable&&!editing&&<Button size="sm" variant="outline" disabled={busy} onClick={()=>setEditing(true)}>Edit task</Button>}
    {details.process&&<Button size="sm" variant="outline" onClick={onOpenProcess}>Open process</Button>}
    {editable&&!editing&&<Button size="sm" variant="ghost" disabled={busy}
     onClick={remove}><Trash2 size={14}/> Delete</Button>}
   </div>
   {editing?<form className="wind-form" onSubmit={save} data-surface="task-editor">
    <label>Task title<Input required maxLength={180} value={draft.title}
     onChange={e=>update({title:e.target.value})}/></label>
    <label>Description<textarea aria-label="Task description" maxLength={5000} value={draft.description}
     onChange={e=>update({description:e.target.value})}/></label>
    <div className="wind-studio-fields">
     <label>Status<select value={draft.status} onChange={e=>update({status:e.target.value})}>
      <option value="backlog">Backlog</option><option value="todo">To do</option>
      <option value="progress">In progress</option><option value="done">Done</option>
     </select></label>
     <label>Priority<select value={draft.priority} onChange={e=>update({priority:e.target.value})}>
      <option value="low">Low</option><option value="medium">Medium</option>
      <option value="high">High</option><option value="urgent">Urgent</option>
     </select></label>
     <label>Due date<Input type="date" value={draft.due_date||''}
      onChange={e=>update({due_date:e.target.value||null})}/></label>
     <label>Assign to<select value={draft.assigned_to??''}
      onChange={e=>update({assigned_to:e.target.value?Number(e.target.value):null})}>
      <option value="">Unassigned</option>
      {members.map(person=><option key={person.id} value={person.id}>{person.name}</option>)}
     </select></label>
     <label>Work item<select value={draft.work_item_id??''}
      onChange={e=>update({work_item_id:e.target.value?Number(e.target.value):null})}>
      <option value="">General task</option>
      {items.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
     </select></label>
    </div>
    <div className="wind-actions">
     <Button type="submit" disabled={busy||!draft.title.trim()}><Save size={15}/> Save task</Button>
     <Button type="button" variant="outline" disabled={busy} onClick={()=>setEditing(false)}>Cancel</Button>
    </div>
   </form>:<div className="wind-task-summary">
    <p>{details.description||'No description provided.'}</p>
    <dl className="wind-task-facts">
     <div><dt>Assigned to</dt><dd>{details.assignee_name||'Unassigned'}</dd></div>
     <div><dt>Work item</dt><dd>{details.work_item_name||'General task'}</dd></div>
     <div><dt>Due date</dt><dd>{details.due_date||'Not scheduled'}</dd></div>
    </dl>
   </div>}
   <div className="wind-task-related">
    <section aria-label="Task checklist"><h3><ClipboardCheck size={17}/> Checklist</h3>
     {checklist.map(check=><div className="wind-check-row" key={check.id}>
      <label><input type="checkbox" checked={Boolean(check.done)} disabled={!writable||busy}
       onChange={()=>toggleCheck(check)}/><span>{check.label}</span></label>
      {writable&&<Button size="xs" variant="ghost" aria-label={'Remove checklist item '+check.label}
       disabled={busy} onClick={()=>removeCheck(check)}><X size={14}/></Button>}
     </div>)}
     {!checklist.length&&<p className="quiet">No checklist items.</p>}
     {writable&&<form className="wind-actions" onSubmit={addCheck}>
      <Input aria-label="New checklist item" maxLength={200} value={newChecklist}
       onChange={e=>setNewChecklist(e.target.value)} placeholder="Checklist item"/>
      <Button size="sm" disabled={busy||!newChecklist.trim()} type="submit"><Plus size={15}/> Add</Button>
     </form>}
    </section>
    <section aria-label="Task comments"><h3><MessageSquare size={17}/> Comments</h3>
     {comments.map(comment=><div className="wind-task-comment" key={comment.id}>
      <div className="wind-section-head"><strong>{comment.author}</strong>
       <small>{comment.created_at}</small></div>
      <p>{comment.body}</p>
      {writable&&(comment.user_id===userId||role==='owner'||role==='admin')&&
       <Button size="xs" variant="ghost" disabled={busy} onClick={()=>removeComment(comment)}
        aria-label={'Delete comment '+comment.id}><Trash2 size={13}/></Button>}
     </div>)}
     {!comments.length&&<p className="quiet">No comments yet.</p>}
     {writable&&<form className="wind-form" onSubmit={addComment}>
      <label>Add comment<textarea aria-label="Add comment" maxLength={2000} value={newComment}
       onChange={e=>setNewComment(e.target.value)}/></label>
      <Button size="sm" disabled={busy||!newComment.trim()} type="submit"><Check size={15}/> Post comment</Button>
     </form>}
    </section>
   </div>
  </Card>
 </ModalShell>;
}
