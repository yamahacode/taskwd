import { useEffect,useState } from 'react';
import { Card,Button } from '@uipath/apollo-wind/components/ui';
import { taskInsights, workItemHealth } from './insightActivityModel.mjs';

type Task={status:string;due_date?:string|null;work_item_id?:number|null};
type WorkItem={id:number;name:string};
type Props={wid:number;csrf:string;tasks:Task[];today:string;onError:(message:string)=>void};

export function Insights({wid,csrf,tasks,today,onError}:Props){
 const [items,setItems]=useState<WorkItem[]>([]);
 const [members,setMembers]=useState(0);
 const [busy,setBusy]=useState(false);
 const [reload,setReload]=useState(0);
 useEffect(()=>{
  let live=true;setBusy(true);
  const load=async<T,>(path:string,label:string)=>{
   const response=await fetch('/api/w/'+wid+'/'+path,{credentials:'same-origin',headers:{'X-CSRF-Token':csrf}});
   const data=await response.json();if(!response.ok)throw new Error(data.error||'Could not load '+label);return data as T;
  };
  Promise.all([load<WorkItem[]>('work-items','work items'),load<unknown[]>('members','team members')])
   .then(([data,people])=>{if(live){setItems(data);setMembers(people.length)}})
   .catch(error=>{if(live)onError((error as Error).message)})
   .finally(()=>{if(live)setBusy(false)});
  return ()=>{live=false};
 },[wid,csrf,reload,onError]);
 const data=taskInsights(tasks,today);
 const labels:Record<string,string>={backlog:'Backlog',todo:'To do',progress:'In progress',done:'Done'};
 return <div className="wind-studio" data-surface="insights">
  <div className="wind-section-head"><div><h2>Workspace insights</h2><p>Operational metrics for this workspace. Billing is out of scope.</p></div>
   <Button size="xs" variant="outline" disabled={busy} onClick={()=>setReload(n=>n+1)}>Refresh work items</Button></div>
  <section className="wind-metrics" aria-label="Operational metrics">
   {[[data.total,'Total tasks'],[data.completionRate+'%','Completion rate'],[data.overdue,'Overdue tasks'],[items.length,'Work Items'],[members,'Team members']].map(
    ([value,label])=><Card className="wind-metric" key={label}><strong>{value}</strong><span>{label}</span></Card>)}
  </section>
  <Card className="wind-surface"><h3>Task distribution</h3>
   {data.statuses.map(item=><div className="wind-register-row" key={item.status}>
    <div><strong>{labels[item.status]}</strong><small>{item.count} tasks</small></div>
    <progress value={item.count} max={Math.max(1,data.total)} aria-label={labels[item.status]+' task share'}/>
   </div>)}
   {!data.total&&<p className="quiet">No tasks in this workspace.</p>}
  </Card>
  <Card className="wind-surface" data-surface="work-item-health"><h3>Work Item health</h3>
   {(workItemHealth(items,tasks) as {id:number;name:string;total:number;done:number;percent:number}[]).map(row=>
    <div className="wind-register-row" key={row.id}>
     <div><strong>{row.name}</strong><small>{row.done} of {row.total} tasks · {row.percent}%</small></div>
     <progress value={row.done} max={Math.max(1,row.total)} aria-label={row.name+' completion'}/>
    </div>)}
   {!items.length&&<p className="quiet">Work Items will appear here once created.</p>}
  </Card>
 </div>;
}
