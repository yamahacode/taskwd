/* TaskAFDY — 100% local front-end. No external assets or SDKs. */
"use strict";
const S = {
  user:null, csrf:null, workspaces:[], wid:null, view:"overview", activeWorkItemId:null,
  mode:"list", mobileBoardLane:"todo", myTaskScope:"mine", myDayScope:"mine", search:"", workItemSearch:"", filter:"all", month:new Date(new Date().getFullYear(),new Date().getMonth(),1),
  data:{summary:{},tasks:[],workItems:[],clients:[],invoices:[],events:[],members:[],activity:[],workflows:[],workflowRuns:[],forms:[],formSubmissions:[],myFormSubmissions:[],processDefinitions:[],processInstances:[]},
  workflowSelected:null,workflowDraft:null,workflowPreview:null,workflowSampleId:null,busy:false
};
const views={
  overview:["Overview","Your complete work management workspace"],
  workitems:["Work Items","Organize outcomes and keep every task connected"],
  workitem:["Work Item","A focused home for this piece of work"],
  tasks:["My Tasks","Create, prioritize, and move your tasks forward"],
  workboard:["Work Item Board","Visualize the tasks inside each Work Item"],
  myday:["My Day","Focus on what matters today"],
  calendar:["Calendar","Schedule work and manage deadlines"],
  clients:["Clients","People you work with"],
  invoices:["Invoices","Simple billing, less admin"],
  team:["Team","Your workspace collaborators"],
  insights:["Insights","Understand how work is progressing"],
  activity:["Activity","Everything happening in this workspace"],
  settings:["Settings","Make TaskAFDY yours"],
  documentation:["Help & Documentation","Installation, workflows, integrations and backup guidance"],
  admin:["Admin","Manage and protect this workspace"],
  datasetup:["Data Setup","Configure database collections, records and retention"],
  dynamicpage:["Custom Page","Workspace-managed records with role-based access"],
  workflows:["Workflow Builder","Automate everyday work with safe, local rules"],
  processes:["Processes","Published definitions and running work"],
  forms:["My Forms","Private forms for your team"],
  formbuilder:["Form Builder","Design, publish and manage internal employee forms"],
  formfill:["Complete Form","Submit your internal request"],
  formsubmissions:["Form Responses","Review employee submissions"]
};
const statuses={backlog:"Backlog",todo:"To do",progress:"In progress",done:"Done"};
const priorities={low:"Low",medium:"Medium",high:"High",urgent:"Urgent"};
const iconPaths={
  documentation:'<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 7h8M8 11h8M8 15h5"/>',
  overview:'<rect x="3" y="3" width="8" height="8" rx="1.8"/><rect x="13" y="3" width="8" height="5" rx="1.8"/><rect x="13" y="10" width="8" height="11" rx="1.8"/><rect x="3" y="13" width="8" height="8" rx="1.8"/>',
  workitems:'<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8 9h8M8 13h8M8 17h5"/>',
  workitem:'<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8 9h8M8 13h8M8 17h5"/>',
  tasks:'<rect x="4" y="4" width="16" height="16" rx="3"/><path d="m8 12 2.5 2.5L16.5 9"/>',
  workboard:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16M15 4v16"/>',
  myday:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  calendar:'<rect x="3" y="5" width="18" height="16" rx="2.5"/><path d="M7 3v4M17 3v4M3 10h18"/>',
  clients:'<circle cx="9" cy="8" r="3"/><path d="M3.5 20v-2a5.5 5.5 0 0 1 11 0v2M17 8a3 3 0 0 1 0 6M18 17c1.7.5 2.5 1.4 2.5 3"/>',
  invoices:'<path d="M6 3h12v18l-3-2-3 2-3-2-3 2V3Z"/><path d="M9 8h6M9 12h6"/>',
  team:'<circle cx="8" cy="9" r="3"/><circle cx="17" cy="10" r="2.5"/><path d="M2.5 21v-2a5.5 5.5 0 0 1 11 0v2M15 17a4.5 4.5 0 0 1 6.5 4"/>',
  insights:'<path d="M3 20h18M6 17v-5M11 17V7M16 17V10M21 17V4"/>',
  activity:'<path d="M3 12h4l3-7 4 14 3-7h4"/>',
  settings:'<circle cx="12" cy="12" r="3"/><path d="M19 13.5 21 12l-2-1.5-.7-2 1-2.3-2.5-1.5-2 1L12 4l-2.8 1.7-2-1-2.5 1.5 1 2.3-.7 2L3 12l2 1.5.7 2-1 2.3 2.5 1.5 2-1L12 20l2.8-1.7 2 1 2.5-1.5-1-2.3z"/>',
  admin:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h5"/>',
  workflows:'<path d="M5 6h5v5H5zM14 13h5v5h-5zM10 8h3.5a3.5 3.5 0 0 1 3.5 3.5V13M8 11v7h6"/>',
  form:'<rect x="5" y="3" width="14" height="18" rx="1"/><path d="M9 7h6M9 11h6M9 15h3M15 15h1"/>',
  forms:'<rect x="5" y="3" width="14" height="18" rx="1"/><path d="M9 7h6M9 11h6M9 15h3M15 15h1"/>',
  formbuilder:'<path d="M3 5h18M3 12h18M3 19h18M7 3v4M17 10v4M10 17v4"/>',
  formfill:'<path d="M5 3h14v18H5zM8 8h8M8 12h8M8 16h5"/>',
  formsubmissions:'<path d="M4 5h16v14H4zM8 9h8M8 13h5M16 17l2 2 4-4"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  chevron:'<path d="m9 6 6 6-6 6"/>',
  moon:'<path d="M20.4 15.6A8.5 8.5 0 0 1 8.4 3.6 8.5 8.5 0 1 0 20.4 15.6Z"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  menu:'<path d="M4 7h16M4 12h16M4 17h16"/>',
  arrow:'<path d="M5 12h14m-7-7 7 7-7 7"/>',
  lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
  spark:'<path d="M12 2l1.7 6.3L20 10l-6.3 1.7L12 18l-1.7-6.3L4 10l6.3-1.7L12 2Z"/><path d="M19 17v4m-2-2h4"/>',
  download:'<path d="M12 3v12m-4-4 4 4 4-4M4 18v3h16v-3"/>',
  mail:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 7 9-7"/>',
  check:'<path d="m5 12 4 4L19 6"/>',
  undo:'<path d="M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12h-2"/>',
  edit:'<path d="M4 20h16M6 16l10-10 3 3-10 10H6zM14 8l3 3"/>',
  trash:'<path d="M4 7h16M9 7V4h6v3M7 7l1 13h8l1-13M10 11v6M14 11v6"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.5h.01"/>',
  layout:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M11 4v16"/>',
  list:'<path d="M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
};
/* Selected MIT-licensed UiPath Apollo SVG shapes, bundled for offline use. */
const APOLLO_LOCAL_ICONS=new Set(["overview","workitems","workitem","tasks","workboard","myday","clients","invoices","team","insights","activity","settings","admin","workflows","forms","form","formbuilder","formfill","formsubmissions","documentation","search","plus","chevron","menu","arrow","lock","download","mail","check","undo","edit","trash","info","layout"]);
const ico=(name,size=18)=>APOLLO_LOCAL_ICONS.has(name)
  ? `<span class="apollo-ui-icon apollo-ui-icon-${name}" style="width:${size}px;height:${size}px" aria-hidden="true"></span>`
  : `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${iconPaths[name]||iconPaths.overview}</svg>`;

const $=q=>document.querySelector(q);
const el=(tag,cls,html)=>`<${tag} class="${cls}">${html}</${tag}>`;
const esc=v=>String(v??"").replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const formatDate=d=>{
  if(!d)return "No date";
  const date=new Date(String(d).slice(0,10)+"T12:00:00");
  return Number.isNaN(date.getTime()) ? String(d) : date.toLocaleDateString(undefined,{month:"short",day:"numeric",year:"numeric"});
};
const today=()=>{let d=new Date();return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")};
const money=(cents,currency="EUR")=>{
  try {return new Intl.NumberFormat(undefined,{style:"currency",currency}).format((Number(cents)||0)/100)}
  catch{return `${currency} ${((Number(cents)||0)/100).toFixed(2)}`}
};
const cap=s=>s?String(s)[0].toUpperCase()+String(s).slice(1):"";
const initials=s=>String(s||"U").split(/\s+/).slice(0,2).map(w=>w[0]||"").join("").toUpperCase();
const allowedEdit=()=>!["viewer"].includes(S.workspaces.find(w=>w.id===S.wid)?.role||"viewer");
const allowedAdmin=()=>["owner","admin"].includes(S.workspaces.find(w=>w.id===S.wid)?.role);
const wid=()=>`/api/w/${S.wid}`;
const logerr=e=>toast(e.message||String(e),"error");

class LocalServerUnavailableError extends Error {
  constructor(){super("Local TaskAFDY server is not responding");this.name="LocalServerUnavailableError"}
}
async function api(url, options={}){
  const opts={credentials:"same-origin",...options,headers:{"Content-Type":"application/json",...(options.headers||{})}};
  if(["POST","PATCH","DELETE","PUT"].includes(opts.method))opts.headers["X-CSRF-Token"]=S.csrf||"";
  let r;
  try{r=await fetch(url,opts)}
  catch{throw new LocalServerUnavailableError()}
  if(r.headers.get("Content-Type")?.includes("application/pdf"))return r.blob();
  let obj;
  try{obj=await r.json()}catch{throw Error("Could not read server response")}
  if(!r.ok)throw Error(obj?.error||`HTTP ${r.status}`);
  return obj;
}
function toast(message,type="ok"){
  const node=document.createElement("div");node.className="toast "+type;node.textContent=message;
  const root=$("#toast-root");root.append(node);
  // Keep the newest messages accessible without covering a mobile work screen.
  while(root.children.length>2)root.firstElementChild.remove();
  setTimeout(()=>node.remove(),4500);
}
function theme(next){
  const dark=next||(localStorage.getItem("taskafdy_theme")||"light");
  document.documentElement.dataset.theme=dark;
  if(next)localStorage.setItem("taskafdy_theme",next);
}
async function init(){
  theme();
  try{
    const me=await api("/api/me");
    onAuthenticated(me);
    await refresh();
  }catch(error){
    if(error instanceof LocalServerUnavailableError)renderServerUnavailable();
    else renderAuth(false);
  }
  if("serviceWorker" in navigator)navigator.serviceWorker.register("/service-worker.js").catch(()=>{});

}
function onAuthenticated(obj){
  S.user=obj.user;S.csrf=obj.csrf;S.workspaces=obj.workspaces;
  const previous=Number(localStorage.getItem("taskafdy_wid"));
  S.wid=S.workspaces.some(w=>w.id===previous)?previous:S.workspaces[0]?.id;
  localStorage.setItem("taskafdy_wid",S.wid);
}
async function refresh(){
  if(!S.wid)return;
  // Access changes take effect on the next refresh; stale cached roles never grant access.
  const current=await api("/api/me");
  S.user=current.user;S.csrf=current.csrf;S.workspaces=current.workspaces;
  if(!S.workspaces.some(w=>w.id===S.wid)){
    S.wid=S.workspaces[0]?.id||null;
    S.managedFormId=null;S.automationConnectionState=null;
    S.workflowSelected=null;S.workflowDraft=null;S.activeWorkItemId=null;
    if(!S.wid){S.view="overview";renderAuth(false);return}
    localStorage.setItem("taskafdy_wid",S.wid);
    S.view="overview";
  }
  const keys=["summary","tasks","work-items","events","clients","invoices","members","activity","forms","my-form-submissions","process-definitions","process-instances"];
  if(allowedAdmin())keys.push("workflows","workflow-runs","form-submissions");
  const response=await Promise.all(keys.map(k=>api(`${wid()}/${k}`)));
  DS.pages=await api(`${wid()}/pages`);
  if(allowedAdmin()){
    DS.outgoing=await api(`${wid()}/outgoing-hooks`);
  }else {DS.outgoing=[];}
  if(S.newFormPendingId){
    const created=S.data.forms.find(f=>f.id===S.newFormPendingId);
    if(created && typeof fbAdopt==="function")fbAdopt(created);
    S.newFormPendingId=null;
  }
  keys.forEach((k,i)=>S.data[k==="work-items"?"workItems":k==="workflow-runs"?"workflowRuns":k==="form-submissions"?"formSubmissions":k==="my-form-submissions"?"myFormSubmissions":k==="process-definitions"?"processDefinitions":k==="process-instances"?"processInstances":k]=response[i]);
  if(!allowedAdmin()){
    S.data.workflows=[];S.data.workflowRuns=[];S.data.formSubmissions=[];
    S.workflowDraft=null;S.workflowSelected=null;
    if(["admin","workflows","formbuilder"].includes(S.view))S.view="overview";
  }
  if(S.activeWorkItemId!==null && !S.data.workItems.some(w=>w.id===S.activeWorkItemId))
    S.activeWorkItemId=null;
  render();
}
function renderServerUnavailable(){
  renderAuth(false);
  const box=document.querySelector(".auth-box");
  if(!box)return;
  box.innerHTML=`<span class="eyebrow">TASKAFDY · OFFLINE / LOCAL CONNECTION</span>
    <h2>Start TaskAFDY on this computer</h2>
    <p class="auth-sub">The app shell is available, but its local server is not responding. Start TaskAFDY using the Windows, macOS or Linux launcher, then retry. An internet connection is not required.</p>
    <p class="small-note">Your work is stored in the local SQLite database. The browser cannot save or load records while the TaskAFDY server is stopped.</p>
    <button class="btn primary full" type="button" id="retry-local-server">Retry local connection</button>`;
  box.querySelector("#retry-local-server").addEventListener("click",init);
}
function renderAuth(register=false){
  S.user=null;
  $("#app").innerHTML=`<div class="auth-layout">
    <div class="auth-aside">
      <div class="auth-brand"><span class="logo-mark sm">A</span> TaskAFDY <small style="font-size:10px;background:#ffffff20;padding:3px 8px;border-radius:var(--radius-micro)">LOCAL</small></div>
      <div class="auth-hero"><div class="eyebrow" style="color:#c5ebfd">YOUR WORKSPACE. YOUR RULES.</div>
        <h1>Great work.<br>Beautifully organized.</h1>
        <p>Bring Work Items, tasks, schedules and invoices into one calm, focused space. Everything stays in your own local database.</p>
        <div class="auth-cards"><span>✓ Work Item boards</span><span>✓ Smart scheduling</span><span>✓ PDF invoices</span><span>✓ Team workspaces</span></div>
      </div>
      <div class="auth-bottom">Made for focus. Powered by your own computer.</div>
    </div>
    <div class="auth-main"><div class="auth-box">
      <span class="eyebrow">TASKAFDY · PRIVATE LOCAL SETUP</span>
      <h2>${register?"Create your space":"Welcome back"}</h2>
      <p class="auth-sub">${register?"A few details and your workspace is ready.":"Sign in to pick up right where you left off."}</p>
      <form id="auth-form">
      ${register?`<div class="form-field"><label for="auth-name">Your name</label><input id="auth-name" name="name" required maxlength="100" autocomplete="name" placeholder="Alex Morgan"></div>`:""}
      <div class="form-field"><label for="auth-email">Email address</label><input id="auth-email" name="email" type="email" required autocomplete="email" placeholder="you@example.com"></div>
      <div class="form-field"><label for="auth-password">Password</label><input id="auth-password" name="password" type="password" minlength="8" required autocomplete="${register?"new-password":"current-password"}" placeholder="At least 8 characters"></div>
      <button class="btn primary full" type="submit">${register?"Create local account":"Sign in"} &nbsp; →</button>
      </form>
      <p class="auth-switch">${register?"Already have an account?":"New to TaskAFDY?"} <button class="link-btn" data-auth="${register?"login":"register"}">${register?"Sign in":"Create an account"}</button></p>
      <p class="small-note" style="margin-top:40px">🔒 Your account and data live in SQLite on this computer. No external sign-in or cloud connection needed.</p>
    </div></div>
  </div>`;
  $("#auth-form").onsubmit=async ev=>{
    ev.preventDefault();
    const f=Object.fromEntries(new FormData(ev.target));
    const btn=ev.target.querySelector("[type=submit]");btn.disabled=true;
    try{onAuthenticated(await api(`/api/auth/${register?"register":"login"}`,{method:"POST",body:JSON.stringify(f)}));await refresh();toast("Welcome to TaskAFDY!")}
    catch(e){logerr(e)}finally{btn.disabled=false}
  };
}
function navButton(key){
  const active=S.view===key||(S.view==="workitem"&&key==="workitems");
  const count=key==="tasks"?S.data.tasks.filter(t=>t.status!=="done").length:null;
  return `<button class="nav-link ${active?"active":""}" data-nav="${key}" ${active?'aria-current="page"':""}><span class="nav-icon">${ico(key==="processes"?"workflows":key)}</span><span class="nav-label">${key==="documentation"?"Help":views[key][0]}</span>${count!==null?`<span class="nav-count">${count}</span>`:""}</button>`;
}
function mobileCreateAction(view){
  return ({
    workitems:"new-work-item",workitem:"new-task",workboard:"new-task",tasks:"new-task",
    myday:"new-task",calendar:"new-event",invoices:"new-invoice",clients:"new-client"
  })[view]||"quick-add";
}
function mobileCreateLabel(view){
  return ({
    workitems:"Create Work Item",workitem:"Create Task",workboard:"Create Task",tasks:"Create Task",
    myday:"Create Task",calendar:"Schedule Event",invoices:"Create Invoice",clients:"Add Client"
  })[view]||"Quick create";
}
function render(){
  const w=S.workspaces.find(w=>w.id===S.wid);
  const curr=views[S.view]||views.overview;
  const currentName=S.view==="workitem"?(S.data.workItems.find(x=>x.id===S.activeWorkItemId)?.name||"Work Item"):curr[0];
  const greeting=new Date().getHours()<12?"Morning":new Date().getHours()<17?"Afternoon":"Evening";
  const navGroup=(label,keys)=>`<div class="nav-caption">${label}</div>${keys.map(navButton).join("")}`;
  $("#app").innerHTML=`<div class="layout">
  <div class="menu-overlay" id="menu-overlay" data-action="close-menu"></div>
  <aside class="sidebar" id="sidebar">
    <div class="sidebar-brand"><span class="logo-mark sm">A</span><span>Task<span class="brand-highlight">AFDY</span><small>STUDIO</small></span></div>
    
    <div class="workspace-box"><span class="workspace-crest">${esc(initials(w?.name))}</span>
      <select id="workspace-picker" aria-label="Choose workspace">${S.workspaces.map(x=>`<option value="${x.id}" ${x.id===S.wid?"selected":""}>${esc(x.name)}</option>`).join("")}</select>
      <button class="workspace-refresh" data-action="refresh-workspaces" title="Refresh workspaces after an invitation" aria-label="Refresh workspace list">↻</button>
    </div>
    <nav class="sidebar-nav" aria-label="Main navigation">
      ${navGroup("WORK",["overview","workitems","tasks","workboard","myday","calendar","processes"])}
      ${navGroup("BUSINESS",["forms","clients","invoices","team"])}
      ${navGroup("INSIGHTS",["insights","activity"])}
      ${allowedAdmin()?navGroup("ADMIN",["admin","workflows","formbuilder"]):""}
      ${DS.pages?.some(p=>!p.archived_at)?`<div class="nav-caption">CUSTOM PAGES</div>${DS.pages.filter(p=>!p.archived_at).map(p=>`<button class="nav-link ${S.view==="dynamicpage"&&DS.activePage===p.id?"active":""}" data-action="ds-open-page" data-id="${p.id}" ${S.view==="dynamicpage"&&DS.activePage===p.id?'aria-current="page"':""}><span class="nav-icon">${ico("layout",18)}</span><span class="nav-label">${esc(p.name)}</span></button>`).join("")}`:""}
      ${navGroup("MORE",["settings","documentation"])}
    </nav>
    <div class="sidebar-foot">
      <div class="sidebar-status"><span class="online-dot"></span><span>Local workspace</span></div>
      <div class="profile-pill"><span class="avatar">${esc(initials(S.user?.name))}</span>
        <span class="profile-meta"><strong>${esc(S.user?.name)}</strong><small>${esc(S.user?.email)}</small></span>
        <button class="profile-logout" data-action="logout" aria-label="Sign out" title="Sign out">↪</button>
      </div>
    </div>
  </aside>
  <main class="main">
    <header class="topbar">
      <div class="top-location">
        <button class="circle-icon mobile-toggle" data-action="menu" aria-label="Open navigation menu" aria-controls="sidebar" aria-expanded="false">${ico("menu",20)}</button>
        <span class="mobile-logo"><span class="logo-mark sm">A</span><span class="mobile-brand-label"><span class="mobile-brand-name">Task<span class="brand-highlight">AFDY</span></span></span></span>
        <div class="breadcrumb"><span class="crumb-workspace">${esc(w?.name||"Workspace")}</span>${ico("chevron",12)}<strong>${esc(currentName)}</strong></div>
      </div>
      <div class="top-actions">
        
        <button class="quick-search" data-action="palette" aria-label="Search workspace (Ctrl or Command K)" title="Search anything (Ctrl/⌘ K)">${ico("search",17)} <span>Search workspace...</span><kbd>⌘ K</kbd></button>
        ${allowedEdit()?`<button class="top-create" data-action="new-task" title="Create task">${ico("plus",17)}<span>New task</span></button>`:""}
        <button class="circle-icon theme-button" data-action="theme" title="Toggle appearance" aria-label="Toggle appearance">${ico(document.documentElement.dataset.theme==="dark"?"sun":"moon",18)}</button>
        <span class="avatar top-avatar" title="${esc(S.user?.name)}">${esc(initials(S.user?.name))}</span>
        ${allowedEdit()&&!["admin","workflows","formbuilder","formsubmissions","formfill","team","settings","activity","insights"].includes(S.view)
      && !(S.view==="overview"&&!S.data.tasks.length&&!S.data.workItems.length)
      && !(S.view==="invoices"&&!S.data.invoices.length)?
    `<button class="mobile-create-fab" data-action="${mobileCreateAction(S.view)}"
      aria-label="${mobileCreateLabel(S.view)}" title="${mobileCreateLabel(S.view)}"
      ${mobileCreateAction(S.view)==="quick-add"?'aria-expanded="false" aria-controls="mobile-quick-sheet"':""}>${ico("plus",20)}</button>`:""}
        <button class="mobile-profile" data-action="menu" aria-label="Open your workspace menu" aria-controls="sidebar" aria-expanded="false" title="Workspace menu">${esc(initials(S.user?.name))}</button>
      </div>
    </header>
    <div class="content" data-view="${S.view}">${page()}</div>
  </main>
  <nav class="mobile-dock" aria-label="Mobile navigation">
    ${["overview","workitems","tasks","workboard"].map(key=>{
      const active=S.view===key||(S.view==="workitem"&&key==="workitems");
      return `<button data-nav="${key}" class="${active?"active":""}" aria-label="${key==="overview"?"Home":views[key][0]}" ${active?'aria-current="page"':""}><span class="dock-icon">${ico(key,21)}</span><span class="dock-label">${key==="overview"?"Home":key==="workitems"?"Work":key==="tasks"?"Tasks":"Board"}</span></button>`;
    }).join("")}
    <button data-action="menu" class="${!["overview","workitems","workitem","tasks","workboard"].includes(S.view)?"active":""}" aria-label="More pages" aria-controls="sidebar" aria-expanded="false"><span class="dock-icon">${ico("menu",21)}</span><span class="dock-label">More</span></button>
  </nav>
  ${allowedEdit()?`<div class="mobile-sheet-backdrop" data-action="close-quick-add"></div>
  <section id="mobile-quick-sheet" class="mobile-quick-sheet" role="dialog" aria-modal="true" aria-labelledby="mobile-quick-heading" aria-hidden="true">
    <div class="mobile-sheet-grip"></div>
    <div class="mobile-sheet-head"><div><span class="eyebrow">QUICK ACTIONS</span><h2 id="mobile-quick-heading">Create new</h2></div><button class="mobile-sheet-close" data-action="close-quick-add" aria-label="Close actions">✕</button></div>
    <div class="mobile-sheet-options">
      <button data-action="new-work-item"><span class="sheet-option-icon">${ico("workitems",20)}</span><span><strong>Work Item</strong><small>Group tasks</small></span>${ico("chevron",17)}</button>
      <button data-action="new-task"><span class="sheet-option-icon">${ico("tasks",20)}</span><span><strong>Task</strong><small>Add work</small></span>${ico("chevron",17)}</button>
      <button data-action="new-event"><span class="sheet-option-icon">${ico("calendar",20)}</span><span><strong>Calendar event</strong><small>Pick a date</small></span>${ico("chevron",17)}</button>
      <button data-nav="forms"><span class="sheet-option-icon">${ico("forms",20)}</span><span><strong>Internal form</strong><small>Send a request</small></span>${ico("chevron",17)}</button>
      <button data-action="new-invoice"><span class="sheet-option-icon">${ico("invoices",20)}</span><span><strong>Invoice</strong><small>Create a bill</small></span>${ico("chevron",17)}</button>
    </div>
  </section>`:""}
  </div>`;
  if(S.view==="calendar")renderCalendar();
}
function titleRow(button){
  return `<div class="heading-row"><div>
    <h1 class="page-title">${esc(views[S.view][0])}</h1><p class="page-sub sr-only">${esc(views[S.view][1])}</p></div>${button||""}</div>`;
}
function primary(label,action){return allowedEdit()?`<button class="btn primary" data-action="${action}">${ico("plus",16)} ${label}</button>`:""}
function documentationPage(){
  const adminLinks=allowedAdmin()?`
    <p><button class="btn" data-nav="datasetup">Open Data Setup</button>
    <button class="btn" data-nav="workflows">Open Workflow Builder</button>
    <button class="btn" data-nav="formbuilder">Open Form Builder</button></p>`:"";
  return `<div class="page-heading"><div>
    <span class="eyebrow">HELP</span>
    <h1 class="page-title">Help & Documentation</h1>
    
  </div></div>
  <section class="card doc-hero">
    <h2>Start here</h2>
    <p>Work offline with the local server running. Cloud sync, email and remote webhooks need internet.</p>
    <p><button class="btn" data-nav="overview">${ico("overview",16)} Dashboard</button> <button class="btn" data-nav="forms">${ico("forms",16)} Forms</button> <button class="btn" data-nav="tasks">${ico("tasks",16)} Tasks</button></p>
    <p class="small-note">v5.2.1 staging · Live integration, historical data and security sign-off pending.</p>
  </section>
  <div class="docs-grid">
    <details class="card doc-section"><summary>${ico("chevron",16)} Local design system</summary><div class="doc-section-body">
      <p>TaskAFDY uses shared local colour, spacing, typography and state tokens with consistent buttons, fields, tables and dialogs.</p>
      <p><strong>Builder controls:</strong> Workflow Builder, Form Builder and Data Setup have improved visible keyboard focus and drag-and-drop cues. Keep using the available move buttons where drag-and-drop is not convenient.</p>
      <p><strong>Offline:</strong> all interface styles are bundled locally; no external UI service is required. Light and dark themes remain supported.</p>
    </div></details>
    <details class="card doc-section"><summary>${ico("chevron",16)} Pages & responsibilities</summary><div class="doc-section-body">
      <p><strong>Overview, Work Items, Tasks, Board, My Day, Calendar:</strong> track and schedule team work.</p>
      <p><strong>My Forms:</strong> submit internal requests. <strong>Clients & Invoices:</strong> manage clients and bills. <strong>Team:</strong> workspace membership.</p>
      <p><strong>Administrators:</strong> manage Form Builder, Workflow Builder and Data Setup. Custom pages may be published to additional workspace roles.</p>
    </div></details>
    <details class="card doc-section"><summary>${ico("chevron",16)} Starting and signing in</summary><div class="doc-section-body">
      <p>Extract the application to a writable folder. Install Python 3.10 or newer. Run <code>start-windows.bat</code>, <code>Start TaskAFDY.command</code> or <code>sh start-mac-linux.sh</code>.</p>
      <p>Open the local address printed by the launcher (usually <code>http://127.0.0.1:8000</code>). Sign in with your local account. Never place passwords or access tokens in form descriptions.</p>
    </div></details>
    <details class="card doc-section"><summary>${ico("chevron",16)} Forms and Data Setup</summary><div class="doc-section-body">
      <p>An administrator can choose <strong>New page or form</strong>, configure field labels, data types, validation, visibility and links, then publish the result.</p>
      <p>Custom pages store data in typed logical collections, not new physical SQL tables. Existing records remain when optional fields are added. Form responses keep their original submission history.</p>${adminLinks}
    </div></details>
    <details class="card doc-section"><summary>${ico("chevron",16)} Workflows and integrations</summary><div class="doc-section-body">
      <p>Use Workflow Builder to define triggers, conditions, actions, linked workflows, drafts and approvals. Monitor queued jobs and failures in administration.</p>
      <p>Incoming webhooks require their generated secret and unique event key. Outgoing webhooks use configured destinations. External data imports support approved JSON APIs, static HTML tables and read-only SQLite files.</p>
      <p>Microsoft 365 sync requires tenant consent and server-side Microsoft Graph authentication. SharePoint Lists support app-only or delegated OAuth; Excel workbook APIs require delegated access. Offline changes sync after connectivity and valid authorization return.</p>
    </div></details>
    <details class="card doc-section"><summary>${ico("chevron",16)} Back up your database</summary><div class="doc-section-body">
      <p>From the application folder:</p>
      <pre><code>python manage.py backup --output backups/taskafdy-manual.sqlite3
python manage.py verify --file backups/taskafdy-manual.sqlite3</code></pre>
      <p>Keep an additional encrypted copy off-device. Backup names must be unique; the tool will not overwrite an existing backup.</p>
    </div></details>
    <details class="card doc-section"><summary>${ico("chevron",16)} Restore safely</summary><div class="doc-section-body">
      <p><strong>Stop the TaskAFDY server first.</strong> Choose a verified backup and run:</p>
      <pre><code>python manage.py restore --input backups/taskafdy-manual.sqlite3 --server-stopped</code></pre>
      <p>Restore creates a safety copy of the current database when present. Restart the app and verify tasks, forms, invoices, attachments and workflow history before using it for live work.</p>
    </div></details>
    <details class="card doc-section"><summary>${ico("chevron",16)} Upgrades & acceptance</summary><div class="doc-section-body">
      <p>Do not overwrite a running installation. Back up the original database, extract the new app into a separate folder, and test against a copy.</p>
      <pre><code>python acceptance_v51.py --database /path/to/authorized-backup.sqlite3 --report acceptance.json</code></pre>
      <p>Migration testing on sample data cannot replace testing your real database. Use the included <code>DATABASE_INSTALL_BACKUP_GUIDE.md</code> and <code>FULL_APP_AUDIT_V5_1_2.md</code> for detailed steps and open risks.</p>
    </div></details>
    <details class="card doc-section"><summary>${ico("chevron",16)} Troubleshooting</summary><div class="doc-section-body">
      <p><strong>App says server unavailable?</strong> Start the local launcher and select Retry local connection.</p>
      <p><strong>Cloud sync fails?</strong> Check connectivity, OAuth mode and enrollment, Graph permissions, mappings and integration history.</p>
      <p><strong>Workflow stuck?</strong> Inspect queued jobs and logs in Admin → Data Setup. Retry only after checking for side effects.</p>
      <p><strong>Database problem?</strong> Stop the server and verify a backup; do not copy a database mid-write.</p>
    </div></details>
  </div>`;
}

function page(){
  switch(S.view){
    case "overview":return overview();
    case "myday":return myDayPage();
    case "insights":return insightsPage();
    case "activity":return activityPage();
    case "tasks":return tasksPage();
    case "workboard":return workBoardPage();
    case "workitems":return workItemsPage();
    case "workitem":return workItemDetailPage();
    case "calendar":return calendarPage();
    case "clients":return clientsPage();
    case "invoices":return invoicesPage();
    case "team":return teamPage();
    case "settings":return settingsPage();
    case "documentation":return documentationPage();
    case "admin":return allowedAdmin()?adminPage():overview();
    case "datasetup":return allowedAdmin()?dataSetupPage():overview();
    case "dynamicpage":return DS.pages.some(p=>p.id===DS.activePage)?dsDynamicPage():overview();
    case "workflows":return allowedAdmin()?workflowsPage():overview();
    case "processes":return processesPage();
    case "forms":return formsPage();
    case "formbuilder":return allowedAdmin()?fbBuilderPage():formsPage();
    case "formfill":return fbFillPage();
    case "formsubmissions":return fbResponsesPage();
    default:return overview();
  }
}
function empty(title,sub,button=""){return `<div class="empty"><div class="empty-icon">✧</div><h3>${esc(title)}</h3><p>${esc(sub)}</p>${button}</div>`}
function badge(status){return `<span class="badge ${esc(status)}">${esc(statuses[status]||cap(status))}</span>`}
function overview(){
  const {summary:a,tasks,events,activity}=S.data;
  const day=today();
  const myOpen=tasks.filter(t=>t.status!=="done"&&Number(t.assigned_to)===S.user.id);
  const upcoming=[...tasks.filter(t=>t.due_date&&t.due_date>=day&&t.status!=="done").map(t=>({type:"task",title:t.title,date:t.due_date})),
    ...events.filter(e=>e.start_at.slice(0,10)>=day).map(e=>({type:"event",title:e.title,date:e.start_at.slice(0,10)}))]
    .sort((x,y)=>x.date.localeCompare(y.date)).slice(0,5);
  const completion=a.tasks?Math.round((a.completed||0)/a.tasks*100):0;
  const firstName=S.user.name.split(" ")[0];
  const greeting=new Date().getHours()<12?"Good morning":new Date().getHours()<17?"Good afternoon":"Good evening";
  const starting=!tasks.length&&!S.data.workItems.length;
  return `<div class="page-heading overview-heading">
    <div><h1 class="page-title">${greeting}, ${esc(firstName)}</h1><p class="page-sub">Your work at a glance.</p></div>
    ${!starting?primary("New Work Item","new-work-item"):""}</div>
  ${starting?`<section class="card overview-start">
      <span class="overview-start-icon">${ico("workitems",24)}</span>
      <h2>Start with a Work Item</h2>
      <p>Group related tasks and track progress in one place.</p>
      <div class="overview-start-actions">${primary("Create Work Item","new-work-item")}
        ${allowedEdit()?`<button class="btn" data-action="load-sample">${ico("spark",16)} Explore sample data</button>`:""}
      </div>
    </section>`:`
    <section class="card overview-focus" aria-label="Your work summary">
      <div class="overview-focus-text"><span class="overview-focus-icon">${ico("tasks",22)}</span>
        <div><span class="overview-focus-label">YOUR FOCUS</span><strong>${myOpen.length} task${myOpen.length===1?"":"s"} assigned to you</strong>
          <span class="overview-focus-caption">${a.tasks||0} total workspace tasks · ${completion}% complete</span></div>
        <span class="sr-only" role="progressbar" aria-label="Task completion" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${completion}">${completion}%</span>
      </div>
      <button class="btn overview-focus-link" data-nav="myday">${ico("myday",17)} My Day ${ico("arrow",15)}</button>
    </section>
    <div class="overview-kpis" aria-label="Workspace task statistics">
      <button data-nav="tasks" title="View your open tasks">${ico("tasks",18)}<span>Open</span><strong>${tasks.filter(t=>t.status!=="done").length}</strong></button>
      <button data-nav="myday" title="View tasks due today">${ico("calendar",18)}<span>Due today</span><strong>${a.due_today||0}</strong></button>
      <button data-nav="myday" title="View overdue tasks">${ico("activity",18)}<span>Overdue</span><strong>${a.overdue||0}</strong></button>
    </div>
    <div class="two-col dashboard-panels redesigned-panels">
      <section class="card"><div class="panel-header"><h3>Assigned to me <span class="count-chip">${myOpen.length}</span></h3>
        <button class="icon-action" data-nav="tasks" title="View My Tasks" aria-label="View My Tasks">${ico("arrow",18)}</button></div>
        ${myOpen.length?`<div class="mini-tasks">${myOpen.slice(0,5).map(t=>`<div class="mini-task">
          <button class="task-check" title="Complete task" aria-label="Complete ${esc(t.title)}" data-action="complete-task" data-id="${t.id}"></button>
          <div class="mini-task-name" data-action="edit-task" data-id="${t.id}"><strong>${esc(t.title)}</strong><span>${esc(t.work_item_name||"No Work Item")}</span></div>
          <span class="task-row-priority priority ${esc(t.priority)}">${esc(cap(t.priority))}</span>
          ${t.due_date?`<span class="mini-date ${t.due_date<today()?"late":""}">${esc(formatDate(t.due_date))}</span>`:""}</div>`).join("")}</div>`:
        empty("No assigned tasks","Tasks assigned to you appear here.")}
      </section>
      <section class="card"><div class="panel-header"><h3>Upcoming</h3>
        <button class="icon-action" data-nav="calendar" title="Open calendar" aria-label="Open calendar">${ico("arrow",18)}</button></div>
        ${upcoming.length?`<div class="upcoming-list">${upcoming.map(x=>`<div class="upcoming-row">
          <span class="upcoming-date">${esc(new Date(x.date+"T12:00").toLocaleDateString(undefined,{day:"2-digit"}))}
            <small>${esc(new Date(x.date+"T12:00").toLocaleDateString(undefined,{month:"short"}))}</small></span>
          <div class="upcoming-copy"><strong>${esc(x.title)}</strong><span>${x.type==="task"?"Task":"Event"}</span></div>
          <span class="upcoming-type" title="${x.type==="task"?"Task deadline":"Calendar event"}">${ico(x.type==="task"?"tasks":"calendar",16)}</span></div>`).join("")}</div>`:
        empty("Nothing scheduled","Add an event or task due date.")}
      </section>
    </div>
    ${S.data.workItems.length||activity.length?`<div class="two-col dashboard-panels lower-panels">
      ${S.data.workItems.length?`<section class="card"><div class="panel-header"><h3>Work Item progress</h3>
        <button class="icon-action" data-nav="workitems" aria-label="View all Work Items" title="View all Work Items">${ico("arrow",18)}</button></div>
        <div class="panel-body">${workItemBars(4)}</div></section>`:""}
      ${activity.length?`<section class="card"><div class="panel-header"><h3>Recent activity</h3>
        <button class="icon-action" data-nav="activity" aria-label="View activity history" title="View activity history">${ico("arrow",18)}</button></div>
        <div class="panel-body">${activityItems(activity.slice(0,4))}</div></section>`:""}
    </div>`:""}`}`;
}
function workItemBars(limit=100){
  const items=S.data.workItems.slice(0,limit);
  if(!items.length)return empty("Work Items will appear here","Create a Work Item to track its tasks and progress.");
  return items.map(p=>{
    const ts=S.data.tasks.filter(t=>t.work_item_id===p.id);
    const done=ts.filter(t=>t.status==="done").length;
    const pct=ts.length?Math.round(done/ts.length*100):0;
    return `<div class="progress-line"><div class="progress-title"><span class="work-item-initial" style="--work-item:${esc(p.color)}">${esc(initials(p.name))}</span>
        <div class="progress-name"><strong>${esc(p.name)}</strong><small>${done} of ${ts.length} tasks</small></div><strong>${pct}%</strong></div>
        <div class="progress-track"><span style="width:${pct}%;background:${esc(p.color)}"></span></div></div>`;
  }).join("");
}
function activityItems(items){
  return items.length?`<div class="activity-stream">${items.map(a=>`<div class="timeline-row"><div class="timeline-dot"></div><div><strong>${esc(a.actor_name||"Someone")}</strong>
    <span> ${esc(a.action.replace(/project/g,"Work Item"))} </span><b>${esc(a.target_title)}</b><small>${esc(formatDate(a.created_at?.slice(0,10)))}</small></div></div>`).join("")}</div>`:
    empty("Nothing here yet","Create a task or Work Item to start your workspace history.");
}
function myDayPage(){
  const day=today(),personal=scopedTasks(S.myDayScope);
  const due=personal.filter(t=>t.status!=="done"&&t.due_date&&t.due_date<=day).sort((a,b)=>a.due_date.localeCompare(b.due_date));
  const future=personal.filter(t=>t.status!=="done"&&t.due_date&&t.due_date>day).sort((a,b)=>a.due_date.localeCompare(b.due_date)).slice(0,8);
  const events=S.data.events.filter(x=>x.start_at.slice(0,10)===day).sort((a,b)=>a.start_at.localeCompare(b.start_at));
  const taskRows=(data)=>data.length?data.map(t=>`<div class="focus-task"><button class="task-check" data-action="complete-task" data-id="${t.id}" title="Complete task"></button>
    <div class="focus-task-title" data-action="edit-task" data-id="${t.id}"><strong>${esc(t.title)}</strong><small>${esc(t.work_item_name||"No Work Item")} · ${esc(formatDate(t.due_date))}</small></div>
    <span class="priority ${esc(t.priority)}">● ${esc(cap(t.priority))}</span></div>`).join(""):empty("You're all caught up","Nothing due right now.");
  return `${titleRow(primary("New task","new-task"))}${scopeSwitch("day")}
    <div class="day-brief">${ico("calendar",16)} <time datetime="${day}">${new Date().toLocaleDateString(undefined,{weekday:"long",day:"numeric",month:"long"})}</time>
      <span class="count-chip">${due.length} due</span></div>
    <div class="two-col"><div><section class="card"><div class="panel-header"><h3>Due & overdue <span class="count-chip">${due.length}</span></h3></div>${taskRows(due)}</section>
      <section class="card card-spaced"><div class="panel-header"><h3>Coming up next</h3></div>${taskRows(future)}</section></div>
      <section class="card"><div class="panel-header"><h3>Today's workspace events</h3><button class="panel-link" data-action="new-event">＋ Event</button></div>
      <div class="panel-body">${events.length?events.map(e=>`<div class="schedule-event"><strong>${esc(e.start_at.slice(11,16))}</strong><div><b>${esc(e.title)}</b><small>${esc(e.notes||"Scheduled event")}</small></div>
      <button class="btn sm" data-action="edit-event" data-id="${e.id}">Edit</button></div>`).join(""):empty("No meetings on the calendar","Enjoy some focus time today.")}</div></section></div>`;
}
function insightsPage(){
  const d=S.data, total=d.tasks.length, complete=d.tasks.filter(t=>t.status==="done").length, pct=total?Math.round(100*complete/total):0;
  const stats=Object.entries(statuses).map(([key,label])=>[key,label,d.tasks.filter(t=>t.status===key).length]);
  return `${titleRow("")}<div class="stat-grid">
    ${stat("Work Items",d.workItems.length,ico("workitems",19),"In this workspace")}
    ${stat("Completion rate",pct+"%",ico("check",19),"Finished tasks")}
    ${stat("Unpaid invoices",d.invoices.filter(i=>i.status==="unpaid").length,ico("invoices",19),money(d.summary.unpaid_cents||0))}
    ${stat("Team members",d.members.length,ico("team",19),"Workspace access")}
  </div><div class="two-col"><section class="card"><div class="panel-header"><h3>Task distribution</h3></div>
  <div class="panel-body chart-section">${stats.map(([key,label,n])=>`<div class="bar-row"><span>${esc(label)}</span><div class="bar-bg"><span class="bar-fill ${esc(key)}" style="width:${total?Math.max(n/total*100,n?4:0):0}%"></span></div><b>${n}</b></div>`).join("")}</div></section>
  <section class="card"><div class="panel-header"><h3>Work Item health</h3></div><div class="panel-body">${workItemBars()}</div></section></div>`;
}
function activityPage(){
  return `${titleRow("")}<section class="card"><div class="panel-header"><h3>Workspace timeline</h3><span class="small-note">Latest 80 events</span></div><div class="panel-body">
    ${activityItems(S.data.activity)}</div></section>`;
}
function stat(label,value,symbol,note){return `<div class="card stat"><div class="stat-top"><span>${label}</span><span class="stat-icon">${symbol}</span></div>
  <div class="stat-value">${esc(value)}</div><div class="stat-note">${esc(note)}</div></div>`}
function taskMatch(t){
  const q=S.search.toLowerCase();
  return (!q||[t.title,t.description,t.work_item_name,t.assignee_name].some(x=>String(x||"").toLowerCase().includes(q)))&&
   (S.filter==="all"||t.status===S.filter);
}
function taskToolbar(showMode=true){
  return `<div class="toolbar"><label class="searchbox search-with-icon">${ico("search",17)}<input id="task-search" placeholder="Search tasks" value="${esc(S.search)}" aria-label="Search tasks"></label>
    <select id="task-filter" aria-label="Filter tasks by status" title="Filter by status"><option value="all">All statuses</option>
    ${Object.entries(statuses).map(([k,v])=>`<option value="${k}" ${S.filter===k?"selected":""}>${v}</option>`).join("")}</select>
    ${showMode?`<div class="segment" role="group" aria-label="Task display"><button data-action="task-mode" data-mode="board" aria-label="Board view" title="Board view" aria-pressed="${S.mode==="board"}" class="${S.mode==="board"?"active":""}">${ico("layout",16)} <span>Board</span></button>
      <button data-action="task-mode" data-mode="list" aria-label="List view" title="List view" aria-pressed="${S.mode==="list"}" class="${S.mode==="list"?"active":""}">${ico("list",16)} <span>List</span></button></div>`:""}</div>`;
}
function scopeSwitch(kind){
  const value=kind==="day"?S.myDayScope:S.myTaskScope;
  return `<div class="personal-scope" role="group" aria-label="Filter tasks by assignee">
    <span class="sr-only">Task ownership</span>
    ${[["mine","Mine","Assigned to me"],["all","All","All workspace tasks"],["unassigned","Unassigned","Unassigned tasks"]].map(([key,label,full])=>`
      <button class="${value===key?"selected":""}" data-action="personal-scope" data-scope="${key}" data-kind="${kind}"
        aria-pressed="${value===key}" aria-label="${full}" title="${full}">${label}</button>`).join("")}
  </div>`;
}
function scopedTasks(scope){
  if(scope==="all")return S.data.tasks;
  if(scope==="unassigned")return S.data.tasks.filter(t=>t.assigned_to==null);
  return S.data.tasks.filter(t=>Number(t.assigned_to)===S.user.id);
}
function tasksPage(){
  const shown=scopedTasks(S.myTaskScope);
  return titleRow(primary("Create Task","new-task"))+scopeSwitch("tasks")+taskToolbar()+tasksBody(false,false,shown);
}
function workBoardPage(){
  const selected=S.data.workItems.find(w=>w.id===S.activeWorkItemId);
  const count=S.data.tasks.filter(t=>S.activeWorkItemId===null||t.work_item_id===S.activeWorkItemId).length;
  return titleRow(primary("Create Task","new-task"))+`
    <div class="board-workbar">
      <div class="board-context"><strong>${selected?esc(selected.name):"All tasks"} <span class="count-chip">${count}</span></strong></div>
      <div class="board-controls">
        <label for="workitem-filter">Work Item</label>
        <select id="workitem-filter" aria-label="Choose Work Item for board">
          <option value="">All Work Items</option>
          ${S.data.workItems.map(w=>`<option value="${w.id}" ${w.id===S.activeWorkItemId?"selected":""}>${esc(w.name)}</option>`).join("")}
        </select>
        ${selected?`<button class="btn sm" data-action="open-work-item" data-id="${selected.id}">Details ${ico("arrow",14)}</button>`:""}
      </div>
    </div>`+taskToolbar(false)+tasksBody(true,true);
}
function tasksBody(forceBoard=false,focused=false,provided=null){
  const items=(provided||S.data.tasks).filter(t=>taskMatch(t)&&(!focused||S.activeWorkItemId===null||t.work_item_id===S.activeWorkItemId));
  if(!items.length)return `<section class="card">${empty(
    focused&&S.activeWorkItemId!==null?"No tasks in this Work Item":"No tasks found",
    S.search||S.filter!=="all"?"Try a different search or status.":"Create a task to get work moving.",
    "")}</section>`;
  if(forceBoard||S.mode==="board")return boardMarkup(items);
  return `<section class="card" style="overflow-x:auto"><table class="task-list" style="min-width:700px;width:100%"><thead><tr><th>Task</th><th>Status</th><th>Priority</th><th>Assignee</th><th>Due date</th><th></th></tr></thead><tbody>
    ${items.map(t=>`<tr><td><span class="task-name" data-action="edit-task" data-id="${t.id}">${esc(t.title)}</span><div class="task-sub">${esc(t.work_item_name||"No Work Item")}${t.process?` · ${esc(t.process.process_name)} v${t.process.version}`:""}</div></td>
    <td>${badge(t.status)}</td><td><span class="priority ${t.priority}">${cap(t.priority)}</span></td>
    <td class="muted">${esc(t.assignee_name||"—")}</td><td class="due ${t.due_date&&t.due_date<today()&&t.status!=="done"?"late":""}">${esc(formatDate(t.due_date))}</td>
    <td><button class="icon-action" data-action="edit-task" data-id="${t.id}" title="Edit task ${esc(t.title)}" aria-label="Edit task ${esc(t.title)}">${ico("edit",17)}</button></td></tr>`).join("")}
  </tbody></table></section>`;
}
function boardMarkup(items){
  const lane=S.mobileBoardLane;
  return `<nav class="mobile-board-tabs" role="group" aria-label="Task status filters">
    ${Object.entries(statuses).map(([key,name])=>`<button type="button" class="${key===lane?"active":""}" data-action="board-lane" data-status="${key}" aria-pressed="${key===lane}"><span>${esc(name)}</span><b>${items.filter(t=>t.status===key).length}</b></button>`).join("")}
  </nav><div class="board" role="group" aria-label="Task status board">${Object.entries(statuses).map(([key,name])=>{
    const list=items.filter(t=>t.status===key);
    return `<section class="board-column col-${key} ${key===lane?"mobile-lane-active":""}" data-drop="${key}"><div class="column-heading"><span class="column-status"></span>${name}<span class="count">${list.length}</span></div>
      <div class="board-cards">${list.map(t=>`<article class="board-card" ${allowedEdit()?'draggable="true"':""} data-task="${t.id}">
        <div class="board-card-top">${S.view==="workboard"&&S.activeWorkItemId!==null?"":`<span class="board-work-label">${ico("workitems",13)} ${esc(t.work_item_name||"No Work Item")}</span>`}
          <span class="priority ${esc(t.priority)}"><span class="priority-dot"></span>${esc(cap(t.priority))}</span></div>
        <button class="board-card-title task-name" data-action="edit-task" data-id="${t.id}">${esc(t.title)}</button>
        ${t.process?`<div class="small-note" title="Current process step">${ico("workflows",13)} ${esc(t.process.process_name)} · ${esc(t.process.step_title)}</div>`:""}
        ${t.description?`<p class="card-desc">${esc(t.description.slice(0,96))}</p>`:""}
        <div class="board-bottom">${t.due_date?`<span class="due ${t.due_date<today()&&t.status!=="done"?"late":""}">${ico("calendar",14)} ${esc(formatDate(t.due_date))}</span>`:""}
          <span class="board-assignee" title="${esc(t.assignee_name||"Unassigned")}">${t.assignee_name?esc(initials(t.assignee_name)):"—"}</span>
        </div>
        ${allowedEdit()?`<select data-task-status="${t.id}" class="board-status-select" aria-label="Move ${esc(t.title)} to status">${Object.entries(statuses).map(([s,n])=>`<option ${s===t.status?"selected":""} value="${s}">${n}</option>`).join("")}</select>`:""}
        </article>`).join("")}</div>
      ${allowedEdit()?`<button class="board-add" data-action="new-task" data-status="${key}">${ico("plus",15)} Add task</button>`:""}
    </section>`}).join("")}</div>`;
}
function workItemsPage(){
  const items=S.data.workItems, allTasks=S.data.tasks;
  const visible=items.filter(w=>!S.workItemSearch||[w.name,w.description].some(x=>String(x||"").toLowerCase().includes(S.workItemSearch.toLowerCase())));
  const workRow=w=>{
    const tasks=allTasks.filter(t=>t.work_item_id===w.id);
    const done=tasks.filter(t=>t.status==="done").length;
    const pct=tasks.length?Math.round(done/tasks.length*100):0;
    const active=tasks.filter(t=>t.status==="progress").length;
    return `<article class="work-row">
      <div class="work-row-identity"><span class="work-item-initial work-row-avatar" style="--work-item:${esc(w.color)}">${esc(initials(w.name))}</span>
        <div class="work-row-copy"><button class="work-row-name" data-action="open-work-item" data-id="${w.id}">${esc(w.name)}</button>
        ${w.description?`<p>${esc(w.description)}</p>`:""}</div></div>
      <div class="work-row-progress"><div class="work-progress-label"><span>Progress</span><strong>${pct}%</strong></div><div class="progress-track"><span style="width:${pct}%;background:var(--accent)"></span></div></div>
      <div class="work-row-count"><strong>${tasks.length}</strong><span>tasks</span></div>
      <div class="work-row-status"><span class="work-active-chip">${active?`<span class="pulse-dot"></span>${active} active`:`${done===tasks.length&&tasks.length?"Complete":"Not started"}`}</span></div>
      <button class="work-open" data-action="open-work-item" data-id="${w.id}" aria-label="Open ${esc(w.name)}">${ico("arrow",18)}</button>
    </article>`;
  };
  return titleRow(primary("Create Work Item","new-work-item"))+`
    <section class="card work-ledger">
      <div class="work-ledger-heading"><div><h2 class="sr-only">Work Item directory</h2><span class="count-chip">${items.length} item${items.length===1?"":"s"}</span></div>
        <label class="searchbox work-search search-with-icon">${ico("search",16)}<input id="work-item-search" placeholder="Search Work Items" value="${esc(S.workItemSearch)}" aria-label="Search Work Items"></label></div>
      ${visible.length?`<div class="work-row-header"><span>WORK ITEM</span><span>PROGRESS</span><span>TASKS</span><span>STATUS</span><span></span></div>
        <div class="work-rows">${visible.map(workRow).join("")}</div>`:
      `<div class="work-empty">${empty(items.length?"No matching Work Items":"Your Work Items start here",
        items.length?"Try a different search.":"Create one to organize related tasks.")}</div>`}
    </section>`;
}
function workItemDetailPage(){
  const w=S.data.workItems.find(x=>x.id===S.activeWorkItemId);
  if(!w)return titleRow(primary("Create Work Item","new-work-item"))+`<section class="card">${empty(
    "Choose a Work Item","Select an item to see its tasks, progress and board.",
    `<button class="btn" data-nav="workitems">Browse Work Items ${ico("arrow",15)}</button>`)}</section>`;
  const tasks=S.data.tasks.filter(t=>t.work_item_id===w.id);
  const done=tasks.filter(t=>t.status==="done").length;
  const active=tasks.filter(t=>t.status==="progress").length;
  const due=tasks.filter(t=>t.due_date&&t.status!=="done").sort((a,b)=>a.due_date.localeCompare(b.due_date));
  const progress=tasks.length?Math.round(done/tasks.length*100):0;
  return `<div class="work-item-trail"><button class="panel-link" data-nav="workitems">Work Items</button>${ico("chevron",14)}<span>${esc(w.name)}</span></div>
    <div class="work-detail-header card">
      <div class="work-detail-title"><span class="work-item-initial large" style="--work-item:${esc(w.color)}">${esc(initials(w.name))}</span>
        <div><span class="eyebrow">WORK ITEM / OVERVIEW</span><h1>${esc(w.name)}</h1><p>${esc(w.description||"Organize the tasks and outcomes of this Work Item.")}</p></div></div>
      <div class="work-detail-actions">${allowedEdit()?`<button class="btn primary" data-action="new-task">${ico("plus",16)} Create Task</button>
        <button class="btn" data-action="edit-work-item" data-id="${w.id}">Edit details</button>`:""}
        <button class="btn" data-action="open-work-board" data-id="${w.id}">${ico("workboard",16)} Open board</button>
        ${w.source_submission_id&&(allowedAdmin()||w.source_submitted_by===S.user.id)?`<button class="btn sm" data-action="form-open-source" data-id="${w.source_submission_id}">${ico("form",15)} Source response #${w.source_submission_id}</button>`:""}
       </div>
    </div>
    <div class="work-detail-layout">
      <section class="card work-detail-list">
        <div class="panel-header"><div><span class="tiny-overline">CONNECTED WORK</span><h3>Tasks <span class="count-chip">${tasks.length}</span></h3></div></div>
        ${tasks.length?`<div class="mini-tasks work-detail-tasks">${tasks.map(t=>`<div class="mini-task work-detail-task">
          <span class="work-detail-task-dot ${esc(t.status)}"></span>
          <div class="mini-task-name" data-action="edit-task" data-id="${t.id}"><strong>${esc(t.title)}</strong><span>${esc(cap(t.priority))} priority · ${esc(t.assignee_name||"Unassigned")}</span></div>
          ${badge(t.status)}${t.due_date?`<span class="mini-date">${esc(formatDate(t.due_date))}</span>`:""}
          <button class="work-open" data-action="edit-task" data-id="${t.id}" aria-label="View ${esc(t.title)}">${ico("chevron",16)}</button>
        </div>`).join("")}</div>`:empty("No tasks in this Work Item","Add a task to start moving this work forward.",primary("Create Task","new-task"))}
      </section>
      <aside class="work-detail-aside">
        <section class="card detail-progress-panel">
          <div class="tiny-overline">COMPLETION</div><div class="detail-progress-total"><strong>${progress}%</strong><span>complete</span></div>
          <div class="progress-track"><span style="width:${progress}%"></span></div><p>${done} of ${tasks.length} tasks finished</p>
          <div class="detail-status-line"><span>In progress</span><strong>${active}</strong></div>
          <div class="detail-status-line"><span>Open tasks</span><strong>${tasks.length-done}</strong></div>
        </section>
        <section class="card detail-next-panel"><span class="tiny-overline">NEXT UP</span><h3>Next deadline</h3>
          ${due.length?`<strong>${esc(due[0].title)}</strong><p>${esc(formatDate(due[0].due_date))}</p>`:`<p>Nothing scheduled yet.</p>`}
          <button class="panel-link" data-nav="calendar">Go to calendar ${ico("arrow",14)}</button>
        </section>
      </aside>
    </div>`;
}
function clientsPage(){
  const clients=S.data.clients;
  return titleRow(primary("New client","new-client"))+(clients.length?
    `<section class="card" style="overflow:auto"><table class="task-list" style="width:100%;min-width:520px"><thead><tr><th>Client</th><th>Email</th><th>Invoices</th><th></th></tr></thead><tbody>
    ${clients.map(c=>`<tr><td><div class="task-name">${esc(c.name)}</div><div class="task-sub">${esc(c.address||"No address")}</div></td>
    <td>${esc(c.email||"—")}</td><td>${S.data.invoices.filter(i=>i.client_id===c.id).length}</td>
    <td><button class="icon-action" data-action="edit-client" data-id="${c.id}" title="Edit client ${esc(c.name)}" aria-label="Edit client ${esc(c.name)}">${ico("edit",17)}</button></td></tr>`).join("")}</tbody></table></section>`:
    `<section class="card">${empty("No clients yet","Add a client to create their invoices.")}</section>`);
}
function invoicesPage(){
  const invoices=S.data.invoices;
  const total=invoices.reduce((a,i)=>a+(Number(i.total_cents)||0),0);
  const unpaid=invoices.filter(i=>i.status==="unpaid");
  const paid=invoices.filter(i=>i.status==="paid");
  const currency=invoices[0]?.currency||"EUR";
  return titleRow(primary("New invoice","new-invoice"))+`
  ${invoices.length?`<div class="invoice-summary-bar" aria-label="Invoice totals">
    <div>${ico("invoices",17)} <span>Invoiced</span> <strong>${esc(money(total,currency))}</strong></div>
    <div>${ico("calendar",17)} <span>Outstanding</span> <strong>${esc(money(unpaid.reduce((a,i)=>a+(Number(i.total_cents)||0),0),currency))}</strong></div>
    <div>${ico("check",17)} <span>Paid</span> <strong>${esc(money(paid.reduce((a,i)=>a+(Number(i.total_cents)||0),0),currency))}</strong></div>
  </div>`:""}
  <section class="card invoice-ledger"><div class="panel-header"><h3>All invoices <span class="count-chip">${invoices.length}</span></h3>
    <button class="icon-action" data-nav="clients" title="Manage clients" aria-label="Manage clients">${ico("clients",18)}</button></div>
  ${invoices.length?`<div class="invoice-table-wrap"><table class="task-list invoice-list"><thead><tr>
    <th>Invoice</th><th>Client</th><th>Issued</th><th>Due</th><th>Amount</th><th>Status</th><th><span class="sr-only">Actions</span></th></tr></thead><tbody>
    ${invoices.map(i=>`<tr><td class="task-name">${esc(i.invoice_number)}</td><td>${esc(i.client_name)}</td>
    <td>${esc(formatDate(i.issued_on))}</td><td>${esc(formatDate(i.due_on))}</td><td class="invoice-total">${esc(money(i.total_cents,i.currency))}</td>
    <td>${badge(i.status)}</td><td><div class="invoice-row-actions">
    <a class="icon-action" href="/api/invoices/${i.id}/pdf" download="${esc(i.invoice_number)}.pdf"
      title="Download PDF for ${esc(i.invoice_number)}" aria-label="Download PDF for ${esc(i.invoice_number)}">${ico("download",18)}</a>
    ${allowedEdit()?`<button class="icon-action" data-action="toggle-paid" data-id="${i.id}"
      title="${i.status==="paid"?"Mark unpaid":"Mark paid"}" aria-label="${i.status==="paid"?"Mark invoice "+esc(i.invoice_number)+" as unpaid":"Mark invoice "+esc(i.invoice_number)+" as paid"}">${ico(i.status==="paid"?"undo":"check",18)}</button>
    <button class="icon-action" data-action="send-invoice" data-id="${i.id}"
      title="Email invoice ${esc(i.invoice_number)}" aria-label="Email invoice ${esc(i.invoice_number)}">${ico("mail",18)}</button>`:""}
    </div></td></tr>`).join("")}</tbody></table></div>`:
    `<div class="work-empty">${empty("No invoices yet",S.data.clients.length?"Create your first invoice.":"Add a client to get started.")}${allowedEdit()?`<button class="btn primary invoice-empty-cta" data-action="new-invoice">${ico("plus",16)} ${S.data.clients.length?"Create invoice":"Add first client"}</button>`:""}</div>`}
  </section>`;
}
function teamPage(){
  const members=S.data.members;
  const myRole=S.workspaces.find(w=>w.id===S.wid)?.role||"viewer";
  return titleRow(allowedAdmin()?`<button class="btn primary" data-action="add-member">${ico("plus",16)} Add member</button>`:"")+`
  <details class="inline-help"><summary>${ico("info",16)} About team access</summary><p>Members need a local TaskAFDY account. Role changes take effect immediately. Removing a member unassigns their tasks.</p></details>
  <section class="card team-members">
    <div class="panel-header"><h3>Members <span class="count-chip">${members.length}</span></h3></div>
    <div class="team-list">${members.map(m=>{
      const canManage=allowedAdmin()&&m.id!==S.user.id&&(myRole==="owner"||!["owner","admin"].includes(m.role));
      const choices=myRole==="owner"?["owner","admin","member","viewer"]:["member","viewer"];
      return `<div class="team-row">
        <span class="avatar">${esc(initials(m.name))}</span>
        <div class="team-identity"><strong>${esc(m.name)}${m.id===S.user.id?" · You":""}</strong><span>${esc(m.email)}</span></div>
        ${canManage?`<label class="team-role-label"><span class="sr-only">Role for ${esc(m.name)}</span><select data-team-role="${m.id}" aria-label="Role for ${esc(m.name)}">
          ${choices.map(role=>`<option value="${role}" ${m.role===role?"selected":""}>${esc(cap(role))}</option>`).join("")}
        </select></label><button class="icon-action danger team-remove" data-action="team-remove" data-id="${m.id}" data-name="${esc(m.name)}" title="Remove ${esc(m.name)} from workspace" aria-label="Remove ${esc(m.name)} from workspace">${ico("trash",17)}</button>`:
        `<span class="badge team-readonly-role">${esc(cap(m.role))}</span>`}
      </div>`;
    }).join("")}</div>
  </section>`;
}
function settingsPage(){
  const w=S.workspaces.find(x=>x.id===S.wid);
  return titleRow("")+`<div class="settings-grid">
    <section class="card settings-card"><div class="eyebrow">WORKSPACE</div><h3>${esc(w?.name)}</h3>
      <p>Your role: ${esc(cap(w?.role))}</p>
      <button class="btn primary" data-action="new-workspace">${ico("plus",16)} Create workspace</button></section>
    <section class="card settings-card"><div class="eyebrow">APPEARANCE</div><h3>Appearance</h3>
      <button class="btn" data-action="theme">${ico(document.documentElement.dataset.theme==="dark"?"sun":"moon",17)} ${document.documentElement.dataset.theme==="dark"?"Light mode":"Dark mode"}</button></section>
    <section class="card settings-card"><div class="eyebrow">YOUR DATA</div><h3>Local data</h3><p>SQLite · <code>data/taskafdy.sqlite3</code></p>
      <details class="inline-help"><summary>${ico("info",15)} Backup guidance</summary><p>Back up this database before upgrading or moving computers. See BACKUPS.md for a verified restore procedure.</p></details>
      <a class="btn" href="${wid()}/export" download>${ico("download",16)} Export workspace (JSON)</a></section>
    <section class="card settings-card"><div class="eyebrow">ABOUT</div><h3>TaskAFDY v5.4 M3</h3><p>Local-first Work Management.</p>
      <details class="inline-help"><summary>${ico("info",15)} Mobile setup</summary><p>Phones on your network need HTTPS to install the PWA. See README for setup.</p></details></section>
  </div>`;
}
function calendarPage(){
  return titleRow(primary("Schedule event","new-event"))+`<section class="card">
    <div class="panel-header"><div class="calendar-heading"><button class="cal-nav" data-action="previous-month" aria-label="Previous month">‹</button>
      <h3 id="calendar-month">Month</h3><button class="cal-nav" data-action="next-month" aria-label="Next month">›</button></div>
      <button class="btn sm" data-action="current-month">Today</button></div><div id="calendar-grid"></div>
  </section>`;
}
function renderCalendar(){
  const m=S.month;
  $("#calendar-month").textContent=m.toLocaleDateString(undefined,{month:"long",year:"numeric"});
  const start=new Date(m.getFullYear(),m.getMonth(),1);
  const offset=(start.getDay()+6)%7;
  const dayNames=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"];
  let html=`<div class="calendar">${dayNames.map(x=>`<div class="cal-day-label">${x}</div>`).join("")}`;
  for(let i=0;i<42;i++){
    const d=new Date(start.getFullYear(),start.getMonth(),1-offset+i);
    const date=d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");
    const tasks=S.data.tasks.filter(t=>t.due_date===date);
    const events=S.data.events.filter(e=>e.start_at.slice(0,10)===date);
    html+=`<button class="cal-cell ${d.getMonth()===m.getMonth()?"":"outside"} ${date===today()?"today":""}" data-action="day" data-date="${date}" aria-label="${date}">
      <span class="cal-number">${d.getDate()}</span>
      ${tasks.slice(0,2).map(t=>`<span class="cal-pill">${ico("tasks",12)} ${esc(t.title)}</span>`).join("")}
      ${events.slice(0,2).map(e=>`<span class="cal-pill event">${ico("calendar",12)} ${esc(e.title)}</span>`).join("")}
      ${(tasks.length+events.length)>4?`<span class="muted" style="font-size:10px">+${tasks.length+events.length-4} more</span>`:""}</button>`;
  }
  $("#calendar-grid").innerHTML=html+"</div>";
}
let modalReturnFocus=null;
function modal(title,body,submit,submitText="Save",dangerButton=""){
  const root=$("#modal-root");
  if(!root.querySelector(".modal"))modalReturnFocus=document.activeElement;
  root.innerHTML=`<div class="modal-overlay" id="overlay">
    <div class="modal" tabindex="-1" role="dialog" aria-modal="true" aria-label="${esc(title)}">
      <div class="modal-head"><h2>${esc(title)}</h2><button class="circle-icon" data-action="close-modal" aria-label="Close">×</button></div>
      <form id="modal-form"><div class="modal-body">${body}
        <div class="modal-actions"><div>${dangerButton}</div><div style="display:flex;gap:7px">
        <button type="button" class="btn" data-action="close-modal">Cancel</button>
        <button class="btn primary" type="submit">${esc(submitText)}</button>
        </div></div></div>
      </form>
    </div></div>`;
  $("#modal-form").onsubmit=async ev=>{
    ev.preventDefault();
    if(typeof submit!=="function"){closeModal();return}
    const button=ev.target.querySelector("[type=submit]");button.disabled=true;
    try{
      const result=await submit(ev.target);
      closeModal();await refresh();
      if(typeof result?.nextModal==="function")result.nextModal();
      else toast("Saved successfully");
    }catch(e){logerr(e)}finally{button.disabled=false}
  };
  const dialog=root.querySelector(".modal");
  const focus=dialog.querySelector("input:not([disabled]),select:not([disabled]),textarea:not([disabled]),button:not([disabled])");
  (focus||dialog).focus();
  root.onkeydown=ev=>{
    if(ev.key!=="Tab")return;
    const candidates=[...dialog.querySelectorAll('button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),a[href],[tabindex]:not([tabindex="-1"])')]
      .filter(el=>!el.hidden&&el.getClientRects().length&&getComputedStyle(el).visibility!=="hidden");
    if(!candidates.length){ev.preventDefault();dialog.focus();return}
    const first=candidates[0],last=candidates[candidates.length-1];
    if(ev.shiftKey&&(document.activeElement===first||!dialog.contains(document.activeElement))){
      ev.preventDefault();last.focus();
    }else if(!ev.shiftKey&&(document.activeElement===last||!dialog.contains(document.activeElement))){
      ev.preventDefault();first.focus();
    }
  };
}
function closeModal(){
  const root=$("#modal-root");
  root.onkeydown=null;
  root.innerHTML="";
  const previous=modalReturnFocus;
  modalReturnFocus=null;
  if(previous?.isConnected&&typeof previous.focus==="function")previous.focus();
}
function input(name,label,value="",type="text",attrs=""){
  return `<div class="form-field"><label for="f-${name}">${esc(label)}</label><input id="f-${name}" type="${type}" name="${name}" value="${esc(value)}" ${attrs}></div>`;
}
function area(name,label,value=""){
  return `<div class="form-field"><label for="f-${name}">${esc(label)}</label><textarea id="f-${name}" name="${name}">${esc(value)}</textarea></div>`;
}
function select(name,label,choices,value="",attrs=""){
  return `<div class="form-field"><label for="f-${name}">${esc(label)}</label><select name="${name}" id="f-${name}" ${attrs}>${choices.map(([k,v])=>`<option value="${esc(k)}" ${String(value??"")===String(k)?"selected":""}>${esc(v)}</option>`).join("")}</select></div>`;
}
function values(form){return Object.fromEntries(new FormData(form).entries())}
async function saveRecord(kind,id,data){
  return await api(id?`/api/${kind}/${id}`:`${wid()}/${kind}`,{method:id?"PATCH":"POST",body:JSON.stringify(data)});
}
function deleteButton(kind,id){
  return id?`<button type="button" class="btn danger sm" data-action="delete-record" data-kind="${kind}" data-id="${id}">Delete</button>`:"";
}
function taskModal(id=null,prefStatus="todo",prefWorkItemId=null){
  const t=S.data.tasks.find(x=>x.id===id);
  if(t&&!allowedEdit())return toast("Read-only access","error");
  const items=[["","No Work Item"],...S.data.workItems.map(p=>[p.id,p.name])];
  const people=[["","Unassigned"],...S.data.members.map(m=>[m.id,m.name])];
  modal(t?"Edit Task":"Create Task",`
    ${input("title","Task title",t?.title||"","text",'required maxlength="180" placeholder="What needs to get done?"')}
    ${area("description","Description",t?.description||"")}
    <div class="grid2">
      ${select("work_item_id","Work Item",items,t?.work_item_id??prefWorkItemId??"")}
      ${select("assigned_to","Assignee",people,t?.assigned_to||"")}
      ${t?.process?`<div class="form-field"><label>Status</label><div class="muted">${esc(statuses[t.status]||t.status)} · controlled by process</div></div>`:select("status","Status",Object.entries(statuses),t?.status||prefStatus)}
      ${select("priority","Priority",Object.entries(priorities),t?.priority||"medium")}
    </div><div style="margin-top:15px">${input("due_date","Due date",t?.due_date||"","date")}</div>
    ${t?.source_submission_id&&(allowedAdmin()||t.source_submitted_by===S.user.id)?`<div class="fc-source">
      From internal form <button type="button" data-action="form-open-source" data-id="${t.source_submission_id}">Open response #${t.source_submission_id}</button></div>`:""}
    ${t?.process?`<div class="small-note" style="margin-top:9px">${ico("workflows",15)} <strong>${esc(t.process.process_name)}</strong> · v${t.process.version} · ${esc(t.process.step_title)}
      <button type="button" class="btn sm" data-action="process-view" data-id="${t.process.instance_id}">History</button></div>`:""}
    ${t?.process?`<div class="small-note">Use Process → Complete step or Approve / Reject to advance this task.</div>`:""}
    ${id?`<div id="task-extras" class="task-extras"><div class="loading-text">Loading checklist and conversation…</div></div>`:""}
  `,form=>saveRecord("tasks",id,values(form)),"Save task",t?.process?"":deleteButton("tasks",id));
  if(id)loadTaskExtras(id);
}
async function loadTaskExtras(id){
  const container=$("#task-extras");
  if(!container)return;
  try{
    const [checklist,comments]=await Promise.all([
      api(`/api/tasks/${id}/checklist`),api(`/api/tasks/${id}/comments`)]);
    if(!$("#task-extras"))return;
    const completed=checklist.filter(x=>x.done).length;
    $("#task-extras").innerHTML=`<div class="task-extra-heading"><h3>Checklist</h3><span>${completed}/${checklist.length} done</span></div>
      ${checklist.length?`<div class="checklist-track"><span style="width:${completed/checklist.length*100}%"></span></div>`:""}
      <div class="checklist-list">${checklist.map(c=>`<div class="checklist-row">
        <input type="checkbox" data-check-id="${c.id}" data-task-id="${id}" ${c.done?"checked":""} ${!allowedEdit()?"disabled":""} aria-label="Complete ${esc(c.label)}">
        <span class="${c.done?"checked":""}">${esc(c.label)}</span>
        ${allowedEdit()?`<button type="button" class="inline-remove" data-action="remove-check" data-id="${c.id}" data-task="${id}" title="Remove checklist item">×</button>`:""}</div>`).join("")}</div>
      ${allowedEdit()?`<div class="inline-add"><input id="new-check-label" type="text" placeholder="Add checklist item…" maxlength="200" aria-label="New checklist item">
         <button class="btn sm" type="button" data-action="add-check" data-task="${id}">＋ Add</button></div>`:""}
      <div class="task-extra-heading comments-heading"><h3>Discussion</h3><span>${comments.length} comment${comments.length===1?"":"s"}</span></div>
      <div class="comments-list">${comments.length?comments.map(c=>`<div class="comment-row"><span class="avatar mini">${esc(initials(c.author))}</span>
        <div><div class="comment-meta"><strong>${esc(c.author)}</strong><small>${esc(c.created_at?.slice(0,16))}</small></div>
        <p>${esc(c.body)}</p></div>
        ${(allowedEdit()&&(c.user_id===S.user.id||allowedAdmin()))?`<button type="button" class="inline-remove" data-action="remove-comment" data-id="${c.id}" data-task="${id}" title="Delete comment">×</button>`:""}
       </div>`).join(""):"<p class='small-note'>No comments yet. Start a conversation.</p>"}</div>
      ${allowedEdit()?`<div class="inline-add"><input id="new-comment-body" type="text" placeholder="Write a comment…" maxlength="2000" aria-label="Write comment">
        <button class="btn sm" type="button" data-action="add-comment" data-task="${id}">Post</button></div>`:""}`;
  }catch(e){container.innerHTML=`<div class="small-note">Could not load task details: ${esc(e.message)}</div>`}
}
function workItemModal(id=null){
  if(!allowedEdit())return toast("Read-only access","error");
  const item=S.data.workItems.find(x=>x.id===id);
  modal(id?"Edit Work Item":"Create Work Item",`
    ${input("name","Work Item name",item?.name||"","text",'required maxlength="120" placeholder="e.g. Customer onboarding"')}
    ${area("description","What needs to be accomplished?",item?.description||"")}
    ${input("color","Work Item accent",item?.color||"#009FE3","color")}
  `,async form=>{
    const result=await saveRecord("work-items",id,values(form));
    S.activeWorkItemId=id||result.id;
    S.view="workitem";
  },id?"Save Changes":"Create Work Item",deleteButton("work-items",id));
}
function clientModal(id=null){
  const c=S.data.clients.find(x=>x.id===id);
  modal(id?"Edit client":"Add client",`
    ${input("name","Client name",c?.name||"","text",'required maxlength="160"')}
    ${input("email","Email address",c?.email||"","email")}
    ${area("address","Billing address",c?.address||"")}
  `,form=>saveRecord("clients",id,values(form)),"Save client",deleteButton("clients",id));
}
function eventModal(id=null,startDate=today()){
  const ev=S.data.events.find(x=>x.id===id);
  const start=ev?.start_at?.slice(0,16)||`${startDate}T09:00`;
  const end=ev?.end_at?.slice(0,16)||`${startDate}T10:00`;
  modal(id?"Edit event":"Schedule event",`
    ${input("title","Event title",ev?.title||"","text",'required maxlength="180"')}
    <div class="grid2">${input("start_at","Start",start,"datetime-local",'required')}
      ${input("end_at","End",end,"datetime-local",'required')}</div>
    ${area("notes","Notes",ev?.notes||"")}
  `,form=>saveRecord("events",id,values(form)),"Save event",deleteButton("events",id));
}
function invoiceModal(){
  const clients=S.data.clients;
  if(!clients.length){
    S.view="clients";render();
    clientModal();
    toast("Add a client to start an invoice");
    return;
  }
  let due=new Date();due.setDate(due.getDate()+14);
  const d=due.getFullYear()+"-"+String(due.getMonth()+1).padStart(2,"0")+"-"+String(due.getDate()).padStart(2,"0");
  modal("Create invoice",`
    <div class="grid2">${select("client_id","Bill to",clients.map(c=>[c.id,c.name]),clients[0].id,'required')}
      ${select("currency","Currency",["EUR","USD","GBP","CAD","AUD","INR"].map(x=>[x,x]),"EUR")}</div>
    <div class="grid2" style="margin-top:15px">${input("issued_on","Issue date",today(),"date","required")}
      ${input("due_on","Due date",d,"date","required")}</div>
    <div style="margin-top:19px"><label>Line items</label><div id="invoice-lines"></div>
      <button class="btn sm" type="button" data-action="add-line">＋ Add line</button></div>
    <div class="invoice-summary"><strong>Total</strong><strong id="invoice-total">€0.00</strong></div>
    <div style="margin-top:17px">${area("notes","Notes (optional)","")}</div>
  `,async form=>{
    const lines=[...form.querySelectorAll(".invoice-line")].map(row=>({
      description:row.querySelector(".line-desc").value,qty:row.querySelector(".line-qty").value,
      unit_price:row.querySelector(".line-price").value
    }));
    const data={...values(form),items:lines};
    await saveRecord("invoices",null,data);
  },"Create invoice");
  appendLine();
}
function appendLine(){
  const container=$("#invoice-lines");if(!container)return;
  const row=document.createElement("div");row.className="invoice-line";
  row.innerHTML=`<input class="line-desc" placeholder="Item / description" aria-label="Description" required maxlength="180">
    <input class="line-qty" type="number" min=".01" step=".01" value="1" aria-label="Quantity" required>
    <input class="line-price" type="number" min="0" step=".01" value="0" aria-label="Unit price" required>
    <button class="icon-action danger" type="button" title="Remove line item" aria-label="Remove line item" data-action="remove-line">${ico("trash",16)}</button>`;
  container.append(row);updateInvoiceTotal();
}
function updateInvoiceTotal(){
  const rows=[...document.querySelectorAll(".invoice-line")];
  const num=rows.reduce((sum,row)=>sum+(Number(row.querySelector(".line-qty").value)||0)*(Number(row.querySelector(".line-price").value)||0),0);
  const currency=$("#f-currency")?.value||"EUR";
  const t=$("#invoice-total");if(t)t.textContent=money(Math.round(num*100),currency);
}
function addMemberModal(){
  modal("Add workspace member",`
    <p class="small-note">The person must already have a local TaskAFDY account on this server.</p>
    ${input("email","Member's email","","email",'required')}
    ${select("role","Workspace role",[["member","Member — create and edit"],["viewer","Viewer — read only"],["admin","Admin — manage members"]],"member")}
  `,form=>api(`${wid()}/members`,{method:"POST",body:JSON.stringify(values(form))}),"Add member");
}
function newWorkspaceModal(){
  modal("New workspace",`${input("name","Workspace name","","text",'required maxlength="100"')}`,async form=>{
    const w=await api("/api/workspaces",{method:"POST",body:JSON.stringify(values(form))});
    S.workspaces.push(w);S.wid=w.id;localStorage.setItem("taskafdy_wid",S.wid);
  },"Create workspace");
}
async function updateTaskStatus(id,status){
  const t=S.data.tasks.find(x=>x.id===id);if(!t)return;
  if(t.process){
    if(status==='done'){await processViewModal(t.process.instance_id);return;}
    throw Error('Change process-linked task status through the process controls');
  }
  await saveRecord("tasks",id,{title:t.title,description:t.description,work_item_id:t.work_item_id,assigned_to:t.assigned_to,status,priority:t.priority,due_date:t.due_date});
  await refresh();toast("Task moved to "+statuses[status]);
}
async function handleClick(ev){
  const target=ev.target.closest("[data-action],[data-nav],[data-auth]");
  if(!target)return;
  if(target.dataset.action==="close-palette" && ev.target!==target)return;
  if(target.dataset.nav){
    if(target.dataset.nav==="datasetup"&&allowedAdmin())await loadDataSetup();
    if(S.view==="formbuilder"&&S.formsState?.dirty){
      fbCapture();
      if(!confirm("Leave Form Builder? You have unsaved changes."))return;
    }
    document.querySelector(".sidebar")?.classList.remove("open");
    document.querySelector("#menu-overlay")?.classList.remove("show");
    document.querySelector(".mobile-quick-sheet")?.classList.remove("open");
    document.querySelector(".mobile-sheet-backdrop")?.classList.remove("open");
    if(S.view==="workflows"&&S.managedFormId&&target.dataset.nav!=="workflows"&&typeof wfLeaveManaged==="function"){
      if(!wfLeaveManaged())return;
    }
    if(target.dataset.nav==="workflows" && S.managedFormId && typeof wfLeaveManaged==="function"){
      if(!wfLeaveManaged())return;
    }
    S.view=target.dataset.nav;S.search="";S.filter="all";render();return;
  }
  if(target.dataset.auth){renderAuth(target.dataset.auth==="register");return}
  const action=target.dataset.action;
  if(action!=="quick-add"&&action!=="close-quick-add"){
    document.querySelector(".mobile-quick-sheet")?.classList.remove("open");
    document.querySelector(".mobile-quick-sheet")?.setAttribute("aria-hidden","true");
    document.querySelector(".mobile-sheet-backdrop")?.classList.remove("open");
    document.querySelector(".mobile-create-fab")?.setAttribute("aria-expanded","false");
  }
  const id=Number(target.dataset.id);
  try{
    if(action?.startsWith("ds-")){await dataSetupClick(target);return}
    if(action?.startsWith("wf-")){await workflowClick(target);return}
    if(action?.startsWith("form-")){await formClick(target);return}
    switch(action){
      case "quick-add":{
        const sheet=document.querySelector(".mobile-quick-sheet");
        const backdrop=document.querySelector(".mobile-sheet-backdrop");
        const open=!sheet?.classList.contains("open");
        sheet?.classList.toggle("open",open);
        backdrop?.classList.toggle("open",open);
        sheet?.setAttribute("aria-hidden",String(!open));
        document.querySelector(".mobile-create-fab")?.setAttribute("aria-expanded",String(open));
        if(open)sheet?.querySelector(".mobile-sheet-close")?.focus();
        break;
      }
      case "close-quick-add":
        document.querySelector(".mobile-quick-sheet")?.classList.remove("open");
        document.querySelector(".mobile-quick-sheet")?.setAttribute("aria-hidden","true");
        document.querySelector(".mobile-sheet-backdrop")?.classList.remove("open");
        document.querySelector(".mobile-create-fab")?.setAttribute("aria-expanded","false");
        document.querySelector(".mobile-create-fab")?.focus();
        break;
      case "board-lane":S.mobileBoardLane=target.dataset.status;render();break;
      case "menu":$("#sidebar").classList.add("open");$("#menu-overlay").classList.add("show");document.querySelectorAll('[data-action="menu"]').forEach(el=>el.setAttribute("aria-expanded","true"));break;
      case "close-menu":$("#sidebar").classList.remove("open");$("#menu-overlay").classList.remove("show");document.querySelectorAll('[data-action="menu"]').forEach(el=>el.setAttribute("aria-expanded","false"));break;
      case "theme":theme(document.documentElement.dataset.theme==="dark"?"light":"dark");render();break;
      case "logout":await api("/api/auth/logout",{method:"POST",body:"{}"});renderAuth(false);break;
      case "process-new":processEditModal();break;
      case "process-edit":processEditModal(id);break;
      case "process-publish":{
        const d=S.data.processDefinitions.find(x=>x.id===id);
        if(!d||!allowedAdmin())break;
        const check=await api(`${wid()}/process-definitions/${id}/impact`);
        if(!check.valid)throw Error(`Cannot publish: ${check.blockers.join('; ')}`);
        if(!confirm(`Publish ${d.draft.name} as version ${(d.published_version||0)+1}? ${check.bound_forms.length} attached form(s), ${check.active_instances} running instance(s) retained on their original versions.`))break;
        await api(`${wid()}/process-definitions/${id}/publish`,{method:"POST",body:JSON.stringify({expected_revision:d.draft_revision})});
        await refresh();toast("Process version published");break;
      }
      case "process-start":{
        if(!allowedEdit())break;
        S.processStartKeys=S.processStartKeys||{};
        const key=S.processStartKeys[id]||(S.processStartKeys[id]=crypto.randomUUID());
        target.disabled=true;
        try{
          const result=await api(`${wid()}/process-instances`,{method:"POST",body:JSON.stringify({definition_id:id,idempotency_key:key})});
          delete S.processStartKeys[id];
          await refresh();toast(`Process #${result.id} started · Task #${result.task_id}`);
        }finally{target.disabled=false}
        break;
      }
      case "process-view":await processViewModal(id);break;
      case "process-fill-form":await processFillFormModal(id);break;
      case "process-advance":await processAdvance(id,target.dataset.decision);break;
      case "process-complete-task":{
        const taskId=Number(target.dataset.taskId);
        await api(`${wid()}/process-instances/${id}/task-completions`,{method:'POST',body:JSON.stringify({task_id:taskId})});
        await refresh();toast('Linked task completed');await processViewModal(id);break;
      }
      case "process-reassign":{
        if(!allowedAdmin())break;
        const candidates=(S.data.members||[]).filter(m=>m.role!=="viewer");
        const chosen=prompt(`Reassign to workspace user ID:\n${candidates.map(m=>`${m.id}: ${m.name}`).join('\n')}`);
        if(chosen===null)break;
        if(!/^\d+$/.test(chosen)||!candidates.some(x=>x.id===Number(chosen)))throw Error('Choose a listed member ID');
        await api(`${wid()}/process-instances/${id}/reassign`,{method:"POST",body:JSON.stringify({assignee_id:Number(chosen)})});
        await refresh();toast('Process step reassigned');await processViewModal(id);break;
      }
      case "process-cancel":{
        if(!allowedAdmin())break;
        const reason=prompt('Reason for cancelling this process');
        if(reason===null)break;
        if(!reason.trim())throw Error('Cancellation reason required');
        await api(`${wid()}/process-instances/${id}/cancel`,{method:"POST",body:JSON.stringify({reason})});
        await refresh();toast('Process cancelled');await processViewModal(id);break;
      }
      case "new-task":taskModal(null,target.dataset.status||"todo",
          ["workitem","workboard"].includes(S.view)?S.activeWorkItemId:null);break;
      case "complete-task":
        if(!allowedEdit())break;
        await updateTaskStatus(id,"done");break;
      case "refresh-workspaces":{
        const me=await api("/api/me");
        S.workspaces=me.workspaces;S.user=me.user;
        if(!S.workspaces.some(w=>w.id===S.wid))S.wid=S.workspaces[0]?.id;
        await refresh();toast("Workspace list updated");break;
      }
      case "load-sample":
        if(!confirm("Load example Work Items and tasks into this empty workspace? You can delete them any time."))break;
        await api(`${wid()}/sample`,{method:"POST",body:"{}"});
        await refresh();toast("Sample workspace loaded");break;
      case "add-check":{
        const field=$("#new-check-label");
        const label=field?.value?.trim();
        if(!label){field?.focus();break}
        await api(`/api/tasks/${Number(target.dataset.task)}/checklist`,{method:"POST",body:JSON.stringify({label})});
        await loadTaskExtras(Number(target.dataset.task));break}
      case "remove-check":
        await api(`/api/tasks/${Number(target.dataset.task)}/checklist/${id}`,{method:"DELETE",body:"{}"});
        await loadTaskExtras(Number(target.dataset.task));break;
      case "add-comment":{
        const field=$("#new-comment-body");
        const body=field?.value?.trim();
        if(!body){field?.focus();break}
        await api(`/api/tasks/${Number(target.dataset.task)}/comments`,{method:"POST",body:JSON.stringify({body})});
        await loadTaskExtras(Number(target.dataset.task));break}
      case "remove-comment":
        await api(`/api/tasks/${Number(target.dataset.task)}/comments/${id}`,{method:"DELETE",body:"{}"});
        await loadTaskExtras(Number(target.dataset.task));break;
      case "palette":openPalette();break;
      case "close-palette":closePalette();break;
      case "palette-nav":S.view=target.dataset.value;closePalette();render();break;
      case "palette-task":closePalette();S.view="tasks";render();taskModal(id);break;
      case "edit-task":taskModal(id);break;
      case "new-work-item":workItemModal();break;
      case "edit-work-item":workItemModal(id);break;
      case "open-work-item":
        if(!S.data.workItems.some(w=>w.id===id))break;
        S.activeWorkItemId=id;S.view="workitem";render();break;
      case "open-work-board":
        S.activeWorkItemId=id;S.view="workboard";S.search="";S.filter="all";render();break;
      case "new-client":clientModal();break;
      case "edit-client":clientModal(id);break;
      case "new-event":eventModal();break;
      case "edit-event":eventModal(id);break;
      case "new-invoice":invoiceModal();break;
      case "add-member":addMemberModal();break;
      case "personal-scope":{
        const next=target.dataset.scope;
        if(!["mine","all","unassigned"].includes(next))break;
        if(target.dataset.kind==="day")S.myDayScope=next;
        else S.myTaskScope=next;
        render();break;
      }
      case "team-remove":{
        const member=S.data.members.find(m=>m.id===id);
        if(!member||!confirm(`Remove ${member.name} from this workspace? Assigned tasks will be unassigned. Form workflows referencing this person must be reassigned first.`))break;
        await api(`${wid()}/members/${id}`,{method:"DELETE",body:"{}"});
        await refresh();toast("Member access removed");break;
      }
      case "new-workspace":newWorkspaceModal();break;
      case "add-line":appendLine();break;
      case "remove-line":if(document.querySelectorAll(".invoice-line").length>1){target.closest(".invoice-line").remove();updateInvoiceTotal()}break;
      case "close-modal":closeModal();break;
      case "delete-record":
        if(!confirm(`Delete this ${target.dataset.kind==="work-items"?"Work Item":target.dataset.kind.slice(0,-1)}? This cannot be undone.`))break;
        await api(`/api/${target.dataset.kind}/${id}`,{method:"DELETE",body:"{}"});
        if(target.dataset.kind==="work-items"&&S.activeWorkItemId===id){S.activeWorkItemId=null;S.view="workitems"}
        closeModal();await refresh();toast("Deleted");break;
      case "toggle-paid":
        const invoice=S.data.invoices.find(i=>i.id===id);
        await api(`/api/invoices/${id}`,{method:"PATCH",body:JSON.stringify({status:invoice.status==="paid"?"unpaid":"paid"})});
        await refresh();toast("Invoice updated");break;
      case "send-invoice":
        if(!confirm("Email this PDF invoice to the client using your configured SMTP account?"))break;
        await api(`/api/invoices/${id}/send`,{method:"POST",body:"{}"});
        await refresh();toast("Invoice emailed successfully");break;
      case "task-mode":S.mode=target.dataset.mode;render();break;
      case "previous-month":S.month=new Date(S.month.getFullYear(),S.month.getMonth()-1,1);renderCalendar();break;
      case "next-month":S.month=new Date(S.month.getFullYear(),S.month.getMonth()+1,1);renderCalendar();break;
      case "current-month":S.month=new Date(new Date().getFullYear(),new Date().getMonth(),1);renderCalendar();break;
      case "day":if(allowedEdit())eventModal(null,target.dataset.date);break;
    }
  }catch(e){logerr(e)}
}
document.addEventListener("click",handleClick);
document.addEventListener("change",async ev=>{
  const t=ev.target;
  try{
    if(t.id==="workspace-picker"){S.wid=Number(t.value);S.activeWorkItemId=null;S.workflowDraft=null;S.workflowSelected=null;S.workflowPreview=null;S.managedFormId=null;S.automationConnectionState=null;S.formsState=fbInitial();S.view="overview";localStorage.setItem("taskafdy_wid",S.wid);await refresh()}
    if(t.id==="task-filter"){S.filter=t.value;render()}
    if(t.dataset.teamRole){
      const id=Number(t.dataset.teamRole);
      if(!confirm("Change this member's role to "+cap(t.value)+"?")){render();return}
      await api(`${wid()}/members/${id}`,{method:"PATCH",body:JSON.stringify({role:t.value})});
      await refresh();toast("Team role updated");
    }
    if(t.id==="workitem-filter"){S.activeWorkItemId=t.value?Number(t.value):null;render()}
    if(t.dataset.taskStatus){await updateTaskStatus(Number(t.dataset.taskStatus),t.value)}
    if(t.dataset.checkId){await api(`/api/tasks/${Number(t.dataset.taskId)}/checklist/${Number(t.dataset.checkId)}`,{
      method:"PATCH",body:JSON.stringify({done:t.checked})});await loadTaskExtras(Number(t.dataset.taskId))}
    if(t.id==="f-currency")updateInvoiceTotal();
    if(t.closest("#workflow-editor"))workflowChange(ev);
  }catch(e){logerr(e)}
});
document.addEventListener("input",ev=>{
  if(ev.target.id==="task-search"){
    S.search=ev.target.value;
    // Keep focus and cursor in the input when re-rendering filtered board.
    const pos=ev.target.selectionStart;render();const search=$("#task-search");search?.focus();search?.setSelectionRange(pos,pos);
  }
  if(ev.target.id==="work-item-search"){
    S.workItemSearch=ev.target.value;
    const pos=ev.target.selectionStart;render();const field=$("#work-item-search");field?.focus();field?.setSelectionRange(pos,pos);
  }
  if(ev.target.matches(".line-qty,.line-price"))updateInvoiceTotal();
  if(ev.target.id==="palette-search")renderPaletteResults(ev.target.value);
});
document.addEventListener("dragstart",ev=>{
  const card=ev.target.closest(".board-card[data-task]");
  if(card&&allowedEdit()){ev.dataTransfer.setData("text/plain",card.dataset.task);ev.dataTransfer.effectAllowed="move"}
});
document.addEventListener("dragover",ev=>{
  const col=ev.target.closest("[data-drop]");
  if(col&&allowedEdit()){ev.preventDefault();ev.dataTransfer.dropEffect="move"}
});
document.addEventListener("drop",async ev=>{
  const col=ev.target.closest("[data-drop]");
  if(!col||!allowedEdit())return;
  ev.preventDefault();
  const id=Number(ev.dataTransfer.getData("text/plain"));if(!id)return;
  try{await updateTaskStatus(id,col.dataset.drop)}catch(e){logerr(e)}
});
document.addEventListener("keydown",ev=>{
  if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==="k"){ev.preventDefault();if(S.user)openPalette();return}
  if(ev.key==="Escape"){
    if(document.querySelector(".mobile-quick-sheet.open")){
      document.querySelector(".mobile-quick-sheet")?.classList.remove("open");
      document.querySelector(".mobile-quick-sheet")?.setAttribute("aria-hidden","true");
      document.querySelector(".mobile-sheet-backdrop")?.classList.remove("open");
      document.querySelector(".mobile-create-fab")?.setAttribute("aria-expanded","false");
      document.querySelector(".mobile-create-fab")?.focus();
    }
    closeModal();closePalette();return;
  }
  if(ev.key.toLowerCase()==="n"&&!ev.ctrlKey&&!ev.metaKey&&S.user&&allowedEdit()&&!["INPUT","TEXTAREA","SELECT"].includes(document.activeElement?.tagName)&&!$("#modal-form")&&!$("#palette-search")){ev.preventDefault();taskModal()}
});
function closePalette(){const root=$("#palette-root");if(root)root.innerHTML=""}
function openPalette(){
  if(!S.user)return;
  closeModal();
  $("#palette-root").innerHTML=`<div class="palette-overlay" data-action="close-palette"><div class="palette-box" role="dialog" aria-modal="true" aria-label="Search workspace">
    <div class="palette-search-row"><span>⌕</span><input id="palette-search" placeholder="Search pages and tasks…" autocomplete="off" aria-label="Search">
    <kbd>ESC</kbd></div><div id="palette-results"></div><div class="palette-footer">Navigate your workspace quickly · Ctrl / ⌘ K</div></div></div>`;
  $("#palette-search").focus();
  renderPaletteResults("");
}
function renderPaletteResults(query){
  const root=$("#palette-results");if(!root)return;
  const q=query.toLowerCase().trim();
  const pages=Object.entries(views).filter(([key,a])=>!["workitem","formfill","formsubmissions"].includes(key)&&(allowedAdmin()||!["admin","workflows","formbuilder"].includes(key))&&(!q||a[0].toLowerCase().includes(q)));
  const tasks=S.data.tasks.filter(t=>!q||[t.title,t.work_item_name||""].some(x=>x.toLowerCase().includes(q))).slice(0,8);
  root.innerHTML=`${pages.length?`<div class="palette-group">PAGES</div>${pages.slice(0,7).map(([key,label])=>`
    <button class="palette-item" data-action="palette-nav" data-value="${key}"><span class="palette-item-icon">${ico(key,17)}</span><span>${esc(label[0])}</span><small>↗</small></button>`).join("")}`:""}
    ${tasks.length?`<div class="palette-group">TASKS</div>${tasks.map(t=>`
    <button class="palette-item" data-action="palette-task" data-id="${t.id}"><span class="palette-item-icon">☑</span><span>${esc(t.title)}</span><small>${esc(t.work_item_name||"Task")}</small></button>`).join("")}`:""}
    ${!pages.length&&!tasks.length?`<div class="empty"><p>No matching pages or tasks.</p></div>`:""}`;
}
init();


// v4.4 Data Setup: workspace-scoped, administrator-only collection configuration.
let DS={pages:[],collections:[],settings:{retention_days:365,approval_required:0},selected:null,records:[],audit:[],sharepoint:{connections:[],outbox:[],configured:false},mirrorData:{mirrors:[],runs:[]},formMirrorData:{mirrors:[],runs:[]},operations:null,jobs:[],webhooks:[],webhookEvents:[],outgoing:[],deliveries:[],sources:[],sourceRuns:[]};
async function loadDataSetup(){
  const data=await api(`${wid()}/data-setup`);
  DS.collections=data.collections;
  DS.pages=(await api(`${wid()}/data-builder`)).pages;
  DS.settings=data.settings;
  if(DS.selected&&!DS.collections.some(x=>x.id===DS.selected))DS.selected=null;
  if(DS.selected)DS.records=await api(`${wid()}/data-setup/${DS.selected}/records`);
  DS.audit=await api(`${wid()}/governance-audit`);
  DS.sharepoint=await api(`${wid()}/sharepoint`);
  DS.mirrorData=await api(`${wid()}/sharepoint/mirrors`);
  DS.formMirrorData=await api(`${wid()}/sharepoint/form-mirrors`);
  DS.operations=await api(`${wid()}/operations/readiness`);
  DS.jobs=await api(`${wid()}/workflow-jobs`);
  DS.webhooks=await api(`${wid()}/webhooks`);
  DS.outgoing=await api(`${wid()}/outgoing-hooks`);
  DS.deliveries=await api(`${wid()}/outgoing-deliveries`);
  DS.sources=await api(`${wid()}/integration-sources`);
  DS.sourceRuns=DS.sources.length?await api(`${wid()}/integration-sources/${DS.sources[0].id}/runs`):[];
}
function dataSetupPage(){
  const c=DS.collections.find(x=>x.id===DS.selected);
  return titleRow(`<button class="btn primary" data-action="ds-builder">＋ New page or form</button> <button class="btn" data-action="ds-new">＋ New collection</button>`)+`
  <div class="settings-grid">
    <section class="card settings-card"><div class="eyebrow">DATABASE</div>
      <h3>Data Setup</h3><p>SQLite workspace storage · Configure typed collections without SQL access.</p>
      <p>Database location is controlled by the server operator through TASKAFDY_DB, not by browser users.</p>
      <label>Retention policy (days; no automatic deletion)</label>
      <input id="ds-retention" type="number" min="30" max="36500" value="${Number(DS.settings.retention_days||365)}">
      <label><input id="ds-approval" type="checkbox" ${DS.settings.approval_required?"checked":""}> Require approval before workflow publication</label>
      <button class="btn" data-action="ds-settings">Save data settings (owner only)</button>
      <button class="btn" data-action="ds-audit-check">Verify audit integrity</button>
    </section>
    <section class="card settings-card"><div class="eyebrow">OPERATIONS</div>
      <h3>Local operational readiness</h3>
      <p>Database and audit: <strong>${DS.operations?.database_integrity?"Healthy":"Needs attention"}</strong>.
       Status: <strong>${esc(DS.operations?.status||"not checked")}</strong>.</p>
      <p>Queued workflows: ${Number(DS.operations?.workflow_jobs?.pending||0)};
       retrying: ${Number(DS.operations?.workflow_jobs?.retry||0)};
       dead: ${Number(DS.operations?.workflow_jobs?.dead||0)};
       expired leases: ${Number(DS.operations?.workflow_jobs?.expired_leases||0)}.</p>
      <p>Form sync conflicts: ${Number(DS.operations?.integration_failures?.form_sync_conflicts||0)};
       failed form sync runs: ${Number(DS.operations?.integration_failures?.form_sync_runs||0)}.</p>
      ${(DS.operations?.warnings||[]).map(w=>`<p class="muted">${esc(w)}</p>`).join("")}
      <p class="muted">This is an operational status check, not production certification. Backups and live Microsoft 365 tests require separate verification.</p>
      <button class="btn" data-action="ds-ops-check">Refresh status</button>
    </section>

    <section class="card settings-card"><div class="eyebrow">COLLECTIONS</div>
      <h3>Managed collections</h3>
      <p>New Pages are automatically backed by a managed collection. Forms use existing versioned submission storage.</p>
      ${DS.pages.map(p=>`<span style="display:inline-flex;gap:5px;margin:4px"><button class="btn" data-action="ds-open-page" data-id="${p.id}">${esc(p.name)} ${p.archived_at?"(archived)":""}</button>${!p.archived_at?`<button class="btn" data-action="ds-page-roles" data-id="${p.id}">Access</button>`:""}</span>`).join(" ")}
      ${DS.collections.map(x=>`<button class="btn" data-action="ds-select" data-id="${x.id}">${esc(x.name)} · ${x.records} records ${x.archived_at?"(archived)":""}</button>`).join(" ")||"<p>No collections yet.</p>"}
    </section>
  </div>
  ${c?`<section class="card settings-card"><h3>${esc(c.name)} <small>(${esc(c.slug)})</small></h3>
      <p>${c.fields.map(f=>esc(f.label)+" · "+esc(f.type)).join(" / ")}</p>
      ${!c.archived_at?`<button class="btn" data-action="ds-add-column">＋ Add column</button><button class="btn" data-action="ds-edit">Edit schema (advanced)</button>
      <button class="btn" data-action="ds-record">＋ New record</button>
      <button class="btn danger" data-action="ds-archive">Archive collection</button>`:"<p>Archived; records retained read-only.</p>"}
      <div style="overflow:auto"><table><thead><tr><th>ID</th>${c.fields.map(f=>`<th>${esc(f.label)}</th>`).join("")}<th>Actions</th></tr></thead><tbody>
      ${DS.records.map(r=>`<tr><td>${r.id}</td>${c.fields.map(f=>`<td>${esc(String(r.values[f.key]??""))}</td>`).join("")}
      <td>${c.archived_at?"":`<button class="btn" data-action="ds-record" data-id="${r.id}">Edit</button>`}</td></tr>`).join("")}
      </tbody></table></div></section>`:""}
  <section class="card settings-card"><div class="eyebrow">MICROSOFT 365</div><h3>SharePoint &amp; Excel connections</h3>
    <p>Export submitted form responses to SharePoint Lists or tables in Excel workbooks stored in SharePoint. Configure Microsoft Graph authentication on the server; Excel workbook endpoints require delegated access.</p>
    <p>Microsoft Graph: <strong>${DS.sharepoint.configured?"Configured on server":"Not configured"}</strong> · Mode: ${esc(DS.sharepoint.auth?.mode||"unknown")}</p><p>Excel workbook synchronization requires delegated OAuth. Tokens are not displayed in this interface.</p>
    <button class="btn" data-action="ds-sharepoint-add">＋ Configure connection</button>
    <button class="btn" data-action="ds-sharepoint-sync">Sync queued responses</button>
    ${DS.sharepoint.connections.map(x=>`<p>${esc(x.kind==="list"?"SharePoint List":"Excel table")} · Form #${x.form_id} · ${x.enabled?"Enabled":"Disabled"} · ${esc(x.kind==="list"?x.list_id:x.table_name)}</p>`).join("")||"<p>No connections configured.</p>"}
    <h4>Recent form exports</h4>${DS.sharepoint.outbox.slice(0,20).map(x=>`<p>#${x.submission_id}: ${esc(x.kind)} · ${esc(x.status)} · ${esc(x.error||"")}${x.remote_url?` · <a href="${esc(x.remote_url)}" target="_blank" rel="noopener noreferrer">Open in SharePoint</a>`:""}</p>`).join("")||"<p>No queued responses.</p>"}
    <h4>Two-way Data Setup collection synchronization</h4>
    <p>Synchronize configured record fields in both directions. Requires a unique TaskAFDYKey column on each remote List or Excel table. Simultaneous edits are held for manual resolution; deletion is never automatic.</p>
    <button class="btn" data-action="ds-mirror-add">＋ Add two-way collection sync</button>
    ${DS.mirrorData.mirrors.map(m=>`<div class="setting-row"><strong>${esc(DS.collections.find(c=>c.id===m.collection_id)?.name||"Collection #"+m.collection_id)}</strong>
      · ${m.kind==="list"?"SharePoint List":"Excel table"} · ${m.enabled?"Enabled":"Disabled"}
      <div><button class="btn" data-action="ds-mirror-sync" data-id="${m.id}">Sync now</button>
      <button class="btn" data-action="ds-mirror-conflicts" data-id="${m.id}">View conflicts</button>
      <button class="btn" data-action="ds-mirror-toggle" data-id="${m.id}">${m.enabled?"Disable":"Enable"}</button></div>
    </div>`).join("")||"<p>No two-way collection mirrors configured.</p>"}
    <h4>Collection sync history</h4>${DS.mirrorData.runs.slice(0,12).map(r=>`<p>#${r.mirror_id}: ${esc(r.status)} · imported ${r.imported}, exported ${r.exported}, conflicts ${r.conflicts} ${esc(r.error||"")}</p>`).join("")||"<p>No synchronization runs yet.</p>"}

    <h4>Two-way Form Submission synchronization</h4>
    <p>Map existing non-file answer fields to a SharePoint List or Excel table. Remote changes create revisions while the original employee responses remain intact. New remote submissions do not trigger business workflows. Deletion is never automatic.</p>
    <button class="btn" data-action="ds-form-mirror-add">＋ Add two-way submission sync</button>
    ${DS.formMirrorData.mirrors.map(m=>`<div class="setting-row">
      <strong>Form #${m.form_id}</strong> · ${m.kind==="list"?"SharePoint List":"Excel table"} · ${m.enabled?"Enabled":"Disabled"}
      <div><button class="btn" data-action="ds-form-mirror-sync" data-id="${m.id}">Sync now</button>
      <button class="btn" data-action="ds-form-mirror-conflicts" data-id="${m.id}">View conflicts</button>
      <button class="btn" data-action="ds-form-mirror-toggle" data-id="${m.id}">${m.enabled?"Disable":"Enable"}</button></div>
    </div>`).join("")||"<p>No submission mirrors configured.</p>"}
    <h4>Submission sync history</h4>${DS.formMirrorData.runs.slice(0,12).map(r=>`<p>#${r.mirror_id}: ${esc(r.status)} · imported ${r.imported}, exported ${r.exported}, conflicts ${r.conflicts} ${esc(r.error||"")}</p>`).join("")||"<p>No submission sync runs yet.</p>"}
  </section>
  <section class="card settings-card"><div class="eyebrow">INTEGRATIONS</div><h3>Incoming webhooks</h3>
    <p>Receive authenticated JSON events from external systems and queue their linked workflow. Create an enabled workflow with the <strong>Incoming webhook received</strong> trigger first.</p>
    <button class="btn" data-action="ds-hook-add">＋ Create webhook</button>
    ${DS.webhooks.map(h=>`<div class="setting-row">
      <strong>${esc(h.name)}</strong> · Workflow #${h.workflow_id} · ${h.enabled?"Enabled":"Disabled"}
      <div><code>/api/hooks/${esc(h.key)}</code></div>
      <button class="btn" data-action="ds-hook-events" data-id="${h.id}">Events</button>
      <button class="btn" data-action="ds-hook-toggle" data-id="${h.id}">${h.enabled?"Disable":"Enable"}</button>
      <button class="btn" data-action="ds-hook-rotate" data-id="${h.id}">Rotate secret</button>
    </div>`).join("")||"<p>No webhooks configured yet.</p>"}
    <p class="muted">Send POST JSON with Authorization: Bearer &lt;secret&gt; and X-Idempotency-Key (8–96 characters). Use HTTPS for public integrations. Endpoint secrets are only shown once.</p>
  </section>
  <section class="card settings-card"><div class="eyebrow">INTEGRATIONS</div><h3>Outgoing webhooks</h3>
    <p>Send minimal, selected record fields to approved HTTPS destinations from a Workflow Builder action.
    Deliveries are signed and retried. Configure allowed destination hosts on the server first.</p>
    <button class="btn" data-action="ds-outgoing-add">＋ New outgoing webhook</button>
    ${DS.outgoing.map(h=>`<div class="setting-row">
      <strong>${esc(h.name)}</strong> · ${h.enabled?"Enabled":"Disabled"} · ${esc(h.target_url)}
      <button class="btn" data-action="ds-outgoing-toggle" data-id="${h.id}">${h.enabled?"Disable":"Enable"}</button>
      <button class="btn" data-action="ds-outgoing-rotate" data-id="${h.id}">Rotate signing secret</button>
      <button class="btn" data-action="ds-outgoing-events" data-id="${h.id}">Delivery log</button>
    </div>`).join("")||"<p>No outgoing destinations configured.</p>"}
    <h4>Recent deliveries</h4>
    ${DS.deliveries.slice(0,12).map(d=>`<p>#${d.id} · Endpoint #${d.hook_id} · ${esc(d.status)} · ${d.attempts} attempts ${esc(d.last_error||"")}</p>`).join("")||"<p>No outgoing deliveries.</p>"}
  </section>
  <section class="card settings-card"><div class="eyebrow">INTEGRATIONS</div><h3>External data sources & autofill</h3>
    <p>Import JSON API records, the first HTML table on a public web page, or a read-only
    server-approved SQLite database into managed collections. Configure automatic refresh,
    or synchronize manually. Missing source records are never deleted locally.</p>
    <button class="btn" data-action="ds-source-add">＋ Add data source</button>
    ${DS.sources.map(s=>`<div class="setting-row">
      <strong>${esc(s.name)}</strong> · ${esc(s.kind.toUpperCase())} · ${s.enabled?"Enabled":"Disabled"}
      ${s.interval_minutes?` · Every ${s.interval_minutes} min`:" · Manual"}
      <button class="btn" data-action="ds-source-run" data-id="${s.id}" ${s.enabled?"":"disabled"}>Collect now</button>
      <button class="btn" data-action="ds-source-toggle" data-id="${s.id}">${s.enabled?"Disable":"Enable"}</button>
      <button class="btn" data-action="ds-source-logs" data-id="${s.id}">Logs</button>
      <button class="btn" data-action="ds-source-autofill" data-id="${s.id}">Autofill by ID</button>
      ${s.last_run_at?`<small>Last: ${esc(s.last_run_at)} · ${esc(s.last_error||"OK")}</small>`:""}
    </div>`).join("")||"<p>No external data sources configured.</p>"}
    <p class="muted">HTTPS destinations must be on TASKAFDY_INTEGRATION_ALLOWED_HOSTS.
    External APIs can use bearer tokens set in server environment variables.
    SQLite imports require TASKAFDY_EXTERNAL_DB_DIR. This is read-only integration, not unrestricted site scraping.</p>
  </section>
  <section class="card settings-card"><div class="eyebrow">RECOVERY</div><h3>Durable workflow jobs</h3>
    <p>Scheduled and explicitly queued workflows persist in SQLite and retry after interruption.</p>
    ${DS.jobs.slice(0,25).map(x=>`<p>Job #${x.id} · Workflow #${x.workflow_id} · ${esc(x.status)} · Attempt ${x.attempts}/${x.max_attempts} ${esc(x.last_error||"")}</p>`).join("")||"<p>No queued jobs.</p>"}
  </section>
  <section class="card settings-card"><h3>Recent governance activity</h3>
  ${DS.audit.slice(0,30).map(x=>`<p>${esc(x.created_at)} · ${esc(x.operation)} ${esc(x.resource_type)} #${esc(String(x.resource_id??""))}</p>`).join("")||"<p>No activity yet.</p>"}</section>`;
}
function dsSchemaModal(collection){
  modal(collection?"Edit collection":"Create collection",`
    ${input("name","Collection name",collection?.name||"","text","required maxlength=100")}
    ${input("slug","Unique identifier",collection?.slug||"","text","required pattern=[a-z][a-z0-9_]*")}
    <label>Field definitions (JSON array)</label><textarea name="fields" rows="9" required>${esc(JSON.stringify(collection?.fields||[{key:"title",label:"Title",type:"text",required:true}],null,2))}</textarea>
    <p class="muted">Field types: text, email, date, number, boolean, select (options), relation (target_collection_id). You may also set max_length or min_value/max_value. Existing records are retained.</p>`,
    async form=>{
      const data=values(form);data.fields=JSON.parse(data.fields);
      await api(collection?`${wid()}/data-setup/${collection.id}`:`${wid()}/data-setup`,
        {method:collection?"PATCH":"POST",body:JSON.stringify(data)});
      await loadDataSetup();render();toast("Collection saved");
    },"Save collection");
}
async function dsRecordModal(record){
  const activePage=S.view==="dynamicpage"?DS.pages.find(x=>x.id===DS.activePage):null;
  const collection=DS.collections.find(x=>x.id===DS.selected)||
     (activePage?{id:activePage.collection_id,fields:activePage.fields}:null);
  if(!collection)return;
  const vals=record?.values||{};
  const relations={};
  for(const field of collection.fields.filter(f=>f.type==="relation")){
    const targetPage=DS.pages.find(x=>x.collection_id===field.target_collection_id&&!x.archived_at);
    try{
      relations[field.key]=await api(allowedAdmin()?
        `${wid()}/data-setup/${field.target_collection_id}/records`:
        `${wid()}/pages/${targetPage?.id}/records`);
    }catch{relations[field.key]=[]}
  }
  const existing=Number.isInteger(record?.id);
  modal(existing?"Edit record":"New record",collection.fields.map(f=>{
    const v=vals[f.key];
    const label=esc(f.label),key=esc(f.key), req=f.required?"required":"";
    if(f.type==="boolean")return `<label><input type="checkbox" name="${key}" ${v?"checked":""}> ${label}</label>`;
    if(f.type==="relation"){
      const target=DS.collections.find(x=>x.id===f.target_collection_id)||
        DS.pages.find(x=>x.collection_id===f.target_collection_id);
      const first=target?.fields?.find(x=>x.type==="text"||x.type==="email"||x.type==="select")?.key;
      return `<label>${label}</label><select name="${key}" ${req}><option value="">Select linked record</option>
        ${(relations[f.key]||[]).map(r=>`<option value="${r.id}" ${v===r.id?"selected":""}>#${r.id} · ${esc(String(r.values[first]||"Linked record"))}</option>`).join("")}</select>`;
    }
    if(f.type==="select")return `<label>${label}</label><select name="${key}" ${req}><option value="">Choose an option</option>
       ${(f.options||[]).map(opt=>`<option value="${esc(opt)}" ${v===opt?"selected":""}>${esc(opt)}</option>`).join("")}</select>`;
    return `<label>${label}</label><input name="${key}" type="${f.type==="number"||f.type==="relation"?"number":f.type==="date"?"date":f.type==="email"?"email":"text"}"
       ${f.type==="number"?'step="any"':f.type==="relation"?'step="1" min="1"':""}
       ${f.min_value!==undefined?`min="${Number(f.min_value)}"`:""} ${f.max_value!==undefined?`max="${Number(f.max_value)}"`:""}
       ${f.max_length?`maxlength="${Number(f.max_length)}"`:""} ${req}
       value="${esc(v===null||v===undefined?"":String(v))}">`;
  }).join(""),async form=>{
    const vals={};
    collection.fields.forEach(f=>{
      const control=form.elements.namedItem(f.key);
      if(f.type==="boolean")vals[f.key]=control.checked;
      else if(control.value==="")vals[f.key]=null;
      else if(f.type==="number")vals[f.key]=Number(control.value);
      else if(f.type==="relation")vals[f.key]=Number(control.value);
      else vals[f.key]=control.value;
    });
    const endpoint=activePage?`${wid()}/pages/${activePage.id}/records`:
                                `${wid()}/data-setup/${collection.id}/records`;
    await api(endpoint+(existing?"/"+record.id:""),
      {method:existing?"PATCH":"POST",body:JSON.stringify({values:vals})});
    if(activePage)DS.records=await api(`${wid()}/pages/${activePage.id}/records`);
    else await loadDataSetup();
    render();toast("Record saved");
  },"Save record");
}

async function dataSetupClick(target){
  const action=target.dataset.action,identifier=Number(target.dataset.id);
  try{
    if(action==="ds-audit-check"){
      const result=await api(`${wid()}/audit-integrity`);
      return modal("Audit integrity verification",
        result.ok?"<p>Database integrity, foreign keys, and append-only audit guards passed.</p>":
        `<p>Verification found issues:</p><ul>${result.issues.map(e=>`<li>${esc(e)}</li>`).join("")}</ul>`,
        null,"Close");
    }
    if(action==="ds-outgoing-add")return dsOutgoingModal();
    if(action==="ds-outgoing-toggle"){
      const h=DS.outgoing.find(x=>x.id===identifier);
      await api(`${wid()}/outgoing-hooks/${identifier}`,{method:"PATCH",body:JSON.stringify({enabled:!h.enabled})});
      await loadDataSetup();render();toast("Outgoing webhook updated");return;
    }
    if(action==="ds-outgoing-rotate"){
      if(!confirm("Rotate the signature secret? Update the receiving service immediately."))return;
      const result=await api(`${wid()}/outgoing-hooks/${identifier}/rotate`,{method:"POST",body:"{}"});
      await loadDataSetup();render();return dsOutgoingSecret(result);
    }
    if(action==="ds-outgoing-events"){
      const deliveries=await api(`${wid()}/outgoing-hooks/${identifier}/deliveries`);
      return modal("Outgoing delivery log",deliveries.map(d=>`<p>#${d.id} · ${esc(d.status)} · attempts ${d.attempts} · ${esc(d.last_error||"")}</p>`).join("")||"<p>No deliveries yet.</p>",null,"Close");
    }
    if(action==="ds-source-add")return dsSourceModal();
    if(action==="ds-source-run"){
      const result=await api(`${wid()}/integration-sources/${identifier}/sync`,{method:"POST",body:"{}"});
      await loadDataSetup();render();
      return toast(result.status==="success"?`Imported ${result.imported} row(s)`:`Import failed: ${result.error}`,
          result.status==="success"?"success":"error");
    }
    if(action==="ds-source-toggle"){
      const source=DS.sources.find(s=>s.id===identifier);
      await api(`${wid()}/integration-sources/${identifier}`,{method:"PATCH",body:JSON.stringify({enabled:!source.enabled})});
      await loadDataSetup();render();toast("Source updated");return;
    }
    if(action==="ds-source-logs"){
      const runs=await api(`${wid()}/integration-sources/${identifier}/runs`);
      return modal("Import history",runs.map(r=>`<p>${esc(r.created_at)} · ${esc(r.status)} · ${r.imported} rows · ${esc(r.error||"")}</p>`).join("")||"<p>No runs yet.</p>",null,"Close");
    }
    if(action==="ds-source-autofill")return dsSourceLookup(identifier);
    if(action==="ds-hook-add")return dsWebhookModal();
    if(action==="ds-hook-events"){
      const rows=await api(`${wid()}/webhooks/${identifier}/events`);
      return modal("Webhook delivery history",rows.map(e=>`<p>#${e.id} · ${esc(e.received_at)} · Job #${e.job_id||"—"} · ${esc(e.job_status||"Pending")} ${esc(e.last_error||"")}</p>`).join("")||"<p>No events received yet.</p>",null,"Close");
    }
    if(action==="ds-hook-toggle"){
      const hook=DS.webhooks.find(h=>h.id===identifier);
      await api(`${wid()}/webhooks/${identifier}`,{method:"PATCH",body:JSON.stringify({enabled:!hook.enabled})});
      await loadDataSetup();render();toast("Webhook updated");return;
    }
    if(action==="ds-hook-rotate"){
      if(!confirm("Rotate secret? The previous secret will immediately stop working."))return;
      const result=await api(`${wid()}/webhooks/${identifier}/rotate`,{method:"POST",body:"{}"});
      return dsShowWebhookSecret(result);
    }
    if(action==="ds-ops-check"){DS.operations=await api(`${wid()}/operations/readiness`);render();toast("Operational status refreshed");return;}
    if(action==="ds-form-mirror-add")return dsFormMirrorModal();
    if(action==="ds-form-mirror-sync"){
      const r=await api(`${wid()}/sharepoint/form-mirrors/${identifier}/sync`,{method:"POST",body:"{}"});
      await loadDataSetup();render();
      toast(r.status==="failed"?r.error:`Imported ${r.imported}, exported ${r.exported}, conflicts ${r.conflicts}`,r.status==="done"?"success":"error");return;
    }
    if(action==="ds-form-mirror-conflicts"){
      const rows=await api(`${wid()}/sharepoint/form-mirrors/${identifier}/conflicts`);
      return modal("Form submission synchronization conflicts",rows.map(x=>`<p>Submission #${x.submission_id||"new"} · Remote key ${esc(x.remote_key)} · ${esc(x.detected_at)}. Align both records and retry; no values were overwritten.</p>`).join("")||"<p>No unresolved conflicts.</p>",null,"Close");
    }
    if(action==="ds-form-mirror-toggle"){
      const mirror=DS.formMirrorData.mirrors.find(m=>m.id===identifier);
      if(!mirror)throw Error("Form mirror not found");
      await api(`${wid()}/sharepoint/form-mirrors/${identifier}`,{method:"PATCH",body:JSON.stringify({enabled:!mirror.enabled})});
      await loadDataSetup();render();toast("Submission mirror updated");return;
    }
    if(action==="ds-mirror-add")return dsMirrorModal();
    if(action==="ds-mirror-sync"){
      const res=await api(`${wid()}/sharepoint/mirrors/${identifier}/sync`,{method:"POST",body:"{}"});
      await loadDataSetup();render();
      toast(res.status==="failed"?res.error:`Imported ${res.imported}, exported ${res.exported}, conflicts ${res.conflicts}`,res.status==="done"?"success":"error");return;
    }
    if(action==="ds-mirror-conflicts"){
      const rows=await api(`${wid()}/sharepoint/mirrors/${identifier}/conflicts`);
      return modal("Unresolved synchronization conflicts",rows.map(x=>`<p>Local record #${x.record_id} · Remote key ${esc(x.remote_key)} · ${esc(x.detected_at)}. Resolve the changes in TaskAFDY and Microsoft 365 before retrying.</p>`).join("")||"<p>No outstanding conflicts.</p>",null,"Close");
    }
    if(action==="ds-mirror-toggle"){
      const mirror=DS.mirrorData.mirrors.find(m=>m.id===identifier);
      await api(`${wid()}/sharepoint/mirrors/${identifier}`,{method:"PATCH",body:JSON.stringify({enabled:!mirror.enabled})});
      await loadDataSetup();render();toast("Mirror updated");return;
    }
    if(action==="ds-sharepoint-add")return dsSharePointModal();
    if(action==="ds-sharepoint-sync"){
      const res=await api(`${wid()}/sharepoint/sync`,{method:"POST",body:"{}"});
      await loadDataSetup();render();toast(`${res.results.length} response(s) processed`);return;
    }
    if(action==="ds-builder")return dsBuilderChoose();
    if(action==="ds-open-page"){
      const page=DS.pages.find(p=>p.id===identifier);
      if(!page||page.archived_at)throw Error("Page unavailable or archived");
      DS.selected=page.collection_id;DS.activePage=page.id;
      DS.records=await api(`${wid()}/pages/${page.id}/records`);
      S.view="dynamicpage";render();return;
    }
    if(action==="ds-page-roles")return dsPageRoles(identifier);
    if(action==="ds-new")return dsSchemaModal();
    if(action==="ds-edit")return dsSchemaModal(DS.collections.find(x=>x.id===DS.selected));
    if(action==="ds-add-column")return dsAddColumn();
    if(action==="ds-select"){
      DS.selected=identifier;await loadDataSetup();render();return;
    }
    if(action==="ds-record")return await dsRecordModal(DS.records.find(x=>x.id===identifier));
    if(action==="ds-autofill")return await dsRecordModal({values:{...(DS.records.find(x=>x.id===identifier)?.values||{})}});
    if(action==="ds-archive"){
      if(!confirm("Archive this collection? Existing records will be retained read-only."))return;
      await api(`${wid()}/data-setup/${DS.selected}`,{method:"DELETE"});
    }
    if(action==="ds-settings"){
      await api(`${wid()}/data-settings`,{method:"PATCH",body:JSON.stringify({
        retention_days:Number(document.querySelector("#ds-retention").value),
        approval_required:document.querySelector("#ds-approval").checked
      })});
    }
    await loadDataSetup();render();toast("Data Setup updated");
  }catch(error){logerr(error)}
}

function dsWebhookModal(){
  const flows=(S.data.workflows||[]).filter(w=>w.trigger==="webhook_received"&&w.enabled);
  if(!flows.length){toast("Create and enable an Incoming webhook received workflow first","error");return}
  modal("Create incoming webhook",`
    ${input("name","Webhook name","","text","required maxlength=100")}
    ${select("workflow_id","Workflow to trigger",flows.map(w=>[w.id,w.name]),flows[0].id)}
    <p class="muted">The secret is shown only once. Store it in your sender's credentials, never in a browser URL.</p>`,
    async form=>{
      const data=values(form);data.workflow_id=Number(data.workflow_id);
      const created=await api(`${wid()}/webhooks`,{method:"POST",body:JSON.stringify(data)});
      await loadDataSetup();render();
      return {nextModal:()=>dsShowWebhookSecret(created)};
    },"Create webhook");
}
function dsShowWebhookSecret(result){
  const endpoint=`${location.origin}/api/hooks/${result.key}`;
  modal("Save this webhook secret now",`
    <p><strong>Endpoint</strong> (POST)</p><textarea rows="3" readonly aria-label="Webhook URL">${esc(endpoint)}</textarea>
    <p><strong>Authorization: Bearer secret</strong> — this value is not shown again.</p>
    <textarea rows="4" readonly aria-label="Webhook secret">${esc(result.secret)}</textarea>
    <p>Include the headers <code>Content-Type: application/json</code> and <code>X-Idempotency-Key: unique-event-id</code>. Configure HTTPS and public routing separately if using an external service.</p>`,
    null,"Close");
}
async function dsFormMirrorModal(){
  const forms=(await api(`${wid()}/forms`)).filter(f=>f.status==="published");
  if(!forms.length){toast("Publish a form before configuring two-way synchronization","error");return;}
  const first=forms[0];
  const sample=(first.fields||[]).filter(f=>f.type!=="file").slice(0,2)
    .map(f=>({source:f.id,target:(f.id.replace(/[^A-Za-z0-9_]/g,"")||"Field")}));
  modal("Two-way SharePoint / Excel form submission sync",`
    ${select("form_id","Published form",forms.map(f=>[f.id,f.name]),first.id)}
    ${select("kind","Destination",[["list","SharePoint List"],["excel","Excel table in SharePoint"]],"list")}
    ${input("site_id","SharePoint Site ID (Lists)","","text")}
    ${input("list_id","SharePoint List ID","","text")}
    ${input("drive_id","Drive ID (Excel)","","text")}
    ${input("item_id","Workbook Item ID (Excel)","","text")}
    ${input("table_name","Workbook table name (Excel)","","text")}
    ${input("key_column","Unique remote key column","TaskAFDYKey","text")}
    <label>Form answer field → Remote column mappings (JSON)</label>
    <textarea name="column_map" rows="6" required>${esc(JSON.stringify(sample,null,2))}</textarea>
    <p>Only non-file fields can be mapped. Each remote row must have a unique key. Keep a backup; test against a non-production destination first. Remote imports create revisions, not changes to original answers.</p>`,
    async form=>{
      const d=values(form);d.form_id=Number(d.form_id);d.column_map=JSON.parse(d.column_map);
      await api(`${wid()}/sharepoint/form-mirrors`,{method:"POST",body:JSON.stringify(d)});
      await loadDataSetup();render();toast("Two-way submission sync configured");
    },"Add form sync");
}

function dsMirrorModal(){
  const collections=DS.collections.filter(c=>!c.archived_at&&c.fields?.length);
  if(!collections.length){toast("Create a Data Setup collection first","error");return}
  const sample=collections[0].fields.filter(f=>f.type!=="relation").slice(0,2).map(f=>({source:f.key,target:f.label.replace(/[^A-Za-z0-9_]/g,"")||"Column"}));
  modal("Two-way SharePoint / Excel collection sync",`
    ${select("collection_id","Data Setup collection",collections.map(c=>[c.id,c.name]),collections[0].id)}
    ${select("kind","Microsoft 365 source",[["list","SharePoint List"],["excel","Excel table in SharePoint"]],"list")}
    ${input("site_id","SharePoint Site ID (Lists)","","text")}
    ${input("list_id","SharePoint List ID","","text")}
    ${input("drive_id","Drive ID (Excel)","","text")}
    ${input("item_id","Workbook Item ID (Excel)","","text")}
    ${input("table_name","Workbook table name (Excel)","","text")}
    ${input("key_column","Unique remote key column","TaskAFDYKey","text")}
    <label>Local field → Remote column mappings (JSON)</label>
    <textarea rows="6" name="column_map" required>${esc(JSON.stringify(sample,null,2))}</textarea>
    <p>Only mapped fields are synchronized. Remote records must have unique keys. This operation never deletes records. Use a test List/table first.</p>`,
    async form=>{
      const d=values(form);d.collection_id=Number(d.collection_id);d.column_map=JSON.parse(d.column_map);
      await api(`${wid()}/sharepoint/mirrors`,{method:"POST",body:JSON.stringify(d)});
      await loadDataSetup();render();toast("Two-way sync configured");
    },"Add connection");
}
function dsSharePointModal(){
  const forms=(S.data.forms||[]);
  if(!forms.length){toast("Create an internal form before adding a connection","error");return}
  modal("Add Microsoft 365 connection",`
    ${select("form_id","Source internal form",forms.map(f=>[f.id,f.name]),forms[0].id)}
    ${select("kind","Destination",[["list","SharePoint List"],["excel","Excel table in SharePoint"]],"list")}
    ${input("site_id","SharePoint Site ID (Lists)","","text")}
    ${input("list_id","SharePoint List ID","","text")}
    ${input("drive_id","Drive ID (Excel)","","text")}
    ${input("item_id","Workbook Item ID (Excel)","","text")}
    ${input("table_name","Workbook table name (Excel)","","text")}
    <label>Response field to destination column map (JSON)</label>
    <textarea rows="7" name="column_map" required>${esc(JSON.stringify([{source:"answer_field_id",target:"Title"}],null,2))}</textarea>
    <p>Uses configured server-side Microsoft Graph authentication. Excel workbook operations require delegated access. Column names must exist in the destination.</p>`,
    async form=>{
      const d=values(form);d.form_id=Number(d.form_id);d.column_map=JSON.parse(d.column_map);
      await api(`${wid()}/sharepoint/connections`,{method:"POST",body:JSON.stringify(d)});
      await loadDataSetup();render();toast("SharePoint connection saved");
    },"Create connection");
}

// v4.5 no-code resource wizard. Step 1: Page or Form; step 2: typed columns.
function dsBuilderChoose(){
  modal("What would you like to create?",`
    <p>Choose a new Page (a navigation screen with its own managed records)
       or a new Form (employee submissions and workflow triggers).</p>
    <label>Resource type</label>
    <select name="kind" required><option value="page">New Page — database collection</option>
      <option value="form">New Form — versioned submissions</option></select>`,
    async form=>{const kind=form.elements.kind.value;setTimeout(()=>dsBuilderFields(kind),0)},
    "Continue to fields");
}
function dsBuilderFields(kind){
  const row=(index)=>`<div class="ds-builder-row" style="display:grid;grid-template-columns:1.2fr 1fr 1fr auto auto;gap:7px;margin:8px 0;align-items:end">
    <label>Label<input class="ds-label" placeholder="Full name" required maxlength="100"></label>
    <label>Column key<input class="ds-key" placeholder="full_name" required pattern="[a-z][a-z0-9_]*" maxlength="32"></label>
    <label>Type<select class="ds-type"><option value="text">Text</option><option value="number">Number</option><option value="boolean">Yes / No</option><option value="date">Date</option><option value="email">Email</option>
       ${kind==="page"?'<option value="select">Dropdown</option><option value="relation">Linked record</option>':""}</select></label>
    <label><input type="checkbox" class="ds-required"> Required</label>
    <button type="button" class="btn ds-remove" aria-label="Remove field">×</button>
    ${kind==="page"?`<details style="grid-column:1/-1"><summary>Optional column settings</summary>
      <label>Dropdown options (comma-separated)<input class="ds-options" placeholder="Open, Closed"></label>
      <label>Link to collection<select class="ds-target"><option value="">Choose collection</option>${DS.collections.filter(c=>!c.archived_at).map(c=>`<option value="${c.id}">${esc(c.name)}</option>`).join("")}</select></label>
      <label>Maximum text length<input class="ds-maxlen" type="number" min="1" max="5000"></label>
      <label>Minimum number<input class="ds-minval" type="number" step="any"></label>
      <label>Maximum number<input class="ds-maxval" type="number" step="any"></label>
    </details>`:""}
  </div>`;
  modal(kind==="page"?"New page — configure columns":"New form — configure fields",`
    ${input("name","Name","","text",'required maxlength="100"')}
    ${input("slug","Unique database identifier","","text",'required pattern="[a-z][a-z0-9_]*" maxlength="40"')}
    ${area("description","Description (optional)","")}
    <p>Use unique lowercase keys. Existing data is never deleted when adding optional fields. Linked records must belong to a collection in this workspace.</p>
    <div id="ds-builder-rows">${row(0)}</div>
    <button class="btn" type="button" id="ds-builder-add">＋ Add field</button>`,
    async form=>{
      const fields=[...form.querySelectorAll(".ds-builder-row")].map(el=>{
        const type=el.querySelector(".ds-type").value;
        const field={key:el.querySelector(".ds-key").value.trim(),
          label:el.querySelector(".ds-label").value.trim(),type,
          required:el.querySelector(".ds-required").checked};
        if(type==="select")field.options=el.querySelector(".ds-options").value.split(",").map(v=>v.trim()).filter(Boolean);
        if(type==="relation")field.target_collection_id=Number(el.querySelector(".ds-target").value);
        if(["text","email"].includes(type)&&el.querySelector(".ds-maxlen")?.value)field.max_length=Number(el.querySelector(".ds-maxlen").value);
        if(type==="number"){
          if(el.querySelector(".ds-minval")?.value)field.min_value=Number(el.querySelector(".ds-minval").value);
          if(el.querySelector(".ds-maxval")?.value)field.max_value=Number(el.querySelector(".ds-maxval").value);
        }
        return field;
      });
      if(!fields.length)throw Error("Add at least one field");
      const keys=fields.map(f=>f.key);
      if(new Set(keys).size!==keys.length)throw Error("Field identifiers must be unique");
      const payload={kind,name:form.elements.name.value,slug:form.elements.slug.value,
        description:form.elements.description.value,fields};
      const result=await api(`${wid()}/data-builder`,{method:"POST",body:JSON.stringify(payload)});
      if(kind==="page"){DS.activePage=result.id;DS.selected=result.collection_id;S.view="dynamicpage"}
      else{S.newFormPendingId=result.id;S.view="formbuilder";toast("Form created as draft; publish when ready")}
      await loadDataSetup();
    },"Create "+kind);
  const container=document.querySelector("#ds-builder-rows");
  document.querySelector("#ds-builder-add").addEventListener("click",()=>{
    if(container.children.length>=35)return toast("Maximum 35 fields","error");
    container.insertAdjacentHTML("beforeend",row(container.children.length));
  });
  container.addEventListener("click",ev=>{
    if(!ev.target.closest(".ds-remove"))return;
    if(container.children.length===1)return toast("At least one field is required","error");
    ev.target.closest(".ds-builder-row").remove();
  });
}
function dsDynamicPage(){
  const page=DS.pages.find(p=>p.id===DS.activePage);
  if(!page||page.archived_at)return empty("Page unavailable","The page is archived or private.");
  const collection=DS.collections.find(c=>c.id===page.collection_id)||page;
  DS.selected=page.collection_id;
  const role=S.workspaces.find(w=>w.id===S.wid)?.role||"viewer";
  const admin=allowedAdmin(),editable=admin||page.write_roles?.includes(role);
  return titleRow(`${admin?`<button class="btn" data-nav="datasetup">Data Setup</button>`:
                         `<button class="btn" data-nav="overview">Overview</button>`}
     ${editable?`<button class="btn primary" data-action="ds-record">＋ New record</button>`:""}
     ${admin?`<button class="btn" data-action="ds-add-column">＋ Add column</button><button class="btn" data-action="ds-edit">Edit columns</button>`:""}`)+`
    <section class="card settings-card"><div class="eyebrow">CUSTOM PAGE</div>
    <h2>${esc(page.name)}</h2><p>${esc(page.description||"")}</p>
    ${!editable?'<p class="muted">Read-only access</p>':""}
    <div style="overflow:auto"><table><thead><tr><th>ID</th>
      ${collection.fields.map(f=>`<th>${esc(f.label)}</th>`).join("")}${editable?"<th>Manage</th>":""}</tr></thead>
      <tbody>${DS.records.map(r=>`<tr><td>${r.id}</td>${collection.fields.map(f=>`<td>${esc(
           f.type==="relation"&&r.values[f.key]!=null?"Linked record #"+r.values[f.key]:String(r.values[f.key]??""))}</td>`).join("")}
      ${editable?`<td><button class="btn" data-action="ds-record" data-id="${r.id}">Edit</button>
      <button class="btn" data-action="ds-autofill" data-id="${r.id}">Copy as new</button></td>`:""}</tr>`).join("")}
      </tbody></table></div></section>`;
}

function dsPageRoles(id){
  const page=DS.pages.find(x=>x.id===id);
  if(!page)return;
  const roles=[["member","Employees"],["viewer","Viewers"]];
  modal("Custom page access — "+page.name,`
    <p>Owners and administrators always have full access. Choose who else may view and create/edit records.</p>
    ${roles.map(([role,label])=>`<label><input type="checkbox" name="read_${role}" ${page.read_roles?.includes(role)?"checked":""}> ${label} can view</label>`).join("")}
    <label><input type="checkbox" name="write_member" ${page.write_roles?.includes("member")?"checked":""}> Employees can add/edit records</label>`,
    async form=>{
      const reads=roles.filter(([role])=>form.elements.namedItem("read_"+role).checked).map(([r])=>r);
      const writes=form.elements.write_member.checked?["member"]:[];
      if(writes.includes("member")&&!reads.includes("member"))throw Error("Allow employees to view this page before enabling edits");
      await api(`${wid()}/pages/${id}`,{method:"PATCH",body:JSON.stringify({read_roles:reads,write_roles:writes})});
      await loadDataSetup();render();toast("Page access saved");
    },"Save access");
}

function dsAddColumn(){
  const collection=DS.collections.find(x=>x.id===DS.selected);
  if(!collection||collection.archived_at)return toast("Select an active collection","error");
  modal("Add column to "+collection.name,`
    ${input("label","Column label","","text",'required maxlength="100"')}
    ${input("key","Unique column key","","text",'required pattern="[a-z][a-z0-9_]*" maxlength="40"')}
    ${select("type","Column type",[["text","Text"],["number","Number"],["boolean","Yes / No"],["date","Date"],["email","Email"],["select","Dropdown"],["relation","Linked record"]],"text")}
    <label>Dropdown options (comma-separated)</label><input name="options" placeholder="Open, Closed">
    ${select("target_collection_id","Linked collection",
      [["","Choose collection"],...DS.collections.filter(c=>!c.archived_at).map(c=>[c.id,c.name])],"")}
    <label>Maximum text length (optional)</label><input name="max_length" type="number" min="1" max="5000">
    <label>Minimum number (optional)</label><input name="min_value" type="number" step="any">
    <label>Maximum number (optional)</label><input name="max_value" type="number" step="any">
    <p>Existing records retain current values. New columns must be optional when records exist.</p>
    <label><input type="checkbox" name="required"> Required on new records</label>`,
    async form=>{
      const field={key:form.elements.key.value,label:form.elements.label.value,
          type:form.elements.type.value,required:form.elements.required.checked};
      if(field.type==="select")field.options=form.elements.options.value.split(",").map(v=>v.trim()).filter(Boolean);
      if(field.type==="relation")field.target_collection_id=Number(form.elements.target_collection_id.value);
      if(["text","email"].includes(field.type)&&form.elements.max_length.value)field.max_length=Number(form.elements.max_length.value);
      if(field.type==="number"){
        if(form.elements.min_value.value)field.min_value=Number(form.elements.min_value.value);
        if(form.elements.max_value.value)field.max_value=Number(form.elements.max_value.value);
      }
      if(collection.fields.some(f=>f.key===field.key))throw Error("Column key already exists");
      await api(`${wid()}/data-setup/${collection.id}`,{method:"PATCH",body:JSON.stringify({
        name:collection.name,slug:collection.slug,fields:[...collection.fields,field]})});
      await loadDataSetup();
    },"Add column");
}

// v4.7 Integration Builder: admin-only destinations, data sources, and lookup-based autofill.
function dsOutgoingModal(){
  modal("New outgoing webhook",`
    ${input("name","Destination name","","text","required maxlength=100")}
    ${input("url","Approved HTTPS URL","","url","required maxlength=1000")}
    <label>Fields to include in the payload</label>
    <div>${["id","title","name","description","status","priority","invoice_number",
      "currency","work_item_id","form_name","webhook_name","created_at"].map(key=>
      `<label style="display:inline-block;margin:7px"><input type="checkbox" name="field_${key}"> ${esc(key)}</label>`).join("")}</div>
    <p class="muted">Only selected fields are sent. Incoming webhook payloads and form answers are not automatically included.
    The receiver verifies X-TaskAFDY-Signature using the secret shown once after creation.</p>`,
    async form=>{
      const fields=[...form.querySelectorAll('input[name^="field_"]:checked')].map(x=>x.name.slice(6));
      const created=await api(`${wid()}/outgoing-hooks`,{method:"POST",
        body:JSON.stringify({name:form.elements.name.value,url:form.elements.url.value,fields})});
      await loadDataSetup();render();
      return {nextModal:()=>dsOutgoingSecret(created)};
    },"Create outgoing webhook");
}
function dsOutgoingSecret(created){
  modal("Save the signature verification secret",`
    <p>Store this secret securely in your receiving system. It will not be shown again.</p>
    <textarea readonly rows="4" aria-label="Signing secret">${esc(created.secret)}</textarea>
    <p>Signed header: <code>X-TaskAFDY-Signature: sha256=...</code>. Payload is JSON.
    Receiver should deduplicate by <code>X-TaskAFDY-Delivery</code>.</p>`,null,"Close");
}
function dsSourceModal(){
  const collections=DS.collections.filter(c=>!c.archived_at);
  if(!collections.length)return toast("Create a Data Setup collection first","error");
  const mappingMarkup=cid=>{
    const c=collections.find(c=>c.id===Number(cid));
    return (c?.fields||[]).map(f=>`<label>${esc(f.label)} (${esc(f.key)}) — source field
      <input data-source-map="${esc(f.key)}" placeholder="External field name"
      ${f.required?"required":""} maxlength="120"></label>`).join("");
  };
  modal("Connect an external data source",`
    ${input("name","Connection name","","text","required maxlength=100")}
    ${select("kind","Data source type",[["json","JSON API"],["html","Web page (first HTML table)"],
      ["sqlite","Read-only SQLite file"]],"json")}
    <p class="muted">URLs must use HTTPS and a server-allowlisted public hostname.
    HTML pages are parsed for their first table; JavaScript is not executed.</p>
    ${input("url","Public HTTPS URL","","url","maxlength=1000")}
    ${input("json_path","JSON list path (e.g. data.items)","","text","maxlength=120")}
    ${input("token_env","Optional server token variable name","","text","maxlength=80")}
    ${input("filename","SQLite filename (server-approved directory)","","text","maxlength=110")}
    ${input("table_name","SQLite table name","","text","maxlength=40")}
    ${select("collection_id","Destination collection",collections.map(c=>[c.id,c.name]),collections[0].id)}
    ${input("source_key","Unique ID field in source (for update instead of duplicates)","","text","required maxlength=120")}
    ${input("interval_minutes","Refresh every N minutes (0 = manual)","0","number",'min="0" max="10080"')}
    <div id="ds-source-mapping"><h4>Field mapping</h4>${mappingMarkup(collections[0].id)}</div>`,
    async form=>{
      const d=values(form);
      d.collection_id=Number(d.collection_id);d.interval_minutes=Number(d.interval_minutes);
      const mapping={};
      form.querySelectorAll("[data-source-map]").forEach(el=>{if(el.value.trim())mapping[el.dataset.sourceMap]=el.value.trim()});
      d.mapping=mapping;
      await api(`${wid()}/integration-sources`,{method:"POST",body:JSON.stringify(d)});
      await loadDataSetup();render();toast("Data source configured");
    },"Save data source");
  const collectionSelect=document.querySelector('select[name="collection_id"]');
  collectionSelect?.addEventListener("change",ev=>{
    const container=document.querySelector("#ds-source-mapping");
    if(container)container.innerHTML="<h4>Field mapping</h4>"+mappingMarkup(ev.target.value);
  });
}
function dsSourceLookup(sourceId){
  const source=DS.sources.find(s=>s.id===sourceId);
  if(!source)return;
  modal("Autofill from "+source.name,`
    ${input("key","External record ID","","text","required maxlength=150")}
    <p class="muted">Uses the most recently collected copy of the source record.
    Does not change an existing record until you choose Save.</p>`,async form=>{
      const key=form.elements.key.value;
      const result=await api(`${wid()}/integration-sources/${sourceId}/lookup?key=${encodeURIComponent(key)}`);
      DS.selected=result.collection_id;
      await loadDataSetup();
      return {nextModal:()=>dsRecordModal({values:result.values})};
    },"Load into new record");
}
