import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { CalendarDays, ChevronLeft, ChevronRight, Plus, Save, Trash2 } from 'lucide-react';
import { agendaForDate, dateTodayLocal, monthDates, validEventWindow } from './taskWorkspaceModel.mjs';
import type { OperationalTask } from './TaskDetails';

type Event={id:number;title:string;start_at:string;end_at:string;notes:string;source_submission_id?:number};
type EventDraft={title:string;start_at:string;end_at:string;notes:string};
type Props={wid:number;csrf:string;role:string;tasks:OperationalTask[];
 onOpenTask:(task:OperationalTask)=>void;onError:(message:string)=>void;onNotice:(message:string)=>void};
const weekdays=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
const emptyDraft=(date:string):EventDraft=>({title:'',start_at:date+'T09:00',end_at:date+'T10:00',notes:''});
function shiftMonth(value:string,increment:number){
 const [year,month]=value.split('-').map(Number);
 const date=new Date(Date.UTC(year,month-1+increment,1));
 return date.toISOString().slice(0,7);
}
async function api<T>(url:string,csrf:string,options:RequestInit={}):Promise<T>{
 const response=await fetch(url,{...options,credentials:'same-origin',headers:{
  ...(options.body?{'Content-Type':'application/json'}:{}),
  ...(options.method&&options.method!=='GET'?{'X-CSRF-Token':csrf}:{}),...options.headers}});
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(data.error||'Request failed ('+response.status+')');
 return data as T;
}
export function CalendarView({wid,csrf,role,tasks,onOpenTask,onError,onNotice}:Props){
 const today=dateTodayLocal();
 const [month,setMonth]=useState(today.slice(0,7));
 const [selectedDate,setSelectedDate]=useState(today);
 const [events,setEvents]=useState<Event[]>([]);
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [refresh,setRefresh]=useState(0);
 const [editing,setEditing]=useState<number|'new'|null>(null);
 const [draft,setDraft]=useState<EventDraft>(emptyDraft(today));
 const canWrite=role!=='viewer';
 const base='/api/w/'+wid+'/events';
 const cells=useMemo(()=>monthDates(month),[month]);
 const selected=agendaForDate(tasks,events,selectedDate);
 const formatMonth=new Date(month+'-01T00:00:00.000Z').toLocaleString('en-IE',{
  month:'long',year:'numeric',timeZone:'UTC'});
 useEffect(()=>{
  let live=true;setLoading(true);
  api<Event[]>(base,csrf).then(result=>{if(live)setEvents(result)})
   .catch(error=>{if(live)onError((error as Error).message)})
   .finally(()=>{if(live)setLoading(false)});
  return ()=>{live=false};
 },[base,csrf,onError,refresh]);
 useEffect(()=>{
  const date=dateTodayLocal();setMonth(date.slice(0,7));setSelectedDate(date);setEditing(null);
 },[wid]);
 const pick=(date:string)=>{
  setSelectedDate(date);
  if(date.slice(0,7)!==month)setMonth(date.slice(0,7));
  setEditing(null);
 };
 const openNew=()=>{setDraft(emptyDraft(selectedDate));setEditing('new')};
 const openEvent=(event:Event)=>{
  setDraft({title:event.title,start_at:event.start_at.slice(0,16),
   end_at:event.end_at.slice(0,16),notes:event.notes||''});
  setEditing(event.id);
 };
 const save=(event:FormEvent)=>{
  event.preventDefault();if(!canWrite||busy)return;
  if(!draft.title.trim()){onError('Event title is required.');return}
  if(!validEventWindow(draft.start_at,draft.end_at)){
   onError('Event end must be later than its start, with valid dates and times.');return;
  }
  void (async()=>{
   setBusy(true);onError('');
   try{
    const payload={...draft,title:draft.title.trim()};
    if(editing==='new'){
     await api(base,csrf,{method:'POST',body:JSON.stringify(payload)});
     onNotice('Calendar event created.');
    }else if(editing!==null){
     await api('/api/events/'+editing,csrf,{method:'PATCH',body:JSON.stringify(payload)});
     onNotice('Calendar event saved.');
    }
    setEvents(await api<Event[]>(base,csrf));setEditing(null);
    pick(draft.start_at.slice(0,10));
   }catch(error){onError((error as Error).message)}
   finally{setBusy(false)}
  })();
 };
 const remove=()=>{
  if(!canWrite||editing===null||editing==='new')return;
  if(!window.confirm('Delete this calendar event?'))return;
  const id=editing;
  void (async()=>{
   setBusy(true);onError('');
   try{
    await api('/api/events/'+id,csrf,{method:'DELETE'});
    setEvents(await api<Event[]>(base,csrf));setEditing(null);onNotice('Calendar event deleted.');
   }catch(error){onError((error as Error).message)}
   finally{setBusy(false)}
  })();
 };
 return <div className="wind-studio" data-surface="operator-calendar">
  <Card className="wind-surface">
   <div className="wind-section-head"><div>
    <h2><CalendarDays size={19}/> {formatMonth}</h2>
    <p>Scheduled events and task due dates from your workspace.</p></div>
    <div className="wind-actions">
     <Button size="sm" variant="outline" aria-label="Previous month"
      onClick={()=>setMonth(value=>shiftMonth(value,-1))}><ChevronLeft size={16}/></Button>
     <Button size="sm" variant="outline" onClick={()=>{setMonth(today.slice(0,7));setSelectedDate(today)}}>Today</Button>
     <Button size="sm" variant="outline" aria-label="Next month"
      onClick={()=>setMonth(value=>shiftMonth(value,1))}><ChevronRight size={16}/></Button>
     {canWrite&&<Button size="sm" onClick={openNew}><Plus size={16}/> New event</Button>}
    </div>
   </div>
   {loading&&<p role="status">Loading calendar events…</p>}
   <div className="wind-calendar">
    {weekdays.map(day=><div className="wind-cal-weekday" key={day}>{day}</div>)}
    {cells.map((day:{date:string;inMonth:boolean})=>{
     const items=agendaForDate(tasks,events,day.date);
     return <button type="button" key={day.date} className={'wind-cal-day '+
      (!day.inMonth?'outside ':'')+(day.date===today?'today ':'')+
      (day.date===selectedDate?'selected':'')}
      aria-label={'Select '+day.date} aria-pressed={day.date===selectedDate}
      onClick={()=>pick(day.date)}>
      <time dateTime={day.date}>{Number(day.date.slice(-2))}</time>
      {items.events.length>0&&<small>{items.events.length} event{items.events.length!==1?'s':''}</small>}
      {items.tasks.length>0&&<small>{items.tasks.length} due</small>}
     </button>;
    })}
   </div>
  </Card>
  <Card className="wind-surface">
   <div className="wind-section-head"><div><h2>{selectedDate}</h2>
    <p>Agenda for the selected date</p></div>
    <Badge variant="secondary">{selected.events.length} events · {selected.tasks.length} tasks</Badge></div>
   {selected.events.map((entry:Event)=><div className="wind-register-row" key={'e'+entry.id}>
    <CalendarDays size={17}/><div><strong>{entry.title}</strong>
     <small>{entry.start_at.slice(0,16)} – {entry.end_at.slice(0,16)}</small>
     {entry.notes&&<small>{entry.notes}</small>}</div>
    {canWrite&&<Button size="xs" variant="outline" onClick={()=>openEvent(entry)}>Edit event</Button>}
   </div>)}
   {selected.tasks.map((task:OperationalTask)=><div className="wind-register-row" key={'t'+task.id}>
    <CalendarDays size={17}/><div><strong>{task.title}</strong>
     <small>Due today · {task.work_item_name||'General task'}</small></div>
    <Badge variant={task.status==='done'?'success':'secondary'}>{task.status}</Badge>
    <Button size="xs" variant="outline" onClick={()=>onOpenTask(task)}>Task details</Button>
   </div>)}
   {!selected.events.length&&!selected.tasks.length&&<p className="quiet">Nothing scheduled for this date.</p>}
  </Card>
  {editing!==null&&canWrite&&<Card className="wind-surface" data-surface="calendar-event-editor">
   <div className="wind-section-head"><h2>{editing==='new'?'New event':'Edit event'}</h2>
    <Button size="sm" variant="ghost" onClick={()=>setEditing(null)}>Cancel</Button></div>
   <form className="wind-form" onSubmit={save}>
    <label>Event title<Input required maxLength={180} value={draft.title}
     onChange={e=>setDraft(d=>({...d,title:e.target.value}))}/></label>
    <div className="wind-studio-fields">
     <label>Starts<Input type="datetime-local" required value={draft.start_at}
      onChange={e=>setDraft(d=>({...d,start_at:e.target.value}))}/></label>
     <label>Ends<Input type="datetime-local" required value={draft.end_at}
      onChange={e=>setDraft(d=>({...d,end_at:e.target.value}))}/></label>
    </div>
    <label>Notes<textarea aria-label="Event notes" maxLength={1000} value={draft.notes}
     onChange={e=>setDraft(d=>({...d,notes:e.target.value}))}/></label>
    <div className="wind-actions"><Button type="submit" disabled={busy||!draft.title.trim()}>
      <Save size={15}/> Save event</Button>
     {editing!=='new'&&<Button type="button" variant="outline" disabled={busy}
      onClick={remove}><Trash2 size={15}/> Delete event</Button>}
    </div>
   </form>
  </Card>}
 </div>;
}
