import test from "node:test";
import assert from "node:assert/strict";
import { filterTasks, taskMetrics, sectionsForRole, isOverdue, workspaceViewData, canCompleteTask, isAdministrator, canStartProcess, surfaceAllowed } from "./model.mjs";

const tasks = [
  { id: 1, title: "Replace sensor", status: "todo", priority: "high", assigned_to: 8, due_date: "2026-11-19" },
  { id: 2, title: "Check logs", status: "progress", priority: "medium", assigned_to: 9, due_date: "2026-11-20" },
  { id: 3, title: "Archive evidence", status: "done", priority: "low", assigned_to: 8, due_date: "2026-11-18" }
];

test("My Work shows only tasks assigned to the current user", () => {
  assert.deepEqual(filterTasks(tasks, { scope: "mine", userId: 8 }).map(t => t.id), [1, 3]);
});
test("task search and status filters compose without changing the source array", () => {
  const original = [...tasks];
  assert.deepEqual(filterTasks(tasks, { query: "LOG", status: "progress" }).map(t => t.id), [2]);
  assert.deepEqual(tasks, original);
});
test("task metrics exclude completed tasks from overdue", () => {
  assert.deepEqual(taskMetrics(tasks, "2026-11-20"), { total: 3, open: 2, progress: 1, overdue: 1 });
  assert.equal(isOverdue(tasks[2], "2026-11-20"), false);
});
test("viewers can browse but do not see administrator authoring links", () => {
  const viewer = sectionsForRole("viewer");
  const admin = sectionsForRole("admin");
  assert.equal(viewer.some(group => group.items.some(x => x.id === "admin")), false);
  assert.equal(admin.some(group => group.items.some(x => x.id === "admin")), true);
});

test("general users see operate surfaces, not administrator configuration", () => {
  const memberIds = sectionsForRole("member").flatMap(group => group.items.map(item => item.id));
  assert.deepEqual(memberIds, ["home", "mine", "day", "tasks", "board", "calendar", "work-items", "team", "insights", "activity", "pages", "settings", "help", "processes", "forms"]);
  assert.equal(surfaceAllowed("member", "admin"), false);
  assert.equal(surfaceAllowed("viewer", "admin"), false);
  assert.equal(surfaceAllowed("owner", "admin"), true);
  assert.equal(surfaceAllowed("admin", "admin"), true);
  assert.equal(isAdministrator("member"), false);
  assert.equal(isAdministrator("owner"), true);
});

test("administrators have a separate configuration surface without hiding operational work", () => {
  const sections = sectionsForRole("admin");
  assert.deepEqual(sections[3].title, "CONFIGURE");
  assert.deepEqual(sections[3].items.map(item => item.id), ["admin"]);
  assert.ok(sections[0].items.some(item => item.id === "mine"));
  assert.ok(sections[2].items.some(item => item.id === "forms"));
});

test("process-linked tasks must never offer direct task completion", () => {
  const ordinary = { ...tasks[0], process: null };
  assert.equal(canCompleteTask(ordinary, "member", 8), true);
  assert.equal(canCompleteTask(ordinary, "member", 9), false);
  assert.equal(canCompleteTask(ordinary, "viewer", 8), false);
  assert.equal(canCompleteTask({ ...ordinary, process: { instance_id: 42 } }, "admin", 8), false);
  assert.equal(canCompleteTask(ordinary, "admin", 9), true);
});

test("only editable workspace roles can start published processes", () => {
  assert.equal(canStartProcess("viewer", { published_version: 1 }), false);
  assert.equal(canStartProcess("member", { published_version: 0 }), false);
  assert.equal(canStartProcess("member", { published_version: 2 }), true);
  assert.equal(canStartProcess("owner", { published_version: 2 }), true);
});

test('workspace switching never reveals records fetched for another workspace', () => {
 const data={tasks:[{id:1}],forms:[{id:2}],processes:[{id:3}]};
 assert.deepEqual(workspaceViewData(3,2,data),{tasks:[],forms:[],processes:[]});
 assert.equal(workspaceViewData(2,2,data),data);
});

test('Work Items remains accessible to members and viewers without granting admin authoring', () => {
 for(const role of ['member','viewer']) {
  const sections=sectionsForRole(role).flatMap(group=>group.items.map(item=>item.id));
  assert.ok(sections.includes('work-items'));
  assert.ok(!sections.includes('admin'));
 }
});

test('M3 work surfaces are available to members and read-only viewers', () => {
 const expected=['day','board','calendar','work-items'];
 for(const role of ['member','viewer']){
  const sections=sectionsForRole(role).flatMap(group=>group.items.map(item=>item.id));
  assert.ok(expected.every(id=>sections.includes(id)));
  assert.equal(sections.includes('admin'),false);
 }
});

test('M2 reporting navigation never includes removed billing and client screens',()=>{
 const labels=sectionsForRole('member').flatMap(group=>group.items.map(item=>item.id));
 assert.ok(labels.includes('insights'));
 assert.ok(labels.includes('activity'));
 assert.ok(!labels.includes('clients'));
 assert.ok(!labels.includes('invoices'));
});


test('P2 required screens appear for every role without exposing administration',()=>{
 for(const role of ['owner','admin','member','viewer']){
  const ids=sectionsForRole(role).flatMap(group=>group.items.map(item=>item.id));
  for(const id of ['pages','settings','help'])assert.ok(ids.includes(id),role+' missing '+id);
  assert.equal(ids.includes('admin'),role==='owner'||role==='admin');
 }
});
