import { Suspense, useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { Activity, ArrowLeftRight, ArrowUpRight, CheckCheck, ClipboardList, FileText, FolderKanban,
  LayoutDashboard, Menu, Users, Plus, RefreshCw, Search, Settings2, ShieldCheck, X, CalendarDays, Columns3, Clock3, Bell } from 'lucide-react';
import { canCompleteTask, filterTasks, isAdministrator, workspaceViewData, isOverdue, sectionsForRole, taskMetrics, taskStatusLabel } from './model.mjs';
import { Operations, ProcessStudio, WorkflowStudio, FormStudio, TeamStudio, WorkItems, TaskDetails, TaskBoard, MyDay,
  CalendarView, Insights, ActivityView, DataSetup, AdminIntegrations, CustomPages, WorkspaceSettings, HelpDocumentation,
  navPreloaders } from './lazyViews';
import { ModalShell } from './ModalShell';
import { ViewErrorBoundary } from './ViewErrorBoundary';
import { dateTodayLocal, newTaskPayload, taskUpdatePayload } from './taskWorkspaceModel.mjs';

type Account = { id:number; name:string; email:string };
type Workspace = { id:number; name:string; role:string };
type Session = { user:Account; csrf:string; workspaces:Workspace[] };
type Task = { id:number; title:string; description?:string; status:string; priority:string;
  assigned_to:number|null; assignee_name?:string; work_item_name?:string; work_item_id?:number|null;
  due_date?:string|null; process?:{instance_id:number;process_name?:string;version?:number}|null };
type AlertFeed = {items:AlertItem[];pending_count:number;total:number;has_more:boolean;next_offset:number};
type AlertItem = { id:number; title:string; message:string; severity:'critical'|'warning'|'info';
  entity_type:string; entity_id:number; workflow_id:number|null; created_at:string; read_at:string|null;
  acknowledged_at:string|null; resolved_at:string|null };
type Process = { id:number; name?:string; published_version:number; draft_revision:number;
  draft:{name:string;description:string;steps:{key:string;title:string;type:'task'|'form'|'approval'|'automation'}[]};
  definition?:{name:string;steps:{key:string;title:string;type:string;form_id?:number;required_fields?:string[]}[]} };
type Form = Parameters<typeof import('./Operations').Operations>[0]['forms'][number];
type Data = { tasks:Task[]; processes:Process[]; forms:Form[] };
type Section = 'home'|'mine'|'day'|'tasks'|'board'|'calendar'|'work-items'|'team'|'insights'|'activity'|'pages'|'settings'|'help'|'processes'|'forms'|'admin';

const emptyData:Data = { tasks:[], processes:[], forms:[] };
const icons = { home:LayoutDashboard, mine:ClipboardList, day:Clock3, tasks:FolderKanban,
  board:Columns3, calendar:CalendarDays, 'work-items':FolderKanban,team:Users, insights:LayoutDashboard, activity:Activity, pages:FileText, settings:Settings2, help:FileText,
  processes:ArrowLeftRight, forms:FileText, admin:Settings2 };

async function request<T>(url:string, csrf?:string, options:RequestInit = {}):Promise<T> {
  const method = options.method ?? 'GET';
  let response:Response;
  try {
    response = await fetch(url, { ...options, credentials:'same-origin',
      headers: { ...(options.body ? { 'Content-Type':'application/json' } : {}),
        ...(method !== 'GET' && csrf ? { 'X-CSRF-Token': csrf } : {}),
        ...options.headers } });
  } catch {
    throw new Error('Cannot reach the TaskAFDY Python server. Start it with py -3 launch.py.');
  }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.error || 'Request failed (' + response.status + ')');
  return payload as T;
}

function ShortDate({value}:{value?:string|null}) {
  if (!value) return <span className="quiet">No due date</span>;
  return <time dateTime={value}>{value}</time>;
}

function Status({value}:{value:string}) {
  const variant = value === 'done' ? 'success' : value === 'progress' ? 'info' : 'secondary';
  return <Badge variant={variant}>{taskStatusLabel(value)}</Badge>;
}

const ADMIN_TABS=[['processes','Process Studio'],['forms','Form governance'],
  ['workflows','Workflow configuration'],['team','Team and access'],['data','Data Setup'],['integrations','Integrations']] as const;
const preloadNav=(id:string)=>{for(const load of navPreloaders[id]||[])void load().catch(()=>undefined)};

export function App() {
  const [session,setSession] = useState<Session|null>(null);
  const [workspaceId,setWorkspaceId] = useState<number|null>(null);
  const [booting,setBooting] = useState(true);
  const [loginMode,setLoginMode] = useState<'login'|'register'>('login');
  const [nav,setNav] = useState<Section>('home');
  const [adminTab,setAdminTab] = useState<'processes'|'forms'|'workflows'|'team'|'data'|'integrations'>('processes');
  const [mobileNav,setMobileNav] = useState(false);
  const [error,setError] = useState('');
  const [notice,setNotice] = useState('');
  const [busy,setBusy] = useState(false);
  const [loading,setLoading] = useState(false);
  const [data,setData] = useState<Data>(emptyData);
  const [alerts,setAlerts] = useState<AlertItem[]>([]);
  const [pendingAlertCount,setPendingAlertCount] = useState(0);
  const [alertHasMore,setAlertHasMore] = useState(false);
  const [alertWorkspaceId,setAlertWorkspaceId] = useState<number|null>(null);
  const [showAlerts,setShowAlerts] = useState(false);
  const [dataWorkspaceId,setDataWorkspaceId] = useState<number|null>(null);
  const refreshGeneration=useRef(0);
  const alertReadGeneration=useRef(0);
  const activeWorkspace=useRef<number|null>(null);
  const activeSession=useRef<string|null>(null);
  activeWorkspace.current=workspaceId;
  activeSession.current=session?.csrf??null;
  const [query,setQuery] = useState('');
  const [status,setStatus] = useState('all');
  const [newTask,setNewTask] = useState(false);
  const [selectedTaskId,setSelectedTaskId] = useState<number|null>(null);
  const [taskTitle,setTaskTitle] = useState('');
  const [taskPriority,setTaskPriority] = useState('medium');
  const [newTaskDescription,setNewTaskDescription] = useState('');
  const [newTaskDueDate,setNewTaskDueDate] = useState('');
  const [newTaskWorkItemId,setNewTaskWorkItemId] = useState<number|null>(null);
  const [newTaskAssignee,setNewTaskAssignee] = useState('');
  const [taskMembers,setTaskMembers] = useState<{id:number;name:string}[]>([]);

  useEffect(() => {
    let live=true;
    request<Session>('/api/me').then(result=>{
      if (!live) return;
      setSession(result);
      setWorkspaceId(result.workspaces[0]?.id ?? null);
    }).catch((cause:Error) => {
      if (live && !cause.message.includes('401') && !cause.message.includes('sign in')) {
        // Anonymous sessions return 401. Registration remains available.
      }
    }).finally(()=>{if(live)setBooting(false)});
    return ()=>{live=false};
  },[]);

  const currentWorkspace = session?.workspaces.find(item=>item.id===workspaceId);
  const readonly = currentWorkspace?.role === 'viewer';
  const admin = isAdministrator(currentWorkspace?.role);

  const refresh = useCallback(async (wid:number,csrf:string) => {
    const generation=++refreshGeneration.current;
    const alertGeneration=++alertReadGeneration.current;
    setLoading(true);
    try {
      const base='/api/w/'+wid;
      const [tasks,processes,forms,notifications] = await Promise.all([
        request<Task[]>(base+'/tasks',csrf),
        request<Process[]>(base+'/process-definitions',csrf),
        request<Form[]>(base+'/forms',csrf),
        request<AlertFeed>(base+'/alerts',csrf),
      ]);
      if(generation!==refreshGeneration.current)return;
      setData({tasks,processes,forms});
      if(alertGeneration===alertReadGeneration.current){
        setAlerts(notifications.items);setPendingAlertCount(notifications.pending_count);
        setAlertHasMore(notifications.has_more);setAlertWorkspaceId(wid);
      }
      setDataWorkspaceId(wid);
      setError('');
    } catch(cause) {
      if(generation===refreshGeneration.current)setError((cause as Error).message);
    } finally {
      if(generation===refreshGeneration.current)setLoading(false);
    }
  },[]);

  useEffect(() => {
    if (workspaceId != null && session) void refresh(workspaceId,session.csrf);
  },[workspaceId,session,refresh]);

  useEffect(() => {
    if(workspaceId==null||!session)return;
    let active=true;
    const wid=workspaceId,csrf=session.csrf;
    const poll=()=>{
      const epoch=++alertReadGeneration.current;
      return request<AlertFeed>('/api/w/'+wid+'/alerts',csrf)
        .then(feed=>{
          if(active&&epoch===alertReadGeneration.current
             &&activeWorkspace.current===wid&&activeSession.current===csrf){
            setAlerts(feed.items);setPendingAlertCount(feed.pending_count);
            setAlertHasMore(feed.has_more);setAlertWorkspaceId(wid);
          }
        }).catch(()=>{ /* Keep last known inbox during transient connection loss. */ });
    };
    const timer=window.setInterval(()=>{void poll()},30000);
    return ()=>{active=false;window.clearInterval(timer);++alertReadGeneration.current};
  },[workspaceId,session]);


  useEffect(() => {
    if (!newTask || workspaceId==null || !session) return;
    let live=true;
    setNewTaskAssignee(String(session.user.id));
    request<{id:number;name:string}[]>('/api/w/'+workspaceId+'/members',session.csrf)
      .then(list=>{if(live)setTaskMembers(list)}).catch(()=>{if(live)setTaskMembers([])});
    return ()=>{live=false};
  },[newTask,workspaceId,session]);

  useEffect(() => {
    if (!session) return;
    const idle=(window as unknown as {requestIdleCallback?:(cb:()=>void)=>number}).requestIdleCallback;
    const handle=idle?idle(()=>preloadNav('tasks')):window.setTimeout(()=>preloadNav('tasks'),1500);
    return ()=>{if(!idle)window.clearTimeout(handle)};
  },[session]);

  const scopedData=workspaceViewData(workspaceId,dataWorkspaceId,data) as Data;
  const scopedAlerts=alertWorkspaceId===workspaceId?alerts:[];
  const openAlertCount=alertWorkspaceId===workspaceId?pendingAlertCount:0;
  async function loadMoreAlerts(){
    if(workspaceId==null||!session||!alertHasMore)return;
    const wid=workspaceId,csrf=session.csrf;
    const epoch=++alertReadGeneration.current;
    try{
      const feed=await request<AlertFeed>('/api/w/'+wid+'/alerts?offset='+alerts.length,csrf);
      if(epoch!==alertReadGeneration.current||activeWorkspace.current!==wid
          ||activeSession.current!==csrf)return;
      setAlerts(old=>[...old,...feed.items.filter(item=>!old.some(x=>x.id===item.id))]);
      setPendingAlertCount(feed.pending_count);
      setAlertHasMore(feed.has_more);
    }catch(cause){
      if(activeWorkspace.current===wid)setError((cause as Error).message);
    }
  }
  async function transitionAlert(id:number,state:'read'|'acknowledged'|'resolved'){
    if(workspaceId==null||!session)return;
    const wid=workspaceId,csrf=session.csrf;
    ++alertReadGeneration.current; // invalidate reads started before the mutation
    try {
      await request('/api/w/'+wid+'/alerts/'+id,csrf,
        {method:'PATCH',body:JSON.stringify({state})});
      if(activeWorkspace.current===wid&&activeSession.current===csrf)
        await refresh(wid,csrf);
    }catch(cause){
      if(activeWorkspace.current===wid&&activeSession.current===csrf)
        setError((cause as Error).message);
    }
  }
  const today = dateTodayLocal();
  const mine = useMemo(() => filterTasks(scopedData.tasks,{scope:'mine',userId:session?.user.id}),[scopedData.tasks,session?.user.id]);
  const visible = useMemo(() => filterTasks(scopedData.tasks,{
    scope:nav==='mine' ? 'mine' : 'all',userId:session?.user.id,query,status
  }),[scopedData.tasks,session?.user.id,nav,query,status]);
  const metrics = taskMetrics(scopedData.tasks,today);
  const selectedTask=scopedData.tasks.find(task=>task.id===selectedTaskId);
  const groups = sectionsForRole(currentWorkspace?.role);
  const navigation = (id:Section) => {if(id==='admin'&&!admin)return;
    setNav(id);setMobileNav(false);setQuery('');setStatus('all');setNotice('')};

  async function createWorkspace(name:string) {
    if(!session)throw new Error('Sign in to create a workspace.');
    const created=await request<Workspace>('/api/workspaces',session.csrf,{
      method:'POST',body:JSON.stringify({name})
    });
    setSession(previous=>previous?{...previous,workspaces:[...previous.workspaces,created]}:previous);
    setWorkspaceId(created.id);
    setNav('home');
    setNotice('Workspace created.');
  }

  async function login(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');setBusy(true);
    const values=Object.fromEntries(new FormData(event.currentTarget));
    try {
      const logged=await request<Session>('/api/auth/'+(loginMode==='login'?'login':'register'),undefined,{
        method:'POST',body:JSON.stringify(values)
      });
      setSession(logged);setWorkspaceId(logged.workspaces[0]?.id??null);setNav('home');
    }catch(cause){setError((cause as Error).message)}
    finally{setBusy(false)}
  }

  async function createTask(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session || workspaceId==null || readonly || !taskTitle.trim()) return;
    setBusy(true);setError('');
    try {
      await request('/api/w/'+workspaceId+'/tasks',session.csrf,{
        method:'POST',body:JSON.stringify(newTaskPayload({title:taskTitle,description:newTaskDescription,
          priority:taskPriority,workItemId:newTaskWorkItemId,dueDate:newTaskDueDate},newTaskAssignee))
      });
      setTaskTitle('');setNewTaskDescription('');setNewTaskDueDate('');setNewTaskWorkItemId(null);
      setNewTask(false);setNotice(newTaskAssignee===String(session.user.id)?'Task created and assigned to you.':newTaskAssignee===''?'Task created and left unassigned.':'Task created and assigned.');setNewTaskAssignee(String(session.user.id));
      await refresh(workspaceId,session.csrf);
    }catch(cause){setError((cause as Error).message)}
    finally{setBusy(false)}
  }

  async function complete(task:Task) {
    if (!session || readonly || workspaceId==null || !canCompleteTask(task,currentWorkspace?.role,session.user.id)) return;
    setBusy(true);setError('');
    try {
      const actual=await request<Task>('/api/tasks/'+task.id,session.csrf);
      if(actual.process){setNav('processes');throw new Error('This task belongs to a process. Complete it using the process step controls.');}
      await request('/api/tasks/'+task.id,session.csrf,{
        method:'PATCH',body:JSON.stringify(taskUpdatePayload(actual,{status:'done'}))
      });
      setNotice('Task marked as done.');
      await refresh(workspaceId,session.csrf);
    }catch(cause){setError((cause as Error).message)}
    finally{setBusy(false)}
  }

  async function logout() {
    if (!session || busy) return;
    setBusy(true);setError('');
    try {
      await request('/api/auth/logout',session.csrf,{method:'POST'});
      refreshGeneration.current++;
      setSession(null);setWorkspaceId(null);setData(emptyData);setDataWorkspaceId(null);
      setAlerts([]);setAlertWorkspaceId(null);setPendingAlertCount(0);
      setAlertHasMore(false);++alertReadGeneration.current;setShowAlerts(false);
      setSelectedTaskId(null);setNav('home');setNotice('');
    } catch {
      // Do not present an unauthenticated screen until server revocation is confirmed.
      // A request that fails in flight can leave the HttpOnly cookie and server
      // session valid; the user must see this warning and can retry.
      setError('Sign-out was not confirmed. Your session may still be active; retry sign-out.');
    } finally {setBusy(false)}
  }

  if (booting) return <div className="wind-loading">Opening TaskAFDY…</div>;

  if (!session) return <main className="wind-auth">
    <div className="wind-auth-mark"><ShieldCheck size={25}/> TaskAFDY <span>STUDIO</span></div>
    <Card className="wind-auth-card">
      <p className="overline">YOUR LOCAL WORKSPACE</p>
      <h1>{loginMode==='login'?'Sign in':'Create an account'}</h1>
      <p className="quiet">Your records remain on your computer. Use your existing TaskAFDY credentials.</p>
      <form onSubmit={login} className="wind-form">
        {loginMode==='register' && <label>Full name<Input name="name" required autoComplete="name"/></label>}
        <label>Email<Input name="email" type="email" required autoComplete="username"/></label>
        <label>Password<Input name="password" type="password" minLength={8} required
          autoComplete={loginMode==='register'?'new-password':'current-password'}/></label>
        {error && <p className="wind-error" role="alert">{error}</p>}
        <Button type="submit" disabled={busy}>{busy?'Working…':loginMode==='login'?'Sign in':'Create account'}</Button>
      </form>
      <button className="text-link" type="button" onClick={()=>{setLoginMode(loginMode==='login'?'register':'login');setError('')}}>
        {loginMode==='login'?'New here? Create an account':'Have an account? Sign in'}
      </button>
    </Card>
  </main>;

  const title={home:'Overview',mine:'My Work',day:'My Day',tasks:'All Tasks',
    board:'Task Board',calendar:'Calendar','work-items':'Work Items',team:'Team',insights:'Insights',activity:'Activity',pages:'Custom Pages',settings:'Settings',help:'Help & Documentation',
    processes:'Processes',forms:'Forms',admin:'Administration'}[nav];

  return <div className="wind-app">
    <aside className={'wind-sidebar '+(mobileNav?'open':'')} aria-label="Workspace sidebar">
      <div className="wind-brand"><span className="wind-logo">T</span><div><strong>TaskAFDY</strong><small>STUDIO · WIND PILOT</small></div>
        <button type="button" className="wind-close" onClick={()=>setMobileNav(false)} aria-label="Close menu"><X size={18}/></button>
      </div>
      <nav className="wind-nav-scroll" aria-label="Main navigation">
        {groups.map(group=><div className="wind-nav-group" key={group.title}>
          <div className="wind-nav-label">{group.title}</div>
          {group.items.map(item=>{
            const id=item.id as Section, Icon=icons[id];
            return <button key={id} type="button" data-nav={id} className={'wind-nav-item '+(nav===id?'active':'')}
              aria-current={nav===id?'page':undefined} onClick={()=>navigation(id)}
              onMouseEnter={()=>preloadNav(id)} onFocus={()=>preloadNav(id)}>
              <Icon size={17} strokeWidth={1.8}/>{item.label}
            </button>;
          })}
        </div>)}
      </nav>
      <div className="wind-sidebar-footer"><div className="wind-avatar">{session.user.name.slice(0,1).toUpperCase()}</div>
        <div className="wind-user"><strong>{session.user.name}</strong><small>{currentWorkspace?.role||'Member'}</small></div>
        <button className="wind-signout" onClick={logout} type="button">Sign out</button>
      </div>
    </aside>
    {mobileNav && <div className="wind-scrim" onClick={()=>setMobileNav(false)}/>}
    <div className="wind-content">
      <header className="wind-topbar">
        <button className="wind-menu" type="button" onClick={()=>setMobileNav(true)} aria-label="Open navigation"><Menu size={20}/></button>
        <div className="wind-breadcrumb">Workspace <span>/</span> <strong>{title}</strong></div>
        <div className="wind-top-actions">
          <label className="workspace-switch"><span className="sr-only">Workspace</span>
            <select value={workspaceId??''} onChange={e=>{setWorkspaceId(Number(e.target.value));setSelectedTaskId(null);setShowAlerts(false);setNav('home');setError('');setNotice('')}}>
              {session.workspaces.map(w=><option value={w.id} key={w.id}>{w.name}</option>)}
            </select></label>
          <Button size="xs" variant="outline" aria-expanded={showAlerts} aria-controls="apollo-alert-center"
            aria-label={'Alerts ('+openAlertCount+')'}
            onClick={()=>setShowAlerts(value=>!value)} title="Open alert center">
            <Bell size={15}/><span className="hide-mobile">Alerts</span><span aria-hidden="true">({openAlertCount})</span>
          </Button>
          <Button size="xs" variant="outline" title="Refresh data" onClick={()=>workspaceId!=null&&refresh(workspaceId,session.csrf)}>
            <RefreshCw size={15}/><span className="hide-mobile">Refresh</span>
          </Button>
        </div>
      </header>
      <main className="wind-main">
        <ViewErrorBoundary resetKey={nav+"-"+String(workspaceId)}>
        <Suspense fallback={<p role="status" className="quiet">Loading view…</p>}>
        <div className="wind-page-head">
          <div><p className="overline">OPERATIONS WORKSPACE</p><h1>{title}</h1>
            <p className="wind-desc">{nav==='home'?'Your next actions, without the clutter.':
              nav==='mine'?'Tasks assigned to you.':
              nav==='day'?'Prioritize overdue and upcoming assigned work.':
              nav==='board'?'Track task status across a responsive board.':
              nav==='calendar'?'Events and due dates in one schedule.':
              nav==='tasks'?'Find, prioritize and complete work.':
              nav==='work-items'?'Manage outcomes and linked tasks.':
              nav==='team'?'See who has access to this workspace.':
              nav==='insights'?'Explore task distribution and workspace health.':
              nav==='activity'?'Review the latest events in this workspace.':
              nav==='pages'?'Read and update pages shared with your role.':
              nav==='settings'?'Account and workspace information.':
              nav==='help'?'Learn how TaskAFDY workflows operate.':
              nav==='processes'?'Published processes and active definitions.':
              nav==='forms'?'Published forms and drafts in this workspace.':'Configure the existing TaskAFDY system.'}</p>
          </div>
          {['home','mine','day','tasks','board'].includes(nav) && !readonly &&
            <Button size="sm" onClick={()=>setNewTask(true)}><Plus size={15}/> New task</Button>}
        </div>

        {error && <div className="wind-error" role="alert">{error}<button onClick={()=>setError('')} aria-label="Dismiss error"><X size={14}/></button></div>}
        {notice && <div className="wind-notice" role="status">{notice}<button onClick={()=>setNotice('')} aria-label="Dismiss notice"><X size={14}/></button></div>}
        {loading && <p className="wind-loading-row"><RefreshCw size={14}/> Updating workspace…</p>}
        {showAlerts&&<Card className="wind-surface" id="apollo-alert-center" data-surface="alert-center">
          <div className="wind-section-head"><div><h2>Alert Center</h2>
            <p>{openAlertCount} unacknowledged · {scopedAlerts.length} recent alerts</p></div>
            <Button size="xs" variant="ghost" onClick={()=>setShowAlerts(false)}>Close alerts</Button>
          </div>
          {scopedAlerts.length===0&&<p className="quiet">No alerts for you in this workspace.</p>}
          {scopedAlerts.map(item=><div className="wind-mini-task" key={item.id}>
            <div><strong>{item.severity.toUpperCase()}: {item.title}</strong>
              <p>{item.message}</p>
              <small>{item.created_at} · {item.resolved_at?'Resolved':item.acknowledged_at?'Acknowledged':'Requires attention'}</small>
            </div>
            {item.entity_type==='tasks'&&scopedData.tasks.some(t=>t.id===item.entity_id)&&
              <Button size="xs" variant="ghost" onClick={()=>{
                setSelectedTaskId(item.entity_id);
                void transitionAlert(item.id,'read');
              }}>Open task</Button>}
            {item.workflow_id!=null&&admin&&
              <Button size="xs" variant="ghost" onClick={()=>{
                setAdminTab('workflows');navigation('admin');
              }}>Workflow diagnostics</Button>}
            {!item.acknowledged_at&&!item.resolved_at&&
              <Button size="xs" variant="outline" onClick={()=>void transitionAlert(item.id,'acknowledged')}>Acknowledge</Button>}
            {!item.resolved_at&&<Button size="xs" variant="outline"
              onClick={()=>void transitionAlert(item.id,'resolved')}>Resolve</Button>}
          </div>)}
          {alertHasMore&&<Button size="sm" variant="outline"
            onClick={()=>void loadMoreAlerts()}>Load more alerts</Button>}
        </Card>}

        {nav==='home' && <>
          <section className="wind-metrics" aria-label="Task summary">
            {[[String(metrics.open),'Open tasks'],[String(mine.filter(t=>t.status!=='done').length),'Assigned to me'],
              [String(metrics.progress),'In progress'],[String(metrics.overdue),'Overdue']].map(([value,label])=>
              <Card className="wind-metric" key={label}><strong>{value}</strong><span>{label}</span></Card>)}
          </section>
          <section className="wind-landing-grid">
            <Card className="wind-surface"><div className="wind-section-head">
              <div><h2>My next tasks</h2><p>Start with what's assigned to you</p></div>
              <Button size="xs" variant="ghost" onClick={()=>navigation('mine')}>View all <ArrowUpRight size={15}/></Button>
            </div>
              {mine.filter(t=>t.status!=='done').slice(0,6).length?
                mine.filter(t=>t.status!=='done').slice(0,6).map(t=><div className="wind-mini-task" key={t.id}>
                  <span className="wind-task-dot"/><div><strong>{t.title}</strong><small>{t.work_item_name||'General task'}</small></div>
                  <Status value={t.status}/></div>) :
                <div className="wind-empty"><CheckCheck size={24}/><strong>Nothing waiting for you</strong><span>Create a task or open All Tasks.</span></div>}
            </Card>
            <Card className="wind-surface wind-start">
              <h2>Where to go</h2>
              <button type="button" onClick={()=>navigation('tasks')}><ClipboardList size={18}/><div><strong>Manage tasks</strong><span>Create, assign and track work</span></div><ArrowUpRight size={15}/></button>
              <button type="button" onClick={()=>navigation('processes')}><ArrowLeftRight size={18}/><div><strong>Run a process</strong><span>View published process definitions</span></div><ArrowUpRight size={15}/></button>
              <button type="button" onClick={()=>navigation('forms')}><FileText size={18}/><div><strong>Use a form</strong><span>Find an existing form or draft</span></div><ArrowUpRight size={15}/></button>
            </Card>
          </section>
        </>}

        {(nav==='mine'||nav==='tasks') && <Card className="wind-surface">
          <div className="wind-list-header">
            <div><h2>{nav==='mine'?'Assigned tasks':'Task register'}</h2><p>{visible.length} results</p></div>
            <div className="wind-filters">
              <div className="wind-search"><Search size={15}/><Input size="xs" value={query}
                onChange={e=>setQuery(e.target.value)} placeholder="Find task…" aria-label="Search tasks"/></div>
              <select value={status} onChange={e=>setStatus(e.target.value)} aria-label="Filter by status">
                <option value="all">All statuses</option><option value="backlog">Backlog</option>
                <option value="todo">To do</option><option value="progress">In progress</option><option value="done">Done</option>
              </select>
            </div>
          </div>
          {visible.length ? <div className="wind-table-scroller"><table className="wind-table">
            <thead><tr><th>Task</th><th>Status</th><th>Priority</th><th>Assigned to</th><th>Due</th><th className="wind-last">Action</th></tr></thead>
            <tbody>{visible.map(t=><tr key={t.id}>
              <td><strong>{t.title}</strong><small>{t.work_item_name||'General task'}</small></td>
              <td><Status value={t.status}/></td><td><span className={'wind-priority '+t.priority}>{t.priority}</span></td>
              <td>{t.assignee_name||'Unassigned'}</td>
              <td className={isOverdue(t,today)?'wind-due-late':''}><ShortDate value={t.due_date}/></td>
              <td className="wind-last"><div className="wind-actions">
                <Button size="xs" variant="outline" onClick={()=>setSelectedTaskId(t.id)}>Details</Button>
                {t.process?
                 <Button size="xs" variant="outline" onClick={()=>navigation('processes')}>View process</Button>:
                 canCompleteTask(t,currentWorkspace?.role,session.user.id)?
                 <Button size="xs" variant="outline" disabled={busy} onClick={()=>complete(t)}>Mark done</Button>:null}
              </div></td>
            </tr>)}</tbody></table></div> : <div className="wind-empty">
              <ClipboardList size={24}/><strong>No matching tasks</strong><span>Try another filter or create a task.</span>
            </div>}
        </Card>}

        {nav==='day'&&<MyDay tasks={scopedData.tasks} userId={session.user.id} today={today}
          onOpen={task=>setSelectedTaskId(task.id)} onShowCalendar={()=>navigation('calendar')}/>}
        {nav==='board'&&workspaceId!=null&&<TaskBoard key={workspaceId} csrf={session.csrf}
          role={currentWorkspace?.role||'viewer'} tasks={scopedData.tasks}
          onOpen={task=>setSelectedTaskId(task.id)} onChanged={()=>refresh(workspaceId,session.csrf)}
          onError={setError} onNotice={setNotice}/>}
        {nav==='calendar'&&workspaceId!=null&&<CalendarView key={workspaceId} wid={workspaceId}
          csrf={session.csrf} role={currentWorkspace?.role||'viewer'} tasks={scopedData.tasks}
          onOpenTask={task=>setSelectedTaskId(task.id)} onError={setError} onNotice={setNotice}/>}
        {nav==='work-items'&&workspaceId!=null&&<WorkItems key={'work-items-'+workspaceId} wid={workspaceId} csrf={session.csrf}
          role={currentWorkspace?.role||'viewer'} tasks={scopedData.tasks}
          onChanged={()=>refresh(workspaceId,session.csrf)}
          onOpenTask={task=>setSelectedTaskId(task.id)}
          onNewTask={workItemId=>{setNewTaskWorkItemId(workItemId);setNewTask(true)}}
          onError={setError} onNotice={setNotice}/>}
        {nav==='team'&&workspaceId!=null&&<TeamStudio key={'team-'+workspaceId} wid={workspaceId} csrf={session.csrf}
          role={currentWorkspace?.role||'viewer'} userId={session.user.id} onError={setError} onNotice={setNotice}/>}
        {nav==='insights'&&workspaceId!=null&&<Insights key={'insights-'+workspaceId} wid={workspaceId}
          csrf={session.csrf} tasks={scopedData.tasks} today={today} onError={setError}/>}
        {nav==='activity'&&workspaceId!=null&&<ActivityView key={'activity-'+workspaceId} wid={workspaceId}
          csrf={session.csrf} onError={setError}/>}
        {nav==='pages'&&workspaceId!=null&&<CustomPages key={'pages-'+workspaceId}
          wid={workspaceId} csrf={session.csrf} role={currentWorkspace?.role||'viewer'}
          onError={setError} onNotice={setNotice}/>}
        {nav==='settings'&&workspaceId!=null&&<WorkspaceSettings key={"workspace-settings-"+workspaceId} name={session.user.name} email={session.user.email}
          workspace={currentWorkspace?.name||'Workspace'} role={currentWorkspace?.role||'viewer'}
          wid={workspaceId} onOpenAdmin={()=>navigation('admin')} onCreateWorkspace={createWorkspace}/>}
        {nav==='help'&&<HelpDocumentation/>}
        {nav==='processes'&&workspaceId!=null&&<Operations key={"processes-"+workspaceId} mode="processes" wid={workspaceId} csrf={session.csrf}
          role={currentWorkspace?.role||'viewer'} userId={session.user.id} definitions={scopedData.processes}
          forms={scopedData.forms} onChanged={()=>refresh(workspaceId,session.csrf)}
          onError={setError} onNotice={setNotice}/>}
        {nav==='forms'&&workspaceId!=null&&<Operations key={"forms-"+workspaceId} mode="forms" wid={workspaceId} csrf={session.csrf}
          role={currentWorkspace?.role||'viewer'} userId={session.user.id} definitions={scopedData.processes}
          forms={scopedData.forms} onChanged={()=>refresh(workspaceId,session.csrf)}
          onError={setError} onNotice={setNotice}/>}
        {nav==='admin'&&admin&&workspaceId!=null&&<div className="wind-admin-workspace" data-surface="admin-configure">
          <div className="wind-admin-tabs" role="tablist" aria-label="Administrator tools">
            {ADMIN_TABS.map(([id,label])=>
              <Button key={id} role="tab" aria-selected={adminTab===id}
                variant={adminTab===id?'default':'outline'} size="sm" onClick={()=>setAdminTab(id)}>{label}</Button>)}
          </div>
          {adminTab==='processes'&&<ProcessStudio key={"process-studio-"+workspaceId} wid={workspaceId} csrf={session.csrf} role={currentWorkspace?.role||'viewer'}
            definitions={scopedData.processes} forms={scopedData.forms}
            onChanged={()=>refresh(workspaceId,session.csrf)} onError={setError} onNotice={setNotice}/>}
          {adminTab==='forms'&&<FormStudio key={"form-studio-"+workspaceId} wid={workspaceId} csrf={session.csrf} role={currentWorkspace?.role||'viewer'}
            forms={scopedData.forms} onChanged={()=>refresh(workspaceId,session.csrf)}
            onError={setError} onNotice={setNotice}/>}
          {adminTab==='workflows'&&<WorkflowStudio key={"workflow-studio-"+workspaceId} wid={workspaceId} csrf={session.csrf} role={currentWorkspace?.role||'viewer'} forms={scopedData.forms} onError={setError} onNotice={setNotice}/>} 
          {adminTab==='team'&&<TeamStudio key={"team-studio-"+workspaceId} wid={workspaceId} csrf={session.csrf} role={currentWorkspace?.role||'viewer'} userId={session.user.id} onError={setError} onNotice={setNotice}/>}
          {adminTab==='integrations'&&<AdminIntegrations key={'integrations-'+workspaceId}
            wid={workspaceId} csrf={session.csrf} role={currentWorkspace?.role||'viewer'} onError={setError}/>}
          {adminTab==='data'&&<DataSetup key={'data-'+workspaceId} wid={workspaceId} csrf={session.csrf}
            role={currentWorkspace?.role||'viewer'} onError={setError} onNotice={setNotice}/>}
        </div>}
        </Suspense>
        </ViewErrorBoundary>
        <footer className="wind-foot">Apollo Core + Wind staging · Existing TaskAFDY Python/SQLite backend · No production changes</footer>
      </main>
    </div>
    <ViewErrorBoundary resetKey={String(selectedTaskId)}><Suspense fallback={null}>{selectedTask&&workspaceId!=null&&<TaskDetails key={workspaceId+'-'+selectedTask.id}
      wid={workspaceId} csrf={session.csrf} role={currentWorkspace?.role||'viewer'}
      userId={session.user.id} task={selectedTask} onClose={()=>setSelectedTaskId(null)}
      onOpenProcess={()=>{setSelectedTaskId(null);navigation('processes')}}
      onChanged={()=>refresh(workspaceId,session.csrf)} onError={setError} onNotice={setNotice}/>}</Suspense></ViewErrorBoundary>
    {newTask && <ModalShell onClose={()=>setNewTask(false)}>
      <Card className="wind-modal" role="dialog" aria-modal="true" aria-labelledby="create-task-title">
        <div className="wind-modal-head"><h2 id="create-task-title">New task</h2>
          <button type="button" aria-label="Close dialog" onClick={()=>setNewTask(false)}><X size={18}/></button></div>
        <form onSubmit={createTask} className="wind-form">
          <label>Task title<Input data-initial-focus required maxLength={180} value={taskTitle}
            onChange={e=>setTaskTitle(e.target.value)} placeholder="What needs to be done?"/></label>
          <label>Description<textarea maxLength={5000} value={newTaskDescription}
            onChange={e=>setNewTaskDescription(e.target.value)} placeholder="Context and deliverables"/></label>
          <label>Due date<Input type="date" value={newTaskDueDate}
            onChange={e=>setNewTaskDueDate(e.target.value)}/></label>
          <label>Priority<select value={taskPriority} onChange={e=>setTaskPriority(e.target.value)}>
            <option value="low">Low</option><option value="medium">Medium</option>
            <option value="high">High</option><option value="urgent">Urgent</option></select></label>
          <label>Assignee<select value={newTaskAssignee} onChange={e=>setNewTaskAssignee(e.target.value)}>
            <option value="">Unassigned</option>
            <option value={String(session.user.id)}>{session.user.name} (you)</option>
            {taskMembers.filter(m=>m.id!==session.user.id).map(m=><option key={m.id} value={String(m.id)}>{m.name}</option>)}
          </select></label>
          <p className="quiet">{newTaskWorkItemId!=null?
            'Linked to work item #'+newTaskWorkItemId+'. ':''}Use Task Details to update the status, linked work item, and checklist.</p>
          <div className="wind-modal-actions"><Button type="button" variant="outline" onClick={()=>setNewTask(false)}>Cancel</Button>
            <Button type="submit" disabled={!taskTitle.trim()||busy}>{busy?'Creating…':'Create task'}</Button></div>
        </form>
      </Card>
    </ModalShell>}
  </div>;
}