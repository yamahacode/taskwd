/** DnD validation shared by the desktop board; select fallback remains keyboard/touch-friendly. */
import { canEditTask } from './taskWorkspaceModel.mjs';

const COLUMNS=new Set(['backlog','todo','progress','done']);
export function resolveBoardDrop(tasks,role,rawId,status){
 if(typeof rawId!=='string'||!/^[1-9]\d*$/.test(rawId))return null;
 const id=Number(rawId);
 if(!Number.isSafeInteger(id)||!COLUMNS.has(status))return null;
 const task=tasks.find(item=>item.id===id);
 if(!task||!canEditTask(task,role)||task.status===status)return null;
 return {task,status};
}

/** Revalidate the source snapshot after a fresh GET. Do not clobber newer status. */
export function isFreshBoardMove(displayed,current,role,status){
 return Boolean(displayed&&current&&displayed.id===current.id
   &&displayed.status===current.status&&COLUMNS.has(status)
   &&current.status!==status&&canEditTask(current,role));
}
