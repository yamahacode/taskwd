/** Pure operational view helpers. The Python API remains authoritative. */
/** @typedef {{id:number, title:string, description?:string, status:string, priority:string,
 * assigned_to:number|null, assignee_name?:string, work_item_name?:string,
 * due_date?:string|null,process?:{instance_id:number}|null}} Task */

export const isAdministrator = (role) => role === "owner" || role === "admin";

export const surfaceAllowed = (role, id) => id !== "admin" || isAdministrator(role);

export const canStartProcess = (role, definition) =>
  role !== "viewer" && Boolean(definition?.published_version);

export const canCompleteTask = (task, role, userId) =>
  role !== "viewer" && task?.status !== "done" && !task?.process &&
  (isAdministrator(role) || Number(task?.assigned_to) === Number(userId));

export const sectionsForRole = (role) => [
  { title: "WORK", items: [
    { id: "home", label: "Overview" },
    { id: "mine", label: "My Work" },
    { id: "day", label: "My Day" },
    { id: "tasks", label: "All Tasks" },
    { id: "board", label: "Task Board" },
    { id: "calendar", label: "Calendar" },
    { id: "work-items", label: "Work Items" },
    { id: "team", label: "Team" },
    { id: "insights", label: "Insights" },
    { id: "activity", label: "Activity" },
    { id: "pages", label: "Custom Pages" },
  ]},
  { title: "SUPPORT", items: [
    { id: "settings", label: "Settings" },
    { id: "help", label: "Help & Documentation" },
  ]},
  { title: "OPERATIONS", items: [
    { id: "processes", label: "Processes" },
    { id: "forms", label: "Forms" },
  ]},
  ...(isAdministrator(role) ? [
    { title: "CONFIGURE", items: [{ id: "admin", label: "Administration" }] },
  ] : []),
];

/** @param {Task[]} tasks
 *  @param {{scope?:string, userId?:number, query?:string, status?:string}} options
 *  @returns {Task[]}
 */
export function filterTasks(tasks, { scope = "all", userId, query = "", status = "all" } = {}) {
  const term = query.trim().toLocaleLowerCase();
  return tasks.filter(task =>
    (scope !== "mine" || Number(task.assigned_to) === Number(userId)) &&
    (status === "all" || task.status === status) &&
    (!term || [task.title, task.description, task.work_item_name, task.assignee_name]
      .some(value => String(value || "").toLocaleLowerCase().includes(term)))
  );
}

/** @param {Task} task @param {string} today */
export function isOverdue(task, today) {
  return Boolean(task.due_date && task.due_date < today && task.status !== "done");
}

/** @param {Task[]} tasks @param {string} today */
export function taskMetrics(tasks, today) {
  return {
    total: tasks.length,
    open: tasks.filter(t => t.status !== "done").length,
    progress: tasks.filter(t => t.status === "progress").length,
    overdue: tasks.filter(t => isOverdue(t, today)).length,
  };
}

export const taskStatusLabel = (status) =>
  ({ backlog: "Backlog", todo: "To do", progress: "In progress", done: "Done" }[status] || status);

export const workspaceViewData = (currentWorkspaceId, loadedWorkspaceId, data) =>
  currentWorkspaceId != null && currentWorkspaceId === loadedWorkspaceId ? data :
  {tasks:[], processes:[], forms:[]};
