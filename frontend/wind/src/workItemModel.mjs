/** Pure Work Items helpers. Backend remains authoritative for membership and write access. */
export const canEditWorkItems = role => Boolean(role && role!=='viewer');
export const filterWorkItems = (items,query='') => {
 const term=query.trim().toLocaleLowerCase();
 return items.filter(item=>!term||[item.name,item.description]
  .some(value=>String(value||'').toLocaleLowerCase().includes(term)));
};
export const workItemProgress = (tasks,id) => {
 const related=tasks.filter(task=>Number(task.work_item_id)===Number(id));
 const completed=related.filter(task=>task.status==='done').length;
 return {total:related.length,completed,open:related.length-completed};
};
