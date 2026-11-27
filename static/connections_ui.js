/* TaskAFDY v3.9 — internal form Connections studio.
   Uses the authenticated Form Connections API and its managed workflow.
   The browser never creates records during preview. */
"use strict";

const FC=()=> S.view==="workflows" && S.managedFormId ? S.automationConnectionState : FB();
const FC_TYPES={title:["text","textarea","select","radio"],note:["text","textarea"],
  choice:["select","radio"],date:["date"]};
const FC_PRIORITIES=[["low","Low"],["medium","Medium"],["high","High"],["urgent","Urgent"]];

function fcFieldOptions(form,types,selected="",blank="Do not map a field"){
  const options=[["",blank],...(form?.fields||[]).filter(x=>types.includes(x.type)).map(x=>[x.id,x.label])];
  return fbChoiceOptions(options,selected);
}
function fcSelect(label,key,html,hint=""){
  return `<label class="fc-field"><span>${esc(label)}</span><select data-fc="${esc(key)}">${html}</select>${hint?`<small>${esc(hint)}</small>`:""}</label>`;
}
function fcTextOption(form,field,label,key,type){
  return fcSelect(label,key,fcFieldOptions(form,FC_TYPES[type],field,"Use form name + submission number"));
}
function fcSwitch(key,checked,label){
  return `<label class="fc-switch"><input type="checkbox" data-fc="${esc(key)}" ${checked?"checked":""}><span class="fc-toggle"></span>${esc(label)}</label>`;
}
function fcMembers(selected,noneLabel="Unassigned"){
  return fbChoiceOptions([["",noneLabel],...S.data.members.map(p=>[p.id,p.name+" · "+p.role])],selected??"");
}
function fcExamples(form){
  const draft=FC().previewAnswers||{};
  const usable=form.fields.filter(x=>x.type!=="file");
  return `<details class="fc-sample card" open><summary>Preview values <span>Change answers to test the mapping · no records will be created</span></summary>
     <div class="fc-samples-grid">${usable.map(f=>{
      const val=draft[f.id]??(f.type==="date"?new Date(Date.now()+86400000).toLocaleDateString("en-CA"):
         ["select","radio"].includes(f.type)?(f.options[0]||""):
         f.type==="checkbox"?false:f.type==="number"?"1":
         f.type==="email"?"employee@example.test":f.type==="textarea"?"Sample details":"Example internal request");
      const ctrl=f.type==="checkbox"?`<input type="checkbox" data-fc-sample="${esc(f.id)}" ${val?"checked":""}>`:
         ["select","radio"].includes(f.type)?`<select data-fc-sample="${esc(f.id)}">${fbChoiceOptions(f.options.map(v=>[v,v]),val)}</select>`:
         `<input data-fc-sample="${esc(f.id)}" type="${f.type==="date"?"date":f.type==="number"?"number":f.type==="email"?"email":"text"}" value="${esc(val)}" maxlength="500">`;
      return `<label class="fc-field"><span>${esc(f.label)}</span>${ctrl}</label>`;
     }).join("")}</div></details>`;
}
function fcPreviewCard(title,body,icon){
  return `<div class="fc-result-card"><span class="fc-result-icon">${ico(icon,19)}</span><div><strong>${esc(title)}</strong>${body}</div></div>`;
}
function fcPreviewResults(p){
  if(!p)return `<div class="fc-preview-empty">${ico("spark",28)}<strong>Ready to test</strong>
    <p>Choose your field mappings, then click Preview output to see the Work Item, Task and Calendar records this form would generate.</p></div>`;
  const result=[];
  if(p.work_item){
    const work=p.work_item;
    result.push(fcPreviewCard("Work Item",`<p>${esc(work.name)}</p><small>${work.mode==="existing"?"Link existing Work Item":"Create a new Work Item"}</small>`,"workitems"));
  }
  if(p.task){
    const task=p.task;
    result.push(fcPreviewCard("Task",`<p>${esc(task.title)}</p><small>${esc(cap(task.priority))} priority · ${esc(task.assignee_name||"Unassigned")} · ${esc(task.due_date?formatDate(task.due_date):"No due date")}</small>`,"tasks"));
  }
  if(p.calendar){
    const event=p.calendar;
    result.push(fcPreviewCard("Calendar event",`<p>${esc(event.title)}</p><small>${esc(event.start_at.slice(0,16).replace("T"," "))} – ${esc(event.end_at.slice(11,16))}</small>`,"calendar"));
  } else if(p.task?.due_date){
    result.push(`<div class="fc-preview-note">${ico("calendar",16)} The task deadline will appear on the existing TaskAFDY calendar. A separate event is optional.</div>`);
  }
  return `<div class="fc-preview-result"><span class="eyebrow">DRY RUN · NO CHANGES SAVED</span>
     ${result.join("")||"<p>No destinations enabled.</p>"}
     ${(p.warnings||[]).map(t=>`<p class="fc-warning">${ico("spark",15)} ${esc(t)}</p>`).join("")}
     </div>`;
}
function fcPage(embedded=false){
  const f=fbForm(FC().formSelected);
  const state=FC(), c=state.connectionDraft;
  if(!f)return `<section class="card fc-empty"><h2>Choose a form</h2><p>Save a form before configuring its Connections.</p>
      <button class="btn" data-action="form-tab" data-tab="design">Back to designer</button></section>`;
  if(!c)return `<section class="card fc-empty"><h2>Loading connections…</h2></section>`;
  const work=c.work_item, task=c.task, cal=c.calendar;
  const label=f.status==="published"?"Published":fbStatusLabel(f.status);
  const mappingChoices=task.priority_field?(f.fields.find(x=>x.id===task.priority_field)?.options||[]):[];
  const teamChoices=task.assignee_field?(f.fields.find(x=>x.id===task.assignee_field)?.options||[]):[];
  const active=state.connection?.active;
  const error=state.connectionError;
  return `<header class="wf-managed-header card">
      <div><span class="eyebrow">ADMIN / AUTOMATION / INTERNAL FORMS</span>
       <h2>${esc(f.name)} automation</h2>
       <p>Configure one connected workflow. Each component below maps employee answers to an existing TaskAFDY feature.</p>
       <div class="fc-header-meta"><span>${ico("lock",14)} Members only</span>
        <span>${esc(label)}</span><span>${active?"● Active":"○ Paused"}</span></div></div>
      <button class="btn sm" data-action="wf-managed-back">← Return to form</button>
    </header>
    <nav class="wf-managed-flow" aria-label="Form automation steps">
      <button type="button" data-action="wf-managed-focus" data-focus="work_item"><small>01 · TRIGGER</small><strong>Form submitted</strong><span>${esc(f.name)}</span></button>
      <span aria-hidden="true">→</span>
      <button type="button" data-action="wf-managed-focus" data-focus="work_item"><small>02 · ACTION</small><strong>Work Item</strong><span>${work.enabled?"Create Work Item":"Skip or link"}</span></button>
      <span aria-hidden="true">→</span>
      <button type="button" data-action="wf-managed-focus" data-focus="task"><small>03 · ACTION</small><strong>Task + ownership</strong><span>${task.enabled?"Create assigned task":"Skip"}</span></button>
      <span aria-hidden="true">→</span>
      <button type="button" data-action="wf-managed-focus" data-focus="calendar"><small>04 · ACTION</small><strong>Scheduler</strong><span>${cal.enabled?"Create event":"Use task deadline"}</span></button>
    </nav>
    <div id="fc-page" class="fc-page">
      <section class="fc-guide">
        <div><span>01</span><strong>Choose destinations</strong><small>Work Items, Tasks, Scheduler</small></div>
        <div><span>02</span><strong>Map employee answers</strong><small>Priority, owner, due date</small></div>
        <div><span>03</span><strong>Preview and activate</strong><small>Safe test, then save</small></div>
      </section>
      <div class="fc-layout">
       <div class="fc-builder-column">
        <section class="fc-block card" data-fc-section="work_item">
          <div class="fc-block-header"><div class="fc-num">01</div><div><h3>Work Items</h3><p>Create a new parent Work Item for each request or link tasks to an existing one.</p></div>
              ${fcSwitch("work_item.enabled",work.enabled,"Create")}</div>
          <div class="fc-block-body">
            ${work.enabled?`<div class="fc-two-col">
              ${fcTextOption(f,work.title_field,"Work Item name","work_item.title_field","title")}
              ${fcSelect("Work Item description","work_item.description_field",fcFieldOptions(f,FC_TYPES.note,work.description_field))}
             </div><p class="fc-hint">If an answer is blank, TaskAFDY uses the form name and submission number.</p>`:
             `<div class="fc-two-col">
                 ${fcSelect("Attach tasks to an existing Work Item","work_item.existing_id",
                   fbChoiceOptions([["","No linked Work Item"],...S.data.workItems.map(w=>[w.id,w.name])],work.existing_id??""))}
                 <p class="fc-tip">Leave unselected to create tasks without a parent Work Item.</p>
               </div>`}
          </div>
        </section>
        <section class="fc-block card" data-fc-section="task">
          <div class="fc-block-header"><div class="fc-num">02</div><div><h3>Tasks & assignments</h3><p>Use the employee's answers to set task details and ownership.</p></div>
             ${fcSwitch("task.enabled",task.enabled,"Create")}</div>
          ${task.enabled?`<div class="fc-block-body">
            <div class="fc-two-col">
              ${fcTextOption(f,task.title_field,"Task title","task.title_field","title")}
              ${fcSelect("Requested completion date → Task due date","task.due_date_field",
                 fcFieldOptions(f,FC_TYPES.date,task.due_date_field))}
              ${fcSelect("Employee priority question","task.priority_field",
                 fcFieldOptions(f,FC_TYPES.choice,task.priority_field))}
              ${fcSelect("Default priority","task.priority_default",
                 fbChoiceOptions(FC_PRIORITIES,task.priority_default))}
            </div>
            ${mappingChoices.length?`<div class="fc-map-group"><div class="fc-group-header"><strong>Priority options → Task priority</strong><span>${mappingChoices.length} choices</span></div>
               ${mappingChoices.map(value=>`<div class="fc-map-row"><span>${esc(value)}</span><span class="fc-map-arrow">→</span>
                    <select aria-label="Priority for ${esc(value)}" data-fc-map="priority" data-fc-option="${esc(value)}">
                      ${fbChoiceOptions([["","Use default"],...FC_PRIORITIES],task.priority_map?.[value]||"")}
                    </select></div>`).join("")}</div>`:""}
            <div class="fc-division"></div>
            ${fcSelect("Assign to","task.assignee_mode",fbChoiceOptions([
              ["none","Leave unassigned"],["submitter","Employee submitting the form"],
              ["fixed","One selected team member"],["field","Based on employee's choice"]
            ],task.assignee_mode))}
            ${task.assignee_mode==="fixed"?`<div class="fc-two-col">
              ${fcSelect("Team member","task.assignee_id",fcMembers(task.assignee_id,"Select a team member"))}</div>`:""}
            ${task.assignee_mode==="field"?`
               ${fcSelect("Employee's team / assignee question","task.assignee_field",
                    fcFieldOptions(f,FC_TYPES.choice,task.assignee_field))}
               ${teamChoices.length?`<div class="fc-map-group"><div class="fc-group-header"><strong>Answer → Assigned team member</strong><span>Workspace users only</span></div>
                ${teamChoices.map(value=>`<div class="fc-map-row"><span>${esc(value)}</span><span class="fc-map-arrow">→</span>
                  <select data-fc-map="assignee" data-fc-option="${esc(value)}" aria-label="Member for ${esc(value)}">
                    ${fcMembers(task.assignee_map?.[value])}</select></div>`).join("")}</div>`:""}
               <p class="fc-hint">Each form option maps to an existing workspace member. Unmapped options leave the task unassigned.</p>
            `:""}
            <p class="fc-tip">${ico("calendar",16)} A task's due date appears in the existing Calendar automatically.</p>
          </div>`:"<div class='fc-disabled-note'>Task generation is off for this form.</div>"}
        </section>
        <section class="fc-block card" data-fc-section="calendar">
          <div class="fc-block-header"><div class="fc-num">03</div><div><h3>Scheduler</h3><p>Optionally create a separate appointment as well as a task deadline.</p></div>
              ${fcSwitch("calendar.enabled",cal.enabled,"Create event")}</div>
          ${cal.enabled?`<div class="fc-block-body">
            <div class="fc-two-col">
              ${fcTextOption(f,cal.title_field,"Event title","calendar.title_field","title")}
              ${fcSelect("Requested date field","calendar.date_field",fcFieldOptions(f,FC_TYPES.date,cal.date_field))}
              <label class="fc-field"><span>Start time</span><input type="time" data-fc="calendar.start_time" value="${esc(cal.start_time)}"></label>
              <label class="fc-field"><span>End time</span><input type="time" data-fc="calendar.end_time" value="${esc(cal.end_time)}"></label>
            </div><p class="fc-hint">Times use the local calendar; choose a working-time window for your team.</p></div>`:
            `<div class="fc-disabled-note">No separate calendar event. Mapped task deadlines will still appear in Calendar.</div>`}
        </section>
       </div>
       <aside class="fc-test-column">
         ${fcExamples(f)}
         <section class="fc-test-result card"><div class="fc-test-header"><div><h3>Output preview</h3><p>Review exactly what will be created.</p></div>
           <button class="btn" data-action="form-connection-preview">${ico("spark",16)} Preview</button></div>
           ${fcPreviewResults(state.connectionPreview)}
         </section>
         <section class="fc-activate card"><div><h3>Automation status</h3>
           <p>Enabled connections run when a signed-in employee submits this published form.</p></div>
           ${fcSwitch("enabled",c.enabled,"Enable on submission")}
           ${f.status!=="published"?`<p class="fc-warning">This form is not published. The workflow will remain paused until it is published.</p>`:""}
           ${error?`<div class="fc-error" role="alert">${ico("spark",16)} ${esc(error)}</div>`:""}
           ${state.connectionDirty?'<p class="fc-unsaved">● Unsaved mapping changes</p>':""}
           <button class="btn primary fc-save" data-action="form-connection-save">Save Connections ${ico("arrow",16)}</button>
           <p class="fc-hint">Managed under Workflows. No automation runs during preview.</p>
         </section>
       </aside>
      </div>
    </div>`;
}
function fcSummaryPage(){
  const state=FB(),form=fbForm(state.formSelected),connection=state.connection;
  if(!form)return `<section class="card fc-empty"><h2>Save a form first</h2><button class="btn" data-action="form-tab" data-tab="design">Return to design</button></section>`;
  const cfg=connection?.config||{};
  const destinations=[
    ["Work Item",cfg.work_item?.enabled?"Create a new Work Item":cfg.work_item?.existing_id?"Attach to existing":"Off"],
    ["Task",cfg.task?.enabled?"Create task and map assignee, priority, deadline":"Off"],
    ["Calendar",cfg.calendar?.enabled?"Create calendar event":"Task deadlines only"]
  ];
  return `${titleRow(`<button class="btn" data-action="form-tab" data-tab="design">← Form designer</button>`)}
   <section class="card fc-summary">
     <span class="eyebrow">ADMIN / FORM BUILDER / CONNECTIONS</span>
     <h2>Connected automation</h2>
     <p>The Workflow Builder is the <strong>only place to edit automation</strong>. This tab shows how employee responses are connected to your existing work management features.</p>
     <div class="fc-summary-state"><span class="wf-run-dot ${connection?.active?"ok":"fail"}"></span>
       <strong>${connection?.active?"Workflow active":"Workflow paused or not configured"}</strong>
       <span>${esc(form.name)} · ${esc(fbStatusLabel(form.status))}</span></div>
     <div class="fc-summary-grid">${destinations.map(([name,description])=>`<div class="card"><strong>${esc(name)}</strong><p>${esc(description)}</p></div>`).join("")}</div>
     <div class="fc-summary-actions"><button class="btn primary" data-action="form-open-managed-workflow" data-id="${form.id}">
       ${ico("workflows",17)} ${connection?.workflow_id?"Edit in Workflow Builder":"Set up in Workflow Builder"}</button>
       <button class="btn" data-action="form-submissions" data-id="${form.id}">${ico("formsubmissions",16)} Responses</button></div>
     <p class="small-note">No separate automation rules are stored here. The Workflow Builder runs a managed Form Submitted workflow, and the engine records all generated items.</p>
   </section>`;
}
async function fcTab(tab){
  if(tab==="design"){
    if(FC().tab==="connections"&&FC().connectionDirty&&!confirm("Connections have unsaved changes. Return without saving?"))return;
    FC().tab="design";FC().connectionError=null;render();return;
  }
  if(tab!=="connections")return;
  fbCapture();
  if(!FC().formSelected)return toast("Save the form first, then open Connections.","error");
  if(FC().dirty)return toast("Save your form design before opening Connections.","error");
  try{
    if(!FC().connection){
      FC().connection=await api(`${wid()}/forms/${FC().formSelected}/connections`);
      FC().connectionDraft=fbCopy(FC().connection.config);
      FC().connectionPreview=null;FC().previewAnswers={};
      FC().connectionDirty=false;
    }
    FC().tab="connections";render();
  }catch(err){logerr(err)}
}
function fcCapture(){
  const root=document.querySelector("#fc-page");
  const config=FC().connectionDraft;
  if(!root||!config)return;
  const original=JSON.stringify(config);
  root.querySelectorAll("[data-fc]").forEach(el=>{
    const [section,key]=el.dataset.fc.split(".");
    const val=el.type==="checkbox"?el.checked:
      ["assignee_id","existing_id"].includes(key)?(el.value?Number(el.value):null):el.value;
    if(key===undefined)config[section]=val;
    else config[section][key]=val;
  });
  const pri={},people={};
  root.querySelectorAll('[data-fc-map="priority"]').forEach(el=>{if(el.value)pri[el.dataset.fcOption]=el.value});
  root.querySelectorAll('[data-fc-map="assignee"]').forEach(el=>{if(el.value)people[el.dataset.fcOption]=Number(el.value)});
  config.task.priority_map=pri;config.task.assignee_map=people;
  FC().connectionDirty=FC().connectionDirty || original!==JSON.stringify(config);
  fcCaptureSamples();
}
function fcCaptureSamples(){
  const root=document.querySelector("#fc-page");
  if(!root)return;
  root.querySelectorAll("[data-fc-sample]").forEach(el=>{
    FC().previewAnswers[el.dataset.fcSample]=el.type==="checkbox"?el.checked:el.value;
  });
}
async function fcAction(target){
  const action=target.dataset.action;
  if(action==="form-connection-preview"){
    fcCapture();
    try{
      FC().connectionPreview=await api(`${wid()}/forms/${FC().formSelected}/connections/preview`,{
        method:"POST",body:JSON.stringify({config:FC().connectionDraft,answers:FC().previewAnswers})});
      FC().connectionError=null;
    }catch(err){FC().connectionError=err.message;FC().connectionPreview=null;toast(err.message,"error")}
    render();return;
  }
  if(action==="form-connection-save"){
    fcCapture();
    try{
      const response=await api(`${wid()}/forms/${FC().formSelected}/connections`,{
        method:"PATCH",body:JSON.stringify(FC().connectionDraft)});
      FC().connection=response;FC().connectionDraft=fbCopy(response.config);FC().connectionError=null;
      FC().connectionDirty=false;S.workflowSelected=response.workflow_id;
      await refresh();toast(response.active?"Connection saved and workflow enabled":"Connections saved (workflow paused)");
    }catch(err){FC().connectionError=err.message;render();toast(err.message,"error")}
    return;
  }
}
document.addEventListener("change",ev=>{
  if(S.view!=="workflows"||!S.managedFormId)return;
  if(ev.target.matches("#fc-page [data-fc]")){
    fcCapture();
    FC().connectionPreview=null;
    const key=ev.target.dataset.fc;
    if(key==="task.priority_field")FC().connectionDraft.task.priority_map={};
    if(key==="task.assignee_field")FC().connectionDraft.task.assignee_map={};
    if(["work_item.enabled","task.enabled","task.priority_field","task.assignee_mode","task.assignee_field",
         "calendar.enabled","calendar.date_field"].includes(key))render();
    else document.querySelector(".fc-unsaved")?.setAttribute("data-active","true");
  }
  if(ev.target.matches("#fc-page [data-fc-map]"))fcCapture();
  if(ev.target.matches("#fc-page [data-fc-sample]"))fcCaptureSamples();
});
document.addEventListener("input",ev=>{
  if(S.view!=="workflows"||!S.managedFormId)return;
  if(ev.target.matches("#fc-page [data-fc-sample]"))fcCaptureSamples();
  if(ev.target.matches('#fc-page input[data-fc]'))FC().connectionDirty=true;
});
