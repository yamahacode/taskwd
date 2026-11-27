import { useState, type DragEvent } from 'react';
import { Badge, Button, Card } from '@uipath/apollo-wind/components/ui';
import { ArrowRight, Columns3, ClipboardList } from 'lucide-react';
import { canEditTask, taskBoardColumns, taskUpdatePayload } from './taskWorkspaceModel.mjs';
import type { OperationalTask } from './TaskDetails';
import { resolveBoardDrop, isFreshBoardMove } from './taskBoardDragModel.mjs';

type Props={csrf:string;role:string;tasks:OperationalTask[];onOpen:(task:OperationalTask)=>void;
 onChanged:()=>Promise<void>;onError:(message:string)=>void;onNotice:(message:string)=>void};
const STATUSES=['backlog','todo','progress','done'];
async function request<T>(url:string,csrf:string,opts:RequestInit={}):Promise<T>{
 const response=await fetch(url,{...opts,credentials:'same-origin',headers:{
  ...(opts.body?{'Content-Type':'application/json'}:{}),
  ...(opts.method&&opts.method!=='GET'?{'X-CSRF-Token':csrf}:{}),...opts.headers}});
 const body=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(body.error||'Request failed ('+response.status+')');
 return body as T;
}
export function TaskBoard({csrf,role,tasks,onOpen,onChanged,onError,onNotice}:Props){
 const [busyId,setBusyId]=useState<number|null>(null);
 const [dropTarget,setDropTarget]=useState<string|null>(null);
 const columns=taskBoardColumns(tasks);
 const move=(task:OperationalTask,status:string)=>{
  if(status===task.status||!STATUSES.includes(status)||!canEditTask(task,role))return;
  void (async()=>{
   setBusyId(task.id);onError('');
   try{
    const current=await request<OperationalTask>('/api/tasks/'+task.id,csrf);
    if(!canEditTask(current,role))throw new Error('A process-bound task cannot be moved directly.');
    if(!isFreshBoardMove(task,current,role,status)){
     await onChanged();
     throw new Error('This task changed elsewhere. The board was refreshed; retry your move.');
    }
    // The server checks the read snapshot atomically with the move. A
    // separate GET alone cannot prevent lost updates by another editor.
    const expected_task={
     project_id:current.work_item_id??null,title:current.title,
     description:current.description??'',status:current.status,priority:current.priority,
     due_date:current.due_date??null,assigned_to:current.assigned_to??null
    };
    await request('/api/tasks/'+task.id,csrf,{method:'PATCH',
     body:JSON.stringify({...taskUpdatePayload(current,{status}),expected_task})});
    await onChanged();onNotice('Task moved to '+status+'.');
   }catch(err){
    if((err as Error).message.includes('Task changed elsewhere')){
     try{await onChanged()}catch{ /* Keep the original conflict error visible. */ }
    }
    onError((err as Error).message);
   }finally{setBusyId(null)}
  })();
 };
 const handleDrop=(event:DragEvent<HTMLElement>,status:string)=>{
  event.preventDefault();setDropTarget(null);
  if(busyId!==null)return;
  const item=resolveBoardDrop(tasks,role,event.dataTransfer.getData('application/x-taskafdy-task-id'),status);
  if(item)move(item.task,item.status);
 };
 return <div data-surface="operator-task-board" className="wind-board">
  {columns.map((column:{status:string;label:string;tasks:OperationalTask[]})=>
   <section className="wind-board-column" key={column.status}
    aria-label={column.label+' tasks'} data-drop-target={dropTarget===column.status?'true':undefined}
    onDragOver={event=>{if(busyId===null){event.preventDefault();event.dataTransfer.dropEffect='move';setDropTarget(column.status)}}}
    onDragLeave={event=>{if(!event.currentTarget.contains(event.relatedTarget as Node))setDropTarget(null)}}
    onDrop={event=>handleDrop(event,column.status)}>
    <header><h2><Columns3 size={16}/> {column.label}</h2>
     <Badge variant="secondary">{column.tasks.length}</Badge></header>
    {column.tasks.map(task=><Card className="wind-board-task" key={task.id}
     draggable={busyId===null&&canEditTask(task,role)}
     onDragStart={event=>{
      if(busyId!==null||!canEditTask(task,role)){event.preventDefault();return}
      event.dataTransfer.setData('application/x-taskafdy-task-id',String(task.id));
      event.dataTransfer.effectAllowed='move';
     }}
     onDragEnd={()=>setDropTarget(null)}>
     <button type="button" className="wind-board-open" onClick={()=>onOpen(task)}>
      <strong>{task.title}</strong><small>{task.work_item_name||'General task'}</small>
     </button>
     <div className="wind-board-meta"><span className={'wind-priority '+task.priority}>{task.priority}</span>
      {task.due_date&&<time dateTime={task.due_date}>{task.due_date}</time>}</div>
     {task.process?<Button size="xs" variant="outline" onClick={()=>onOpen(task)}>
      <ClipboardList size={14}/> Process task <ArrowRight size={12}/>
     </Button>:canEditTask(task,role)?
     <label className="wind-board-move">Move to
      <select value={task.status} disabled={busyId!==null} aria-label={'Move '+task.title}
       onChange={e=>move(task,e.target.value)}>
       {columns.map((target:{status:string;label:string})=>
        <option key={target.status} value={target.status}>{target.label}</option>)}
      </select>
     </label>:null}
    </Card>)}
    {!column.tasks.length&&<p className="quiet">No tasks</p>}
   </section>)}
 </div>;
}
