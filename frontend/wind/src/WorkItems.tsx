import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { ArrowLeft, ClipboardList, FolderKanban, Plus, RefreshCw, Save, Search, Trash2 } from 'lucide-react';
import { canEditWorkItems, filterWorkItems, workItemProgress } from './workItemModel.mjs';
import type { OperationalTask } from './TaskDetails';

type WorkItem={id:number;name:string;description:string;color:string;created_at?:string};
type Task=OperationalTask;
type Props={wid:number;csrf:string;role:string;tasks:Task[];
  onError:(value:string)=>void;onNotice:(value:string)=>void;onChanged:()=>Promise<void>;
  onOpenTask:(task:Task)=>void;onNewTask:(workItemId:number)=>void};
const DEFAULT_COLOR='#009FE3'; // Existing Python API default; not an application UI palette.
async function api<T>(url:string,csrf:string,options:RequestInit={}):Promise<T>{
 const response=await fetch(url,{...options,credentials:'same-origin',headers:{
  ...(options.body?{'Content-Type':'application/json'}:{}),
  ...(options.method&&options.method!=='GET'?{'X-CSRF-Token':csrf}:{}),...options.headers}});
 const body=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(body.error||'Request failed ('+response.status+')');
 return body as T;
}
export function WorkItems({wid,csrf,role,tasks,onError,onNotice,onChanged,onOpenTask,onNewTask}:Props){
 const [items,setItems]=useState<WorkItem[]>([]);
 const [query,setQuery]=useState('');
 const [selected,setSelected]=useState<number|null>(null);
 const [name,setName]=useState('');
 const [description,setDescription]=useState('');
 const [editing,setEditing]=useState(false);
 const [loading,setLoading]=useState(false);
 const [busy,setBusy]=useState(false);
 const [refresh,setRefresh]=useState(0);
 const writable=canEditWorkItems(role);
 const base='/api/w/'+wid+'/work-items';
 const current=items.find(item=>item.id===selected);
 const filtered:WorkItem[]=useMemo(()=>filterWorkItems(items,query),[items,query]);
 useEffect(()=>{
  let live=true;setLoading(true);
  api<WorkItem[]>(base,csrf).then(result=>{if(live)setItems(result)})
   .catch(error=>{if(live)onError((error as Error).message)})
   .finally(()=>{if(live)setLoading(false)});
  return ()=>{live=false};
 },[base,csrf,refresh,onError]);
 useEffect(()=>{setSelected(null);setEditing(false);setQuery('')},[wid]);
 const open=(item:WorkItem)=>{
  setSelected(item.id);setName(item.name);setDescription(item.description||'');setEditing(false);
 };
 const run=async(fn:()=>Promise<void>)=>{
  setBusy(true);onError('');
  try{await fn();setRefresh(x=>x+1);await onChanged()}
  catch(error){onError((error as Error).message)}
  finally{setBusy(false)}
 };
 const save=(event:FormEvent)=>{
  event.preventDefault();
  if(!writable||!name.trim())return;
  void run(async()=>{
   const payload={name:name.trim(),description,color:current?.color||DEFAULT_COLOR};
   if(current){
    await api('/api/work-items/'+current.id,csrf,{method:'PATCH',body:JSON.stringify(payload)});
    onNotice('Work item updated.');
   }else{
    const result=await api<{id:number}>(base,csrf,{method:'POST',body:JSON.stringify(payload)});
    setSelected(result.id);onNotice('Work item created.');
   }
   setEditing(false);
  });
 };
 const beginCreate=()=>{setSelected(null);setName('');setDescription('');setEditing(true)};
 const remove=()=>{
  if(!writable||!current)return;
  const count=tasks.filter(task=>task.work_item_id===current.id).length;
  if(!window.confirm('Delete work item '+current.name+'? '+(count?count+' linked tasks will remain but become unlinked.':'This cannot be undone.')))return;
  const id=current.id;
  void run(async()=>{
   await api('/api/work-items/'+id,csrf,{method:'DELETE'});
   setSelected(null);setEditing(false);onNotice('Work item deleted; existing tasks were preserved.');
  });
 };
 const linked=tasks.filter(task=>task.work_item_id===selected);
 return <div className="wind-studio" data-surface="operator-work-items">
  <Card className="wind-surface">
   <div className="wind-section-head"><div><h2>Work items</h2>
    <p>Track outcomes and the tasks linked to each work item.</p></div>
    <div className="wind-actions">
     <Button size="sm" variant="outline" disabled={loading} onClick={()=>setRefresh(x=>x+1)}>
      <RefreshCw size={15}/> Refresh</Button>
     {writable&&<Button size="sm" onClick={beginCreate}><Plus size={16}/> New work item</Button>}
    </div>
   </div>
   <label className="wind-search"><Search size={16}/>
    <Input value={query} onChange={e=>setQuery(e.target.value)}
     placeholder="Search work items" aria-label="Search work items"/>
   </label>
   {filtered.map(item=>{
    const progress=workItemProgress(tasks,item.id);
    return <div className="wind-register-row" key={item.id}>
     <FolderKanban size={18}/>
     <div><strong>{item.name}</strong><small>{item.description||'No description'}</small></div>
     <Badge variant="secondary">{progress.completed}/{progress.total} tasks done</Badge>
     <Button size="sm" variant="outline" onClick={()=>open(item)}>Open</Button>
    </div>;
   })}
   {!filtered.length&&<div className="wind-empty"><FolderKanban size={24}/>
    <strong>{loading?'Loading work items…':'No matching work items'}</strong>
    <span>Work items group related tasks and operational outcomes.</span></div>}
  </Card>
  {(current||editing)&&<Card className="wind-surface" data-surface="work-item-details">
   <div className="wind-section-head"><div><h2>{editing?(current?'Edit work item':'New work item'):current?.name}</h2>
    <p>{current?'Existing work item #'+current.id:'Create a work item in this workspace.'}</p></div>
    <Button size="sm" variant="ghost" onClick={()=>{setSelected(null);setEditing(false)}}>
     <ArrowLeft size={15}/> Close</Button>
   </div>
   {editing?<form className="wind-form" data-surface="work-item-editor" onSubmit={save}>
    <label>Name<Input maxLength={120} required value={name} onChange={e=>setName(e.target.value)}/></label>
    <label>Description<textarea aria-label="Work item description" maxLength={1000} value={description}
      onChange={e=>setDescription(e.target.value)}/></label>
    <div className="wind-actions"><Button type="submit" disabled={busy||!name.trim()}>
      <Save size={15}/> {current?'Save changes':'Create work item'}</Button>
     <Button variant="outline" type="button" onClick={()=>setEditing(false)}>Cancel</Button>
    </div>
   </form>:<>
    <p>{current?.description||'No description provided.'}</p>
    {writable&&<div className="wind-actions">
     <Button size="sm" onClick={()=>onNewTask(current!.id)}><Plus size={15}/> New linked task</Button>
     <Button size="sm" variant="outline" onClick={()=>setEditing(true)}>Edit details</Button>
     <Button size="sm" variant="outline" disabled={busy} onClick={remove}><Trash2 size={15}/> Delete work item</Button>
    </div>}
    <h3>Linked tasks</h3>
    {linked.map(task=><div className="wind-register-row" key={task.id}>
     <ClipboardList size={17}/><div><strong>{task.title}</strong><small>Task #{task.id}</small></div>
     <Badge variant={task.status==='done'?'success':'secondary'}>{task.status}</Badge>
     <Button size="xs" variant="outline" onClick={()=>onOpenTask(task)}>Task details</Button>
    </div>)}
    {!linked.length&&<p className="quiet">No tasks are linked to this work item yet.</p>}
   </>}
  </Card>}
 </div>;
}
