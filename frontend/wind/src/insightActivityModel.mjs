export function taskInsights(tasks,today) {
 const statuses=['backlog','todo','progress','done'].map(status=>({
   status,count:tasks.filter(task=>task.status===status).length
 }));
 const completed=statuses.find(item=>item.status==='done').count;
 return {total:tasks.length,completed,completionRate:tasks.length?Math.round(completed*100/tasks.length):0,
  overdue:tasks.filter(task=>task.status!=='done'&&task.due_date&&task.due_date<today).length,statuses};
}
export function filterActivity(rows,query='') {
 const term=query.trim().toLocaleLowerCase();
 if(!term)return rows;
 return rows.filter(row=>[row.actor_name,row.action,row.target_title,row.target_type].some(
  value=>String(value||'').toLocaleLowerCase().includes(term)));
}

/** Legacy "Work Item health": per work item, done vs linked tasks. */
export function workItemHealth(items,tasks) {
 return items.map(item=>{
  const linked=tasks.filter(task=>task.work_item_id===item.id);
  const done=linked.filter(task=>task.status==='done').length;
  return {id:item.id,name:item.name,total:linked.length,done,percent:linked.length?Math.round(done*100/linked.length):0};
 });
}
