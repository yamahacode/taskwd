import { Badge, Button, Card } from '@uipath/apollo-wind/components/ui';
import { ArrowUpRight, CalendarDays, CheckCircle2, Clock } from 'lucide-react';
import { myDayBuckets } from './taskWorkspaceModel.mjs';
import type { OperationalTask } from './TaskDetails';

type Props={tasks:OperationalTask[];userId:number;today:string;
 onOpen:(task:OperationalTask)=>void;onShowCalendar:()=>void};
export function MyDay({tasks,userId,today,onOpen,onShowCalendar}:Props){
 const mine=tasks.filter(task=>task.assigned_to===userId);
 const buckets=myDayBuckets(mine,today);
 const pending=mine.filter(task=>task.status!=='done').length;
 return <div className="wind-studio" data-surface="operator-my-day">
  <Card className="wind-surface"><div className="wind-section-head">
   <div><h2>My Day · {today}</h2>
    <p>{pending} open tasks assigned to you, prioritized by due date.</p></div>
   <Button size="sm" variant="outline" onClick={onShowCalendar}>
    <CalendarDays size={15}/> Open calendar</Button>
  </div>
   <div className="wind-day-summary">
    {buckets.slice(0,3).map((bucket:{id:string;label:string;tasks:OperationalTask[]})=>
     <div key={bucket.id}><strong>{bucket.tasks.length}</strong><span>{bucket.label}</span></div>)}
   </div>
  </Card>
  {buckets.map((bucket:{id:string;label:string;tasks:OperationalTask[]})=>
   <Card className="wind-surface" key={bucket.id}>
    <div className="wind-section-head"><h2>
     {bucket.id==='overdue'?<Clock size={17}/>:bucket.id==='today'?<CalendarDays size={17}/>:<CheckCircle2 size={17}/>}
     {bucket.label}</h2><Badge variant="secondary">{bucket.tasks.length}</Badge></div>
    {bucket.tasks.map(task=><div className="wind-register-row" key={task.id}>
     <Clock size={16}/><div><strong>{task.title}</strong>
      <small>{task.work_item_name||'General task'} · {task.due_date||'No due date'}</small></div>
     <Badge variant="secondary">{task.status}</Badge>
     <Button size="xs" variant="outline" onClick={()=>onOpen(task)}>
      Details <ArrowUpRight size={14}/></Button>
    </div>)}
    {!bucket.tasks.length&&<p className="quiet">Nothing in this group.</p>}
   </Card>)}
 </div>;
}
