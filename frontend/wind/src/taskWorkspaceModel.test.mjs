import test from 'node:test';
import assert from 'node:assert/strict';
import { newTaskPayload,canEditTask, taskUpdatePayload, taskBoardColumns, myDayBuckets,
 monthDates, agendaForDate, validEventWindow, dateTodayLocal} from './taskWorkspaceModel.mjs';

const task={id:3,title:'Verify meters',description:'Site B',status:'todo',
 priority:'medium',work_item_id:2,assigned_to:8,due_date:'2026-11-20',process:null};
test('edits preserve all backend-required task fields and accept controlled changes',()=>{
 assert.deepEqual(taskUpdatePayload(task,{status:'progress',due_date:null}),{
  title:'Verify meters',description:'Site B',status:'progress',priority:'medium',
  work_item_id:2,assigned_to:8,due_date:null
 });
});
test('process-bound tasks and viewers never expose direct task editing or board transitions',()=>{
 assert.equal(canEditTask(task,'viewer'),false);
 assert.equal(canEditTask(task,'member'),true);
 assert.equal(canEditTask({...task,process:{instance_id:4}},'admin'),false);
 assert.equal(canEditTask(task,undefined),false);
});
test('board groups the four supported statuses, keeping every task in one column',()=>{
 const columns=taskBoardColumns([task,{...task,id:4,status:'done'},{...task,id:5,status:'backlog'}]);
 assert.deepEqual(columns.map(x=>[x.status,x.tasks.map(y=>y.id)]),
  [['backlog',[5]],['todo',[3]],['progress',[]],['done',[4]]]);
});
test('My Day buckets overdue, today, coming week, and later without completed tasks',()=>{
 const tasks=[
  {...task,id:1,due_date:'2026-11-19'},
  {...task,id:2,due_date:'2026-11-20'},
  {...task,id:3,due_date:'2026-11-23'},
  {...task,id:4,due_date:'2026-12-02'},
  {...task,id:5,due_date:'2026-11-18',status:'done'},
  {...task,id:6,due_date:null}
 ];
 const buckets=myDayBuckets(tasks,'2026-11-20');
 assert.deepEqual(buckets.map(x=>[x.id,x.tasks.map(y=>y.id)]),
 [['overdue',[1]],['today',[2]],['week',[3]],['later',[4]],['unscheduled',[6]]]);
});
test('calendar produces ISO-date cells that do not move across time zones',()=>{
 const month=monthDates('2026-11');
 assert.equal(month[0].date,'2026-10-26');
 assert.equal(month.find(x=>x.date==='2026-11-20').inMonth,true);
 assert.equal(month.length%7,0);
 assert.ok(month.length>=35);
});
test('calendar agenda includes overlapping events and scheduled tasks only for the chosen date',()=>{
 const events=[
  {id:1,title:'Training',start_at:'2026-11-20T09:00',end_at:'2026-11-20T10:00'},
  {id:2,title:'Overnight',start_at:'2026-11-19T22:00',end_at:'2026-11-20T02:00'},
  {id:3,title:'Later',start_at:'2026-11-21T09:00',end_at:'2026-11-21T11:00'}
 ];
 const agenda=agendaForDate([task,{...task,id:8,due_date:'2026-11-21'}],events,'2026-11-20');
 assert.deepEqual(agenda.events.map(x=>x.id),[2,1]);
 assert.deepEqual(agenda.tasks.map(x=>x.id),[3]);
});
test('calendar event validation accepts ordered local timestamps only',()=>{
 assert.equal(validEventWindow('2026-11-20T09:00','2026-11-20T10:00'),true);
 assert.equal(validEventWindow('2026-11-20T10:00','2026-11-20T10:00'),false);
 assert.equal(validEventWindow('2026-11-20T10:00','2026-11-19T09:00'),false);
 assert.equal(validEventWindow('invalid','2026-11-20T12:00'),false);
});
test('today date formatting uses local date parts',()=>{
 assert.equal(dateTodayLocal(new Date(2026,10,20,23,45)),'2026-11-20');
});

test('newTaskPayload supports unassigned, self and other-member assignment', () => {
  const form = { title: ' Plan ', description: 'd', priority: 'high', workItemId: 4, dueDate: '2027-01-02' };
  assert.equal(newTaskPayload(form, '').assigned_to, null);
  assert.equal(newTaskPayload(form, '7').assigned_to, 7);
  assert.equal(newTaskPayload(form, undefined).assigned_to, null);
  assert.deepEqual(newTaskPayload({ title: 'x' }, '3'),
    { title: 'x', description: '', priority: 'medium', status: 'todo', assigned_to: 3, work_item_id: null, due_date: null });
  assert.equal(newTaskPayload(form, '7').title, 'Plan');
});

test('valid dates on the 30th and 31st are accepted while impossible dates are rejected',()=>{
 assert.equal(validEventWindow('2026-11-30T09:00','2026-11-30T10:00'),true);
 assert.equal(validEventWindow('2026-12-31T09:00','2026-12-31T10:00'),true);
 assert.equal(validEventWindow('2026-11-31T09:00','2026-11-31T10:00'),false);
});
