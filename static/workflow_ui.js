/* TaskAFDY Workflow Studio · admin-only client presentation. No remote dependencies. */
"use strict";
const WF_TRIGGERS={
  task_created:["Task created","When someone creates a new task","tasks"],
  task_status_changed:["Task status changed","When a task moves to a different status","tasks"],
  task_priority_changed:["Task priority changed","When a task priority is updated","tasks"],
  task_due_today:["Task due today","Checked when the local server is running","tasks"],
  work_item_created:["Work Item created","When a new Work Item is added","workItems"],
  invoice_paid:["Invoice marked paid","When an unpaid invoice is marked paid","invoices"],
  form_submitted:["Internal form submitted","When an employee submits a published form","formSubmissions"],
  webhook_received:["Incoming webhook received","An authorized external system sends JSON","webhookEvents"]
};
const WF_FIELDS={
  tasks:{status:"Task status",priority:"Priority",title:"Task name",work_item_id:"Work Item",assigned_to:"Assignee"},
  workItems:{name:"Work Item name"},
  invoices:{status:"Payment status",currency:"Currency",invoice_number:"Invoice number"},
  formSubmissions:{form_id:"Internal form",submitted_by:"Submitted by"},
  webhookEvents:{webhook_name:"Webhook name",webhook_id:"Endpoint ID"}
};
const WF_ACTION_NAMES={
  set_status:"Move task to status",
  set_priority:"Change task priority",
  add_comment:"Add a task comment",
  assign_task:"Assign task to member",
  create_task:"Create a follow-up task",
  create_work_item:"Create a Work Item",
  set_review_status:"Update review status",
  run_workflow:"Run linked workflow",
  send_webhook:"Send outgoing webhook"
};
const WF_DEFAULTS={
  set_status:()=>({type:"set_status",value:"progress"}),
  set_priority:()=>({type:"set_priority",value:"high"}),
  add_comment:()=>({type:"add_comment",body:"Please review this task."}),
  assign_task:()=>({type:"assign_task",user_id:S.data.members[0]?.id||null}),
  create_task:()=>({type:"create_task",title:"Define next steps",priority:"medium"}),
  create_work_item:()=>({type:"create_work_item",name:"New request from {{submitter}}",description:"Submitted via {{form_name}}"}),
  set_review_status:()=>({type:"set_review_status",value:"in_review"}),
  run_workflow:()=>({type:"run_workflow",workflow_id:null,input_mapping:{},output_mapping:{},on_failure:"fail"}),
  send_webhook:()=>({type:"send_webhook",hook_id:null})
};
const wfTaskTriggers=new Set(["task_created","task_status_changed","task_priority_changed","task_due_today"]);
const wfAllowedActions=trigger=>wfTaskTriggers.has(trigger)?
  ["set_status","set_priority","add_comment","assign_task","create_task","run_workflow","send_webhook"]:
  trigger==="form_submitted"?["create_work_item","create_task","set_review_status","run_workflow","send_webhook"]:
  trigger==="webhook_received"?["create_task","create_work_item","run_workflow","send_webhook"]:["create_task","run_workflow","send_webhook"];
const wfClone=v=>JSON.parse(JSON.stringify(v));
const wfNew=()=>({name:"Untitled workflow",description:"",trigger:"task_created",
  conditions:[],actions:[{type:"set_priority",value:"high"}],enabled:false,child_only:false});
const wfEntityKey=trigger=>WF_TRIGGERS[trigger]?.[2]||"tasks";
const wfFields=trigger=>{
  if(trigger!=="form_submitted")return WF_FIELDS[wfEntityKey(trigger)];
  const fields={...WF_FIELDS.formSubmissions};
  const specific=S.workflowDraft?.conditions?.find(c=>c.field==="form_id"&&c.operator==="is");
  const form=S.data.forms.find(f=>f.id===Number(specific?.value));
  if(form)form.fields.filter(f=>f.type!=="file").forEach(f=>fields["answer:"+f.id]="Answer · "+f.label);
  return fields;
};
const wfDefaultCondition=trigger=>{
  if(trigger==="form_submitted")return {field:"form_id",operator:"is",value:S.data.forms[0]?.id||null};
  const field=Object.keys(wfFields(trigger))[0];
  return {field,operator:"is",value:field==="status"?(trigger==="invoice_paid"?"paid":"todo"):field==="priority"?"medium":""};
};
function workflowAdopt(rule) {
  S.workflowSelected=rule?.id||null;
  S.workflowDraft=wfClone(rule||wfNew());
  S.workflowPreview=null;S.workflowSampleId=null;
}
function wfEnsureDraft(){
  if(S.workflowDraft)return;
  const chosen=S.data.workflows.find(x=>x.id===S.workflowSelected)||S.data.workflows[0];
  workflowAdopt(chosen);
}
function wfDate(raw){
  if(!raw)return "—";
  const d=new Date(String(raw).replace(" ","T")+"Z");
  return Number.isNaN(d.getTime())?String(raw):d.toLocaleString(undefined,{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});
}
function adminPage(){
  const rules=S.data.workflows,run=S.data.workflowRuns;
  const active=rules.filter(x=>x.enabled).length;
  const failures=run.filter(x=>x.result==="failed"||x.result==="rolled_back").length;
  return titleRow("")+`
    <div class="admin-stats" aria-label="Automation status">
      <div class="card admin-stat"><span>Enabled workflows</span><strong>${active}<small> / ${rules.length}</small></strong></div>
      <div class="card admin-stat"><span>Recent runs</span><strong>${run.length}</strong></div>
      <div class="card admin-stat"><span>Failures</span><strong>${failures}</strong></div>
    </div>
    <div class="admin-panels admin-shortcuts" aria-label="Administration areas">
      <button class="card admin-shortcut" data-nav="workflows" aria-label="Open Workflow Builder">
        <span class="admin-icon">${ico("workflows",22)}</span><span><strong>Workflows</strong><small>Automate work</small></span>${ico("chevron",18)}
      </button>
      <button class="card admin-shortcut" data-nav="formbuilder" aria-label="Open Internal Form Builder">
        <span class="admin-icon">${ico("formbuilder",22)}</span><span><strong>Forms</strong><small>Build forms</small></span>${ico("chevron",18)}
      </button>
      <button class="card admin-shortcut" data-nav="team" aria-label="Manage team access">
        <span class="admin-icon">${ico("team",22)}</span><span><strong>Team</strong><small>Manage access</small></span>${ico("chevron",18)}
      </button>
      <button class="card admin-shortcut" data-nav="datasetup" aria-label="Configure database collections">
        <span class="admin-icon">${ico("settings",22)}</span><span><strong>Data Setup</strong><small>Tables & records</small></span>${ico("chevron",18)}
      </button>
      <button class="card admin-shortcut" data-nav="settings" aria-label="Open backup and storage settings">
        <span class="admin-icon">${ico("download",22)}</span><span><strong>Storage</strong><small>Backup and export</small></span>${ico("chevron",18)}
      </button>
    </div>
    <section class="card admin-log-panel"><div class="panel-header"><h3>Recent executions</h3>
      <button class="icon-action" data-nav="workflows" aria-label="View workflow execution history" title="View workflow execution history">${ico("arrow",18)}</button>
    </div>${wfRunLog(run.slice(0,5))}</section>`;
}
function wfRunLog(runs){
  if(!runs.length)return `<div class="wf-log-empty">${ico("activity",22)}<p>No executions yet.</p></div>`;
  return `<div class="wf-log-list">${runs.map(r=>`<div class="wf-log-row">
    <span class="wf-run-dot ${r.result==="success"?"ok":"fail"}"></span>
    <div class="wf-log-name"><strong>${esc(r.workflow_name)}</strong>
      <span>${r.parent_workflow?`Child of ${esc(r.parent_workflow)} · `:""}${r.workflow_version?`v${r.workflow_version} · `:""}${esc(r.details||WF_TRIGGERS[r.trigger_type]?.[0]||r.trigger_type)}</span></div>
    <div class="wf-log-right"><span class="wf-run-result ${esc(r.result)}">${r.result==="success"?"Completed":r.result==="skipped"?"Skipped":r.result==="rolled_back"?"Rolled back":"Failed"}</span><small>${esc(wfDate(r.created_at))}</small></div>
  </div>`).join("")}</div>`;
}
function workflowsPage(){
  if(!S.managedFormId)wfEnsureDraft();
  const workflows=S.data.workflows,runs=S.data.workflowRuns;
  const enabled=workflows.filter(x=>x.enabled).length;
  return titleRow(`<button class="btn primary" data-action="wf-new">${ico("plus",16)} New workflow</button>`)+`
    <div class="wf-statusline" role="status"><span class="wf-live-dot"></span> Local engine <span class="count-chip">${enabled} enabled</span></div>
    <div class="wf-workspace">
      <aside class="wf-library card">
        <div class="wf-library-title"><div><span class="eyebrow">YOUR AUTOMATIONS</span><h3>Workflows <span>${workflows.length}</span></h3></div>
          <button class="wf-add-square" aria-label="New workflow" title="New workflow" data-action="wf-new">${ico("plus",17)}</button></div>
        <div class="wf-library-items">
          ${workflows.map(w=>`<button class="wf-library-item ${S.workflowSelected===w.id?"chosen":""}" data-action="wf-select" data-id="${w.id}">
            <span class="wf-library-symbol">${ico("workflows",18)}</span><span class="wf-library-copy"><strong>${esc(w.name)}</strong>
              <small>${esc(WF_TRIGGERS[w.trigger]?.[0]||w.trigger)}</small></span>
            <span class="wf-mini-status ${w.enabled?"enabled":""}" title="${w.enabled?"Enabled":"Disabled"}"></span></button>`).join("")}
          ${S.workflowSelected===null?`<div class="wf-unsaved"><span>●</span> New unsaved workflow</div>`:""}
          ${!workflows.length?`<div class="wf-start-tip">No workflows yet.</div>`:""}
        </div>
        <div class="wf-library-divider">INTERNAL FORM AUTOMATIONS</div>
        ${S.data.forms.map(f=>`<button class="wf-template ${S.managedFormId===f.id?"active":""}" data-action="wf-open-form" data-id="${f.id}">
           ${ico("forms",16)} ${esc(f.name)} <span class="wf-subtext">${esc(fbStatusLabel(f.status))}</span></button>`).join("")||'<p class="wf-start-tip">Create an internal form to automate employee requests.</p>'}
        <details class="wf-template-disclosure">
          <summary>${ico("spark",16)} Templates ${ico("chevron",14)}</summary>
          <button class="wf-template" data-action="wf-template" data-template="urgency">${ico("spark",16)} Urgent work</button>
          <button class="wf-template" data-action="wf-template" data-template="workitem">${ico("workitems",16)} Work Item setup</button>
          <button class="wf-template" data-action="wf-template" data-template="invoice">${ico("invoices",16)} Invoice follow-up</button>
          <button class="wf-template" data-action="wf-template" data-template="intake">${ico("forms",16)} Form intake</button>
        </details>
      </aside>
      <div class="wf-main-area">
        <div id="workflow-editor">${workflowEditor()}</div>
      </div>
    </div>
    <section class="wf-history card"><div class="panel-header"><div><h3>Recent executions</h3></div>
      <button class="btn sm" data-action="wf-refresh">${ico("activity",15)} <span class="sr-only">Refresh</span></button></div>${wfRunLog(runs.slice(0,20))}</section>`;
}
function wfOptions(data,selected){
  return Object.entries(data).map(([k,v])=>`<option value="${esc(k)}" ${String(k)===String(selected)?"selected":""}>${esc(v)}</option>`).join("");
}
function wfValueControl(field,value,trigger){
  if(field==="status")return `<select class="wf-cond-value" aria-label="Compare with status">${wfOptions(
    trigger==="invoice_paid"?{paid:"Paid",unpaid:"Unpaid"}:statuses,value)}</select>`;
  if(field==="priority")return `<select class="wf-cond-value" aria-label="Compare with priority">${wfOptions(priorities,value)}</select>`;
  if(field==="work_item_id")return `<select class="wf-cond-value" aria-label="Compare with Work Item"><option value="">Select Work Item</option>${S.data.workItems.map(w=>`<option value="${w.id}" ${String(w.id)===String(value)?"selected":""}>${esc(w.name)}</option>`).join("")}</select>`;
  if(field==="assigned_to")return `<select class="wf-cond-value" aria-label="Compare with member"><option value="">Select member</option>${S.data.members.map(m=>`<option value="${m.id}" ${String(m.id)===String(value)?"selected":""}>${esc(m.name)}</option>`).join("")}</select>`;
  if(field==="webhook_id")return `<input type="number" class="wf-cond-value" min="1" value="${esc(value??"")}" aria-label="Webhook endpoint ID">`;
  if(field==="form_id")return `<select class="wf-cond-value" aria-label="Choose internal form"><option value="">Choose form</option>${S.data.forms.map(f=>`<option value="${f.id}" ${String(value)===String(f.id)?"selected":""}>${esc(f.name)} (${esc(f.status)})</option>`).join("")}</select>`;
  if(field==="submitted_by")return `<select class="wf-cond-value" aria-label="Choose submitter"><option value="">Select employee</option>${S.data.members.map(m=>`<option value="${m.id}" ${String(value)===String(m.id)?"selected":""}>${esc(m.name)}</option>`).join("")}</select>`;
  if(field.startsWith("answer:")){
    const c=S.workflowDraft?.conditions?.find(x=>x.field==="form_id"&&x.operator==="is");
    const f=S.data.forms.find(x=>x.id===Number(c?.value))?.fields.find(x=>x.id===field.slice(7));
    if(f?.type==="checkbox")return `<select class="wf-cond-value">${wfOptions({true:"Yes",false:"No"},value)}</select>`;
    if(f&&["select","radio"].includes(f.type))return `<select class="wf-cond-value">${wfOptions(Object.fromEntries(f.options.map(o=>[o,o])),value)}</select>`;
  }
  if(field==="currency")return `<select class="wf-cond-value">${wfOptions({EUR:"EUR",USD:"USD",GBP:"GBP",CAD:"CAD",AUD:"AUD",INR:"INR"},value)}</select>`;
  return `<input class="wf-cond-value" aria-label="Comparison value" value="${esc(value??"")}" placeholder="Enter a value" maxlength="150">`;
}
function wfConditionsMarkup(d){
  if(!d.conditions.length)return `<div class="wf-blank-condition"><span>${ico("info",17)}</span><div><strong>Runs for every matching event</strong></div></div>`;
  const fields=wfFields(d.trigger);
  return d.conditions.map((cond,i)=>`<div class="wf-condition-row" data-index="${i}">
    <span class="wf-row-counter">${String(i+1).padStart(2,"0")}</span>
    <select class="wf-cond-field" aria-label="Condition field">${wfOptions(fields,cond.field)}</select>
    <select class="wf-cond-operator" aria-label="Comparison">${wfOptions({
       is:"is",is_not:"is not",...( ["title","name","invoice_number"].includes(cond.field)?{contains:"contains"}:{})},cond.operator)}</select>
    ${wfValueControl(cond.field,cond.value,d.trigger)}
    <button class="wf-remove-row" data-action="wf-remove-condition" data-index="${i}" title="Remove condition" aria-label="Remove condition">×</button>
  </div>`).join("");
}
function wfActionControl(a){
  if(a.type==="send_webhook"){
    const hooks=(typeof DS!=="undefined"?DS.outgoing:[])||[];
    return `<label>Destination</label><select class="wf-outgoing-hook"><option value="">Choose destination</option>${hooks.filter(h=>h.enabled).map(h=>
      `<option value="${h.id}" ${h.id===Number(a.hook_id)?"selected":""}>${esc(h.name)}</option>`).join("")}</select>
      <p class="wf-property-help">This action queues an authenticated HTTPS delivery after workflow changes are saved.
      Configure destinations under Admin → Data Setup. The remote service may receive retries.</p>`;
  }
  if(a.type==="run_workflow"){
    const current=S.workflowDraft;
    const choices=(S.data.workflows||[]).filter(w=>w.id!==S.workflowSelected&&w.trigger===current?.trigger);
    const selected=choices.find(w=>w.id===Number(a.workflow_id));
    const sources=WF_FIELDS[wfEntityKey(current?.trigger)]||{};
    return `<div class="wf-action-followup">
      <label>Child workflow</label><select class="wf-child-id"><option value="">Select a workflow</option>${choices.map(w=>`<option value="${w.id}" ${w.id===Number(a.workflow_id)?"selected":""}>${esc(w.name)}</option>`).join("")}</select>
      <p class="wf-property-help">Create and save the child workflow first. Both workflows must use the same start event.</p>
      ${selected?.custom_controls?.length?`<strong>Input field mapping</strong>${selected.custom_controls.map(c=>`<label>${esc(c.label)} → source field</label>
        <select class="wf-child-mapping" data-key="${esc(c.key)}"><option value="">Use child default</option>${Object.entries(sources).map(([key,label])=>`<option value="${esc(key)}" ${a.input_mapping?.[c.key]===key?"selected":""}>${esc(label)}</option>`).join("")}</select>`).join("")}`:""}
      <label>Child outputs → parent variables</label>
      <p class="muted">Enter JSON mapping: parent variable to child output (created_task_id or work_item_id). Use {{output.variable}} in subsequent text actions.</p>
      <textarea class="wf-child-outputs" rows="3">${esc(JSON.stringify(a.output_mapping||{}))}</textarea>
      <label>On child failure</label><select class="wf-child-failure">${wfOptions({fail:"Fail parent workflow",continue:"Continue parent workflow"},a.on_failure||"fail")}</select>
    </div>`;
  }

  if(a.type==="set_status")return `<select class="wf-action-value" aria-label="New status">${wfOptions(statuses,a.value)}</select>`;
  if(a.type==="set_priority")return `<select class="wf-action-value" aria-label="New priority">${wfOptions(priorities,a.value)}</select>`;
  if(a.type==="add_comment")return `<input class="wf-action-body" placeholder="Write the comment..." value="${esc(a.body||"")}" maxlength="600" aria-label="Comment to add">`;
  if(a.type==="assign_task")return `<select class="wf-action-user" aria-label="Choose team member"><option value="">Select a member</option>${S.data.members.map(m=>`<option value="${m.id}" ${String(a.user_id)===String(m.id)?"selected":""}>${esc(m.name)}</option>`).join("")}</select>`;
  if(a.type==="create_work_item")return `<div class="wf-action-followup">
    <label>Work Item name</label><input class="wf-action-workname" value="${esc(a.name||"")}" maxlength="120" aria-label="Work Item name">
    <label>Description</label><textarea class="wf-action-workdesc" maxlength="500" placeholder="Optional description">${esc(a.description||"")}</textarea></div>`;
  if(a.type==="set_review_status")return `<select class="wf-action-value" aria-label="Review status">${wfOptions({in_review:"In review",completed:"Completed",rejected:"Rejected"},a.value)}</select>`;
  if(a.type==="create_task")return `<div class="wf-action-followup"><input class="wf-action-title" value="${esc(a.title||"")}" placeholder="New task title" maxlength="140" aria-label="New task title">
    <select class="wf-action-priority" aria-label="New task priority">${wfOptions(priorities,a.priority||"medium")}</select>
    ${S.workflowDraft?.trigger==="form_submitted"?`<label>Work Item (optional — automatically uses the Work Item created earlier in this workflow)</label>
    <select class="wf-action-workitem"><option value="">Use newly created item / none</option>${S.data.workItems.map(x=>`<option value="${x.id}" ${String(a.work_item_id)===String(x.id)?"selected":""}>${esc(x.name)}</option>`).join("")}</select>`:""}</div>`;
  return "";
}
function wfActionsMarkup(d){
  return d.actions.map((a,i)=>`<div class="wf-action-row" data-index="${i}">
    <div class="wf-action-top"><span class="wf-row-counter">${String(i+1).padStart(2,"0")}</span>
      <select class="wf-action-type" aria-label="Action type">${wfOptions(Object.fromEntries(wfAllowedActions(d.trigger).map(k=>[k,WF_ACTION_NAMES[k]])),a.type)}</select>
      <button class="wf-remove-row" data-action="wf-remove-action" data-index="${i}" ${d.actions.length===1?"disabled":""} aria-label="Remove action">×</button>
    </div>
    <div class="wf-action-params">${wfActionControl(a)}</div>
  </div>`).join("");
}
function wfEntities(d){
  return S.data[wfEntityKey(d.trigger)]||[];
}
function workflowEditor(){
  const d=S.workflowDraft||wfNew();
  const isSaved=Number.isInteger(S.workflowSelected);
  const entities=wfEntities(d);
  if(!entities.some(x=>x.id===S.workflowSampleId))S.workflowSampleId=entities[0]?.id||null;
  return `<section class="wf-editor-shell card">
    <div class="wf-editor-head">
      <div><h2>${esc(d.name)||"Workflow"}</h2></div>
      <div class="wf-head-actions">
        ${isSaved?`<button class="icon-action" data-action="wf-duplicate" title="Duplicate workflow" aria-label="Duplicate workflow">${ico("plus",15)} <span class="sr-only">Duplicate workflow</span></button>`:""}
        ${isSaved?`<button class="icon-action danger" data-action="wf-delete" title="Delete workflow" aria-label="Delete workflow">${ico("trash",18)}</button>`:""}
        <button class="btn primary" data-action="wf-save">${ico("check",16)} ${isSaved?"Save":"Save workflow"}</button>
      </div>
    </div>
    <div class="wf-config">
      <div class="wf-config-identity">
        <div class="form-field"><label for="wf-name">Workflow name</label><input id="wf-name" value="${esc(d.name)}" maxlength="100" placeholder="Give your workflow a clear name"></div>
        <details class="wf-optional-settings"><summary>${ico("info",15)} Description (optional)</summary>
          <div class="form-field"><label for="wf-description">Description</label>
            <input id="wf-description" value="${esc(d.description||"")}" maxlength="400" placeholder="What should this rule do?"></div></details>
      </div>
      <label class="wf-active-toggle"><span><strong>${d.enabled?"Active workflow":"Workflow paused"}</strong>
        <small>${d.enabled?"This rule will run when its trigger occurs.":"Save and enable when you're ready."}</small></span>
        <input type="checkbox" id="wf-enabled" ${d.enabled?"checked":""} aria-label="Enable workflow"><span class="wf-switch"></span>
      </label>
    </div>
    <div class="wf-canvas">
      <div class="wf-step">
        <div class="wf-step-marker"><span>01</span><i></i></div>
        <div class="wf-step-panel"><div class="wf-step-heading"><span class="wf-node-icon trigger">${ico("spark",19)}</span>
          <div><h3>Trigger</h3></div><span class="wf-node-required">Required</span></div>
          <label class="wf-field-label" for="wf-trigger">Start workflow when</label>
          <select id="wf-trigger">${wfOptions(Object.fromEntries(Object.entries(WF_TRIGGERS).map(([k,v])=>[k,v[0]])),d.trigger)}</select>
          <p class="wf-input-hint">${esc(WF_TRIGGERS[d.trigger]?.[1]||"")}</p>
        </div>
      </div>
      <div class="wf-step">
        <div class="wf-step-marker"><span>02</span><i></i></div>
        <div class="wf-step-panel"><div class="wf-step-heading"><span class="wf-node-icon condition">${ico("search",19)}</span>
          <div><h3>Conditions</h3></div>
          <span class="wf-node-optional">Optional · All must match</span></div>
          <div class="wf-conditions">${wfConditionsMarkup(d)}</div>
          <button class="wf-add-inline" data-action="wf-add-condition" ${d.conditions.length>=6?"disabled":""}>${ico("plus",15)} Add condition</button>
        </div>
      </div>
      <div class="wf-step last">
        <div class="wf-step-marker"><span>03</span><i></i></div>
        <div class="wf-step-panel"><div class="wf-step-heading"><span class="wf-node-icon action">${ico("arrow",19)}</span>
          <div><h3>Actions</h3></div><span class="wf-node-required">At least one</span></div>
          <div class="wf-actions">${wfActionsMarkup(d)}</div>
          <button class="wf-add-inline" data-action="wf-add-action" ${d.actions.length>=8?"disabled":""}>${ico("plus",15)} Add action</button>
        </div>
      </div>
    </div>
    <details class="inline-help wf-engine-details"><summary>${ico("info",15)} Execution details</summary>
      <p>Runs on your local server. Automation actions cannot trigger other automations.</p></details>
  </section>
  <section class="wf-test-panel card">
    <div class="wf-test-title"><span class="wf-test-icon">${ico("spark",20)}</span><div><h3>Test workflow</h3><p>Preview actions without saving changes to records.</p></div></div>
    <div class="wf-test-controls"><select id="wf-sample" aria-label="Choose a record to preview">
      ${entities.length?entities.map(x=>`<option value="${x.id}" ${x.id===S.workflowSampleId?"selected":""}>${esc(x.title||x.form_name||x.name||x.invoice_number||"Record "+x.id)}</option>`).join(""):`<option value="">No records available — create one first</option>`}
    </select><button class="btn" data-action="wf-preview" ${entities.length?"":"disabled"}>${ico("search",16)} Preview rule</button></div>
    ${S.workflowPreview?`<div class="wf-preview-result ${S.workflowPreview.matched?"match":"no-match"}">
      <strong>${S.workflowPreview.matched?"✓ Conditions matched":"○ Conditions not matched"}</strong>
      <p>${esc(S.workflowPreview.message)}</p>
      ${S.workflowPreview.matched?`<ul>${S.workflowPreview.actions.map(a=>`<li>${esc(WF_ACTION_NAMES[a.type])}${a.value?": "+esc(a.value):a.title?": "+esc(a.title):""}</li>`).join("")}</ul>`:""}
    </div>`:""}
  </section>`;
}
function renderWorkflowEditor(){
  const root=$("#workflow-editor");
  if(root)root.innerHTML=workflowEditor();
}
function wfCapture(){
  const root=$("#workflow-editor"),d=S.workflowDraft;
  if(!root||!d)return;
  d.name=root.querySelector("#wf-name")?.value||"";
  d.description=root.querySelector("#wf-description")?.value||"";
  d.trigger=root.querySelector("#wf-trigger")?.value||"task_created";
  d.enabled=!!root.querySelector("#wf-enabled")?.checked;
  d.child_only=!!root.querySelector("#wf-child-only")?.checked;
  d.conditions=Array.from(root.querySelectorAll(".wf-condition-row")).map(row=>{
    const field=row.querySelector(".wf-cond-field").value;
    const raw=row.querySelector(".wf-cond-value")?.value||"";
    return {field,operator:row.querySelector(".wf-cond-operator").value,
      value:["work_item_id","assigned_to"].includes(field)?(raw?Number(raw):null):raw};
  });
  d.actions=Array.from(root.querySelectorAll(".wf-action-row")).map(row=>{
    const type=row.querySelector(".wf-action-type").value;
    if(["set_status","set_priority"].includes(type))return {type,value:row.querySelector(".wf-action-value")?.value||""};
    if(type==="add_comment")return {type,body:row.querySelector(".wf-action-body")?.value||""};
    if(type==="assign_task")return {type,user_id:Number(row.querySelector(".wf-action-user")?.value)||null};
    return {type,title:row.querySelector(".wf-action-title")?.value||"",
      priority:row.querySelector(".wf-action-priority")?.value||"medium"};
  });
  S.workflowSampleId=Number(root.querySelector("#wf-sample")?.value)||null;
}
function workflowTemplate(which){
  if(which==="intake")return {name:"Internal form intake",description:"Turn an employee form submission into a tracked Work Item and task.",
    trigger:"form_submitted",conditions:[wfDefaultCondition("form_submitted")],
    actions:[WF_DEFAULTS.create_work_item(),{type:"create_task",title:"Review {{form_name}} submission",priority:"medium"},
      {type:"set_review_status",value:"in_review"}],enabled:false,custom_controls:[]};
  if(which==="urgency")return {name:"Escalate urgent work",description:"Move new urgent tasks forward and flag them for review.",
    trigger:"task_created",conditions:[{field:"priority",operator:"is",value:"urgent"}],
    actions:[{type:"set_status",value:"progress"},{type:"add_comment",body:"Urgent task: please review promptly."}],enabled:false};
  if(which==="workitem")return {name:"Work Item kick-off",description:"Create an initial task for every new Work Item.",
    trigger:"work_item_created",conditions:[],actions:[{type:"create_task",title:"Define next steps",priority:"medium"}],enabled:false};
  return {name:"Paid invoice follow-up",description:"Create a closeout task whenever an invoice is paid.",
    trigger:"invoice_paid",conditions:[],actions:[{type:"create_task",title:"Record payment and close out",priority:"low"}],enabled:false};
}
async function workflowClick(target){
  if(!allowedAdmin())return;
  const action=target.dataset.action,d=S.workflowDraft;
  if(action==="wf-refresh"){wfCapture();await refresh();toast("Run history refreshed");return}
  if(action==="wf-select"){
    const rule=S.data.workflows.find(x=>x.id===Number(target.dataset.id));
    if(rule){workflowAdopt(rule);render()}
    return;
  }
  if(action==="wf-new"){workflowAdopt();render();return}
  if(action==="wf-template"){workflowAdopt(workflowTemplate(target.dataset.template));render();return}
  if(action==="wf-delete"){
    if(!S.workflowSelected||!confirm("Delete this workflow? Historical run logs will remain."))return;
    await api(`/api/workflows/${S.workflowSelected}`,{method:"DELETE",body:"{}"});
    S.workflowDraft=null;S.workflowSelected=null;await refresh();toast("Workflow deleted");return;
  }
  if(action==="wf-duplicate"){
    wfCapture();
    const copy=wfClone(d);copy.name=(copy.name+" copy").slice(0,100);copy.enabled=false;
    workflowAdopt(copy);render();return;
  }
  if(action==="wf-add-condition"){
    wfCapture();
    if(d.conditions.length<6)d.conditions.push(wfDefaultCondition(d.trigger));
    S.workflowPreview=null;renderWorkflowEditor();return;
  }
  if(action==="wf-remove-condition"){
    wfCapture();d.conditions.splice(Number(target.dataset.index),1);
    S.workflowPreview=null;renderWorkflowEditor();return;
  }
  if(action==="wf-add-action"){
    wfCapture();const types=wfAllowedActions(d.trigger);
    if(d.actions.length<6)d.actions.push(WF_DEFAULTS[types.includes("add_comment")?"add_comment":"create_task"]());
    S.workflowPreview=null;renderWorkflowEditor();return;
  }
  if(action==="wf-remove-action"){
    wfCapture();if(d.actions.length>1)d.actions.splice(Number(target.dataset.index),1);
    S.workflowPreview=null;renderWorkflowEditor();return;
  }
  if(action==="wf-save"){
    wfCapture();
    const saved=await api(S.workflowSelected?`/api/workflows/${S.workflowSelected}`:`${wid()}/workflows`,{
      method:S.workflowSelected?"PATCH":"POST",body:JSON.stringify(d)});
    const chosen=saved.id||S.workflowSelected;
    S.workflowDraft=null;S.workflowSelected=chosen;S.workflowPreview=null;
    await refresh();toast(d.enabled?"Workflow saved and enabled":"Workflow saved as paused");return;
  }
  if(action==="wf-preview"){
    wfCapture();
    if(!S.workflowSampleId){toast("Create a sample record first","error");return}
    S.workflowPreview=await api(`${wid()}/workflows/preview`,{method:"POST",body:JSON.stringify({
      workflow:d,entity_id:S.workflowSampleId
    })});
    renderWorkflowEditor();
    const result=$("#workflow-editor .wf-preview-result");result?.scrollIntoView({block:"nearest",behavior:"smooth"});
    return;
  }
}
function workflowChange(ev){
  const t=ev.target,d=S.workflowDraft;
  if(!d||!t.closest("#workflow-editor"))return;
  if(t.id==="wf-trigger"){
    // A different entity type needs a fresh filter/action setup.
    wfCapture();d.trigger=t.value;d.conditions=[];
    d.actions=[WF_DEFAULTS[wfAllowedActions(d.trigger)[0]]()];
    S.workflowPreview=null;S.workflowSampleId=null;renderWorkflowEditor();return;
  }
  if(t.classList.contains("wf-cond-field")){
    const idx=Number(t.closest(".wf-condition-row").dataset.index);
    wfCapture();
    const field=t.value;
    d.conditions[idx]={field,operator:"is",
      value:field==="status"?(d.trigger==="invoice_paid"?"paid":"todo"):field==="priority"?"medium":""};
    S.workflowPreview=null;renderWorkflowEditor();return;
  }
  if(t.classList.contains("wf-action-type")){
    const idx=Number(t.closest(".wf-action-row").dataset.index);
    wfCapture();d.actions[idx]=WF_DEFAULTS[t.value]();
    S.workflowPreview=null;renderWorkflowEditor();return;
  }
  if(t.id==="wf-enabled"){
    wfCapture();renderWorkflowEditor();return;
  }
  if(t.id==="wf-sample"){S.workflowSampleId=Number(t.value)||null;return}
  wfCapture();
}


/* v3.7 · Workflow design studio: one state model, accessible reorder, no external packages */
const wfOriginalClick=workflowClick;
const wfOriginalChange=workflowChange;
const wfOriginalCapture=wfCapture;
const wfCatalog=[
  ["task_created","Task created","trigger"],["task_status_changed","Status changed","trigger"],
  ["task_priority_changed","Priority changed","trigger"],["task_due_today","Due today","trigger"],
  ["work_item_created","Work Item created","trigger"],["invoice_paid","Invoice paid","trigger"],
  ["form_submitted","Internal form submitted","trigger"],
  ["webhook_received","Incoming webhook","trigger"],
  ["condition","Condition / filter","condition"],
  ["set_status","Move task","action"],["set_priority","Set priority","action"],
  ["add_comment","Add comment","action"],["assign_task","Assign member","action"],
  ["create_task","Create task","action"],["create_work_item","Create Work Item","action"],
  ["set_review_status","Set form review status","action"],
  ["run_workflow","Run linked workflow","action"],["send_webhook","Send outgoing webhook","action"]
];
function wfNode(){return S.wfNode||{kind:"trigger",index:0}}
function wfNodeSelect(kind,index){S.wfNode={kind,index};S.workflowPreview=null;renderWorkflowEditor();}
function wfValidateClient(d){
  if(!d.name.trim())return "Enter a workflow name.";
  if(d.actions.length<1)return "Add at least one action.";
  if(d.actions.some(a=>a.type==="add_comment"&&!a.body.trim()))return "Enter a comment for the comment action.";
  if(d.actions.some(a=>a.type==="create_task"&&!a.title.trim()))return "Enter a title for the new task.";
  if(d.actions.some(a=>a.type==="create_work_item"&&!a.name?.trim()))return "Enter a Work Item name.";
  if(d.trigger==="form_submitted"&&!d.conditions.some(c=>c.field==="form_id"&&c.operator==="is"&&c.value))
    return "Choose a Form is condition so the workflow targets one internal form.";
  if(d.actions.some(a=>a.type==="assign_task"&&!a.user_id))return "Choose an assignee.";
  if(d.actions.some(a=>a.type==="send_webhook"&&!a.hook_id))return "Choose an outgoing webhook destination.";
  if(d.conditions.some(c=>c.value===null||String(c.value).trim()===""))return "Each condition needs a value.";
  if(d.custom_controls?.some(c=>!c.label?.trim()||!c.key?.trim()))return "Custom controls need a label and key.";
  const keys=d.custom_controls?.map(x=>x.key)||[];
  if(new Set(keys).size!==keys.length)return "Custom control keys must be unique.";
  return "";
}
function wfCanvasNode(kind,index,title,summary,iconName){
  const sel=wfNode(),active=sel.kind===kind&&sel.index===index;
  return `<button type="button" class="wf-vnode ${active?"selected":""}" draggable="${kind==="trigger"?"false":"true"}" data-wf-kind="${kind}" data-wf-index="${index}" aria-pressed="${active}">
    <span class="wf-vnode-icon">${ico(iconName,18)}</span><span class="wf-vnode-text"><strong>${esc(title)}</strong><small>${esc(summary)}</small></span>
    <span class="wf-vnode-handle" aria-label="Drag to reorder">⠿</span></button>`;
}
function wfInspector(d){
  const n=wfNode();
  if(n.kind==="trigger")return `<div class="wf-property-body">
    <label for="wf-trigger">Start when</label><select id="wf-trigger">${wfOptions(Object.fromEntries(Object.entries(WF_TRIGGERS).map(([k,v])=>[k,v[0]])),d.trigger)}</select>
    <p class="wf-property-help">${esc(WF_TRIGGERS[d.trigger]?.[1]||"")}</p>
    ${d.trigger==="form_submitted"?`<p class="wf-property-help">First choose a form in the IF section. Use <code>{{answer.field_key}}</code> to pass submitted values to Work Items or tasks.</p>
    <button class="btn sm" data-nav="formbuilder">Open Form Builder</button>`:""}</div>`;
  if(n.kind==="condition"){
    const c=d.conditions[n.index];if(!c)return `<p>Select a condition to configure.</p>`;
    return `<div class="wf-condition-row wf-property-body" data-index="${n.index}">
      <label>Field</label><select class="wf-cond-field">${wfOptions(wfFields(d.trigger),c.field)}</select>
      <label>Comparison</label><select class="wf-cond-operator">${wfOptions({is:"is",is_not:"is not",...(["title","name","invoice_number","webhook_name"].includes(c.field)?{contains:"contains"}:{})},c.operator)}</select>
      <label>Value</label>${wfValueControl(c.field,c.value,d.trigger)}
      <button class="btn sm danger" data-action="wf-remove-condition" data-index="${n.index}">Remove condition</button></div>`;
  }
  if(n.kind==="action"){
    const a=d.actions[n.index];if(!a)return `<p>Select an action to configure.</p>`;
    return `<div class="wf-action-row wf-property-body" data-index="${n.index}">
      <label>Operation</label><select class="wf-action-type">${wfOptions(Object.fromEntries(wfAllowedActions(d.trigger).map(k=>[k,WF_ACTION_NAMES[k]])),a.type)}</select>
      <label>Settings</label>${wfActionControl(a)}
      <p class="wf-property-help">Actions execute from top to bottom. Invalid actions are rejected by the backend.</p>
      <button class="btn sm danger" data-action="wf-remove-action" data-index="${n.index}" ${d.actions.length===1?"disabled":""}>Remove action</button></div>`;
  }
  if(n.kind==="custom"){
    const c=(d.custom_controls||[])[n.index];
    if(!c)return `<p>Choose a control to configure.</p>`;
    return `<div class="wf-property-body wf-custom-fields"><label>Label</label><input data-wf-custom="label" value="${esc(c.label)}" maxlength="80">
    <label>Key (letters, numbers, underscore)</label><input data-wf-custom="key" value="${esc(c.key)}" maxlength="32">
    <label>Control type</label><select data-wf-custom="type">${wfOptions({text:"Text",number:"Number",choice:"Choice"},c.type)}</select>
    <label>Default value</label><input data-wf-custom="default" value="${esc(c.default)}" maxlength="180">
    <p class="wf-property-help">Use <code>{{${esc(c.key)}}}</code> in a task title or comment to insert this value. These inputs do not run scripts.</p>
    <button class="btn sm danger" data-action="wf-remove-control" data-index="${n.index}">Remove control</button></div>`;
  }
  return "";
}
function workflowEditor(){
  const d=S.workflowDraft||wfNew();
  d.custom_controls ||= [];
  const entities=wfEntities(d);
  if(!entities.some(x=>x.id===S.workflowSampleId))S.workflowSampleId=entities[0]?.id||null;
  const n=wfNode();
  const group=wfCatalog.filter(([type,label,kind])=>kind==="action"&&wfAllowedActions(d.trigger).includes(type));
  const errors=wfValidateClient(d);
  return `<div class="wf-design-shell">
    <div class="wf-design-header card"><div><h2>Design automation</h2></div>
      <div class="wf-head-actions"><button class="btn" data-action="wf-preview" ${entities.length?"":"disabled"}>Test workflow</button>
       <button class="btn" data-action="wf-version-history" ${S.workflowSelected?"":"disabled"}>Version history</button>
        <button class="btn" data-action="wf-validate">Validate</button>
        ${S.workflowSelected?`<button class="btn" data-action="wf-save-draft">Save draft</button>
        <button class="btn" data-action="wf-approval">Approval status / Approve</button>
        <button class="btn" data-action="wf-publish-draft">Publish draft</button>`:""}
        <button class="btn primary" data-action="wf-save">Save & activate</button></div></div>
    <div class="wf-design-layout">
      <aside class="wf-component-library card"><div class="wf-panel-title"><strong>Components</strong></div>
        <div class="wf-library-search"><label for="wf-component-search" class="sr-only">Search components</label><input id="wf-component-search" placeholder="Search blocks" aria-label="Search components"></div>
        <div class="wf-component-group"><small>START EVENTS</small>${wfCatalog.filter(x=>x[2]==="trigger").map(([type,label,kind])=>`<button draggable="true" data-wf-library="${type}" class="wf-component-entry">${ico("spark",15)} ${esc(label)} <span>+</span></button>`).join("")}</div>
        <div class="wf-component-group"><small>LOGIC</small><button draggable="true" data-wf-library="condition" class="wf-component-entry">${ico("search",15)} Condition <span>+</span></button></div>
        <div class="wf-component-group"><small>ACTIONS</small>${group.map(([type,label])=>`<button draggable="true" data-wf-library="${type}" class="wf-component-entry">${ico("arrow",15)} ${esc(label)} <span>+</span></button>`).join("")}</div>
        <div class="wf-component-group"><small>CUSTOM CONTROLS</small><button class="wf-component-entry" data-action="wf-add-control">${ico("plus",15)} Add control</button>
</div></aside>
      <main class="wf-design-canvas"><div class="wf-canvas-toolbar"><span>${ico("workflows",16)} Workflow</span></div>
        <div class="wf-design-identity card"><label>Workflow name<input id="wf-name" maxlength="100" value="${esc(d.name)}"></label>
         <details class="wf-optional-settings"><summary>${ico("info",15)} Description (optional)</summary>
           <label>Description<input id="wf-description" maxlength="400" value="${esc(d.description||"")}"></label></details>
         <label class="wf-design-enabled"><input id="wf-enabled" type="checkbox" ${d.enabled?"checked":""}> ${d.enabled?"Enabled":"Paused"}</label>
          <label class="wf-design-enabled"><input id="wf-child-only" type="checkbox" ${d.child_only?"checked":""}> Reusable sub-workflow only</label></div>
        <div class="wf-node-stack">
          <div class="wf-stack-section"><span class="wf-stack-caption">WHEN</span>
           ${wfCanvasNode("trigger",0,WF_TRIGGERS[d.trigger]?.[0]||"Select trigger","Start event · click to configure","spark")}</div>
          <div class="wf-connector-line" aria-hidden="true"></div>
          <div class="wf-stack-section wf-drop-zone" data-wf-zone="condition"><span class="wf-stack-caption">IF</span>
          ${d.conditions.map((c,i)=>`<div class="wf-reorder-item" data-wf-kind="condition" data-wf-index="${i}">
            ${wfCanvasNode("condition",i,wfFields(d.trigger)[c.field]||c.field,`${c.operator} ${c.value??""}`,"search")}
            <div class="wf-reorder-buttons"><button data-action="wf-move-up" data-kind="condition" data-index="${i}" ${i===0?"disabled":""} aria-label="Move condition up">↑</button>
            <button data-action="wf-move-down" data-kind="condition" data-index="${i}" ${i===d.conditions.length-1?"disabled":""} aria-label="Move condition down">↓</button></div></div>`).join("")}
          <button class="wf-canvas-add" data-action="wf-add-condition" ${d.conditions.length>=6?"disabled":""}>+ Add condition</button></div>
          <div class="wf-connector-line" aria-hidden="true"></div>
          <div class="wf-stack-section wf-drop-zone" data-wf-zone="action"><span class="wf-stack-caption">THEN</span>
          ${d.actions.map((a,i)=>`<div class="wf-reorder-item" data-wf-kind="action" data-wf-index="${i}">${wfCanvasNode("action",i,WF_ACTION_NAMES[a.type],a.value||a.title||a.name||a.body||"Click to configure","arrow")}
           <div class="wf-reorder-buttons"><button data-action="wf-move-up" data-kind="action" data-index="${i}" ${i===0?"disabled":""} aria-label="Move action up">↑</button>
            <button data-action="wf-move-down" data-kind="action" data-index="${i}" ${i===d.actions.length-1?"disabled":""} aria-label="Move action down">↓</button></div></div>`).join("")}
          <button class="wf-canvas-add" data-action="wf-add-action" ${d.actions.length>=8?"disabled":""}>+ Add action</button></div>
          <div class="wf-connector-line" aria-hidden="true"></div><div class="wf-end-node">${ico("check",15)} End</div>
        </div>
        ${d.custom_controls.length?`<section class="wf-custom-summary card">
           <div class="panel-header"><strong>Custom controls</strong></div>
           <div class="wf-control-list">${d.custom_controls.map((c,i)=>`<button class="wf-control-chip ${n.kind==="custom"&&n.index===i?"selected":""}" data-wf-kind="custom" data-wf-index="${i}">${esc(c.label||c.key)}</button>`).join("")}</div></section>`:""}
        <section class="wf-design-preview card"><div class="panel-header"><strong>Preview</strong><span class="sr-only">Does not update saved records</span></div>
          <div class="wf-test-controls"><select id="wf-sample" aria-label="Choose sample record">${entities.length?entities.map(x=>`<option value="${x.id}" ${x.id===S.workflowSampleId?"selected":""}>${esc(x.title||x.form_name||x.name||x.invoice_number||"Record "+x.id)}</option>`).join(""):'<option value="">Create a record first</option>'}</select>
            <button class="btn" data-action="wf-preview" ${entities.length?"":"disabled"}>Preview</button></div>
          ${S.workflowPreview?`<div class="wf-preview-result ${S.workflowPreview.matched?"match":"no-match"}"><strong>${S.workflowPreview.matched?"Conditions match":"Conditions do not match"}</strong>
              <p>${esc(S.workflowPreview.message)}</p>${S.workflowPreview.matched?`<ul>${S.workflowPreview.actions.map(a=>`<li>${esc(WF_ACTION_NAMES[a.type])}</li>`).join("")}</ul>`:""}</div>`:""}</section>
      </main>
      <aside class="wf-property-panel card"><div class="wf-panel-title"><strong>Properties</strong><span>${esc(n.kind.toUpperCase())}</span></div>
        ${wfInspector(d)}
        ${errors?`<div class="wf-panel-footer"><strong>Fix before saving</strong>
          <p class="wf-error" role="alert">${esc(errors)}</p></div>`:""}
      </aside>
    </div>
  </div>`;
}
wfCapture=function(){
  const root=$("#workflow-editor"),d=S.workflowDraft;
  if(!root||!d)return;
  d.name=root.querySelector("#wf-name")?.value??d.name;
  d.description=root.querySelector("#wf-description")?.value??d.description;
  d.enabled=!!root.querySelector("#wf-enabled")?.checked;
  d.child_only=!!root.querySelector("#wf-child-only")?.checked;
  const trig=root.querySelector("#wf-trigger");
  if(trig)d.trigger=trig.value;
  const n=wfNode();
  if(n.kind==="condition"&&d.conditions[n.index]){
    const c=d.conditions[n.index],row=root.querySelector(".wf-condition-row");
    if(row){
      const field=row.querySelector(".wf-cond-field")?.value||c.field;
      const raw=row.querySelector(".wf-cond-value")?.value??c.value;
      Object.assign(c,{field,operator:row.querySelector(".wf-cond-operator")?.value||c.operator,
        value:["work_item_id","assigned_to","form_id","submitted_by","webhook_id"].includes(field)?(raw?Number(raw):null):raw});
    }
  }
  if(n.kind==="action"&&d.actions[n.index]){
    const a=d.actions[n.index],row=root.querySelector(".wf-action-row");
    if(row){
      const type=row.querySelector(".wf-action-type")?.value||a.type;
      if(type==="set_status"||type==="set_priority")d.actions[n.index]={type,value:row.querySelector(".wf-action-value")?.value||a.value||""};
      else if(type==="add_comment")d.actions[n.index]={type,body:row.querySelector(".wf-action-body")?.value??a.body??""};
      else if(type==="assign_task")d.actions[n.index]={type,user_id:Number(row.querySelector(".wf-action-user")?.value)||null};
      else if(type==="create_work_item")d.actions[n.index]={type,name:row.querySelector(".wf-action-workname")?.value??a.name??"",description:row.querySelector(".wf-action-workdesc")?.value??a.description??""};
      else if(type==="set_review_status")d.actions[n.index]={type,value:row.querySelector(".wf-action-value")?.value||"in_review"};
      else if(type==="send_webhook")d.actions[n.index]={type,hook_id:Number(row.querySelector(".wf-outgoing-hook")?.value)||null};
      else if(type==="run_workflow"){
        const mapping={};
        row.querySelectorAll(".wf-child-mapping").forEach(el=>{if(el.value)mapping[el.dataset.key]=el.value});
        d.actions[n.index]={type,workflow_id:Number(row.querySelector(".wf-child-id")?.value)||null,
          input_mapping:mapping,output_mapping:JSON.parse(row.querySelector(".wf-child-outputs")?.value||"{}"),
          on_failure:row.querySelector(".wf-child-failure")?.value||"fail"};
      }
      else d.actions[n.index]={type,title:row.querySelector(".wf-action-title")?.value??a.title??"",priority:row.querySelector(".wf-action-priority")?.value||"medium",
        ...(d.trigger==="form_submitted"?{work_item_id:Number(row.querySelector(".wf-action-workitem")?.value)||null}:{})};
    }
  }
  if(n.kind==="custom"&&d.custom_controls?.[n.index]){
    const c=d.custom_controls[n.index];
    root.querySelectorAll("[data-wf-custom]").forEach(el=>c[el.dataset.wfCustom]=el.value);
  }
  S.workflowSampleId=Number(root.querySelector("#wf-sample")?.value)||null;
};
const wfPreviousClick=workflowClick;
workflowClick=async function(target){
  const action=target.dataset.action,d=S.workflowDraft;
  if(action==="wf-save"||action==="wf-preview"){
    wfCapture();
    const message=wfValidateClient(d);
    if(message){toast(message,"error");return}
  }
  if(action==="wf-add-control"){
    wfCapture();d.custom_controls ||= [];
    if(d.custom_controls.length>=8){toast("Maximum 8 custom controls","error");return}
    let i=d.custom_controls.length;
    d.custom_controls.push({key:"input_"+(i+1),label:"Custom input "+(i+1),type:"text",default:""});
    wfNodeSelect("custom",i);return;
  }
  if(action==="wf-remove-control"){
    wfCapture();d.custom_controls.splice(Number(target.dataset.index),1);wfNodeSelect("trigger",0);return;
  }
  if(action==="wf-move-up"||action==="wf-move-down"){
    wfCapture();const k=target.dataset.kind,arr=k==="action"?d.actions:d.conditions;
    const i=Number(target.dataset.index),j=i+(action==="wf-move-up"?-1:1);
    if(j>=0&&j<arr.length){[arr[i],arr[j]]=[arr[j],arr[i]];wfNodeSelect(k,j)}return;
  }
  if(action==="wf-add-condition"||action==="wf-add-action"){
    wfCapture();let kind=action==="wf-add-action"?"action":"condition";
    let arr=kind==="action"?d.actions:d.conditions;
    if(arr.length>=8)return;
    arr.push(kind==="action"?WF_DEFAULTS[wfAllowedActions(d.trigger).includes("add_comment")?"add_comment":"create_task"]():wfDefaultCondition(d.trigger));
    wfNodeSelect(kind,arr.length-1);return;
  }
  if(action==="wf-remove-action"||action==="wf-remove-condition"){
    wfCapture();const kind=action==="wf-remove-action"?"action":"condition",arr=kind==="action"?d.actions:d.conditions;
    if(kind==="action"&&arr.length<=1){toast("A workflow needs at least one action","error");return}
    arr.splice(Number(target.dataset.index),1);wfNodeSelect(kind,Math.max(0,Math.min(Number(target.dataset.index),arr.length-1)));return;
  }
  return wfPreviousClick(target);
};
const wfPreviousChange=workflowChange;
workflowChange=function(ev){
  const t=ev.target,d=S.workflowDraft;
  if(!d||!t.closest("#workflow-editor"))return;
  const n=wfNode();
  if(t.id==="wf-trigger"){
    wfCapture();d.trigger=t.value;d.conditions=d.trigger==="form_submitted"?[wfDefaultCondition(d.trigger)]:[];
    d.actions=[WF_DEFAULTS[wfAllowedActions(d.trigger)[0]]()];
    wfNodeSelect("trigger",0);return;
  }
  if(t.classList.contains("wf-cond-field")){
    wfCapture();const field=t.value;
    const formField=S.data.forms.find(x=>x.id===Number(d.conditions.find(c=>c.field==="form_id")?.value))?.fields.find(f=>"answer:"+f.id===field);
    d.conditions[n.index]={field,operator:"is",value:field==="status"?(d.trigger==="invoice_paid"?"paid":"todo"):
       field==="priority"?"medium":field==="form_id"?(S.data.forms[0]?.id||null):
       field==="submitted_by"?(S.data.members[0]?.id||null):
       formField?.type==="checkbox"?"true":["select","radio"].includes(formField?.type)?formField.options[0]:""};
    renderWorkflowEditor();return;
  }
  if(t.classList.contains("wf-action-type")){
    wfCapture();d.actions[n.index]=WF_DEFAULTS[t.value]();renderWorkflowEditor();return;
  }
  wfCapture();
  if(t.classList.contains("wf-cond-value")&&d.trigger==="form_submitted"&&d.conditions[n.index]?.field==="form_id"){
    renderWorkflowEditor();
  }
};
function wfPaletteAdd(type){
  const d=S.workflowDraft;wfCapture();
  if(WF_TRIGGERS[type]){d.trigger=type;d.conditions=type==="form_submitted"?[wfDefaultCondition(type)]:[];d.actions=[WF_DEFAULTS[wfAllowedActions(type)[0]]()];wfNodeSelect("trigger",0);return}
  if(type==="condition"){if(d.conditions.length>=6)return toast("Maximum 6 conditions","error");d.conditions.push(wfDefaultCondition(d.trigger));wfNodeSelect("condition",d.conditions.length-1);return}
  if(!wfAllowedActions(d.trigger).includes(type))return toast("That action is unavailable for this trigger","error");
  if(d.actions.length>=8)return toast("Maximum 8 actions","error");
  d.actions.push(WF_DEFAULTS[type]());wfNodeSelect("action",d.actions.length-1);
}
document.addEventListener("click",ev=>{
  const component=ev.target.closest("[data-wf-library]");
  if(component&&$("#workflow-editor")){ev.preventDefault();ev.stopImmediatePropagation();wfPaletteAdd(component.dataset.wfLibrary);return}
  const node=ev.target.closest("[data-wf-kind][data-wf-index]");
  if(node&&$("#workflow-editor")&&!ev.target.closest("[data-action]")){
    ev.preventDefault();ev.stopImmediatePropagation();wfCapture();wfNodeSelect(node.dataset.wfKind,Number(node.dataset.wfIndex));
  }
},true);
document.addEventListener("input",ev=>{
  if(ev.target.id==="wf-component-search"){
    const query=ev.target.value.toLowerCase();
    document.querySelectorAll(".wf-component-entry[data-wf-library]").forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(query));
  }
});
let wfDragged=null;
document.addEventListener("dragstart",ev=>{
  const library=ev.target.closest("[data-wf-library]");
  if(library){wfDragged={source:"library",type:library.dataset.wfLibrary};ev.dataTransfer.setData("text/plain",wfDragged.type);return}
  const node=ev.target.closest(".wf-vnode[data-wf-kind]");
  if(node&&node.dataset.wfKind!=="trigger"){
    wfDragged={source:"canvas",kind:node.dataset.wfKind,index:Number(node.dataset.wfIndex)};
    ev.dataTransfer.setData("text/plain",node.dataset.wfKind);return;
  }
});
document.addEventListener("dragover",ev=>{
  if(wfDragged&&ev.target.closest(".wf-drop-zone")){ev.preventDefault();ev.dataTransfer.dropEffect="move"}
});
document.addEventListener("drop",ev=>{
  const zone=ev.target.closest(".wf-drop-zone");if(!zone||!wfDragged)return;
  ev.preventDefault();wfCapture();const d=S.workflowDraft,kind=zone.dataset.wfZone,drag=wfDragged;wfDragged=null;
  if(drag.source==="library"){wfPaletteAdd(drag.type);return}
  if(drag.kind!==kind)return;
  const arr=kind==="action"?d.actions:d.conditions;
  const dest=ev.target.closest(".wf-reorder-item");const target=dest?Number(dest.dataset.wfIndex):arr.length-1;
  if(target===drag.index||target<0||target>=arr.length)return;
  arr.splice(target,0,arr.splice(drag.index,1)[0]);wfNodeSelect(kind,target);
});
document.addEventListener("dragend",()=>{wfDragged=null});

const wfPriorAdopt=workflowAdopt;
workflowAdopt=function(rule){S.wfNode={kind:"trigger",index:0};wfPriorAdopt(rule);if(S.workflowDraft)S.workflowDraft.custom_controls ||= []};

/* v4.0: one automation editor. Form Builder offers a read-only connection summary. */
const wfLegacyEditor=workflowEditor;
workflowEditor=function(){
  return S.managedFormId ? fcPage(true) : wfLegacyEditor();
};
const wfOriginalV4Click=workflowClick;
function wfGetManagedForm(rule){
  if(rule?.trigger!=="form_submitted")return null;
  const action=rule.actions?.find(a=>a.type==="apply_form_connection");
  return action?.form_id||null;
}
async function wfOpenFormAutomation(formId){
  if(!allowedAdmin())return;
  const form=S.data.forms.find(f=>f.id===Number(formId));
  if(!form){toast("Form unavailable in this workspace","error");return}
  // Always retrieve the current saved config; the workflow engine is the single writer.
  const existing=await api(`${wid()}/forms/${form.id}/connections`);
  S.automationConnectionState={formSelected:form.id,connection:existing,
    connectionDraft:fbCopy(existing.config),connectionDirty:false,connectionPreview:null,
    connectionError:null,previewAnswers:{},tab:"connections"};
  S.managedFormId=form.id;
  S.workflowSelected=existing.workflow_id||null;
  S.workflowDraft=null;
  S.workflowPreview=null;
  S.view="workflows";render();
}
function wfLeaveManaged(){
  if(S.automationConnectionState?.connectionDirty &&
     !confirm("Your form automation has unsaved changes. Leave without saving?"))return false;
  S.managedFormId=null;S.automationConnectionState=null;return true;
}
workflowClick=async function(target){
  const action=target.dataset.action;
  if(action==="wf-open-form"){
    if(!wfLeaveManaged())return;
    await wfOpenFormAutomation(Number(target.dataset.id));return;
  }
  if(action==="wf-select"){
    const rule=S.data.workflows.find(x=>x.id===Number(target.dataset.id));
    const fid=wfGetManagedForm(rule);
    if(!wfLeaveManaged())return;
    if(fid){await wfOpenFormAutomation(fid);return}
  }
  if(action==="wf-new"||action==="wf-template"){
    if(!wfLeaveManaged())return;
  }
  if(action==="wf-managed-back"){
    const fid=S.managedFormId;
    if(!wfLeaveManaged())return;
    const form=fbForm(fid);
    if(form)fbAdopt(form);
    FB().tab="connections";
    FB().connection=await api(`${wid()}/forms/${fid}/connections`);
    S.view="formbuilder";render();return;
  }
  if(action==="wf-managed-focus"){
    fcCapture();
    const section=target.dataset.focus;
    const node=document.querySelector(`#fc-page [data-fc-section="${section}"]`);
    node?.scrollIntoView({behavior:"smooth",block:"center"});
    node?.classList.add("wf-selected-section");
    setTimeout(()=>node?.classList.remove("wf-selected-section"),850);
    return;
  }
  return wfOriginalV4Click(target);
};
const wfOriginalV4Capture=wfCapture;
wfCapture=function(){if(S.managedFormId)return;return wfOriginalV4Capture()};
const wfOriginalV4Change=workflowChange;
workflowChange=function(ev){if(S.managedFormId)return;return wfOriginalV4Change(ev)};


/* v4.2 workflow linking, validation and version history. */
const wfV42PreviousClick=workflowClick;
workflowClick=async function(target){
  const action=target.dataset.action;
  if(action==="wf-version-history"){
    if(!S.workflowSelected)return;
    const versions=await api(`/api/workflows/${S.workflowSelected}/versions`);
    const content=versions.map(v=>{
      const d=JSON.parse(v.definition_json);
      return `<div class="card" style="padding:1rem;margin:.5rem 0">
        <strong>Version ${v.version}</strong> · ${esc(v.created_at)}
        <p>${esc(d.name)} · ${d.enabled?"Active":"Paused"} · ${d.actions.length} actions</p>
        <button class="btn" data-action="wf-rollback" data-version="${v.version}">Restore this version</button>
      </div>`;
    }).join("");
    const root=document.querySelector("#workflow-editor");
    root?.querySelector("#wf-v42-history")?.remove();
    root?.insertAdjacentHTML("beforeend",`<section id="wf-v42-history" class="card" style="padding:1rem;margin:1rem 0">
      <h3>Workflow version history</h3><p>Restoring creates a new version. Past versions and run logs remain available.</p>
      ${content||"<p>No versions yet.</p>"}</section>`);
    root?.querySelector("#wf-v42-history")?.scrollIntoView({block:"nearest"});
    return;
  }
  if(action==="wf-rollback"){
    if(!S.workflowSelected||!confirm("Restore this workflow version? Existing run logs remain unchanged."))return;
    await api(`/api/workflows/${S.workflowSelected}/rollback`,{
      method:"POST",body:JSON.stringify({version:Number(target.dataset.version)})});
    S.workflowDraft=null;await refresh();toast("Workflow version restored");return;
  }
  if(action==="wf-validate"){
    if(!S.workflowDraft)return;
    wfCapture();
    try{
      const result=S.workflowSelected?await api(`/api/workflows/${S.workflowSelected}/validate`,{
        method:"POST",body:JSON.stringify(S.workflowDraft)}):
        await api(`${wid()}/workflows/preview`,{method:"POST",body:JSON.stringify({
          workflow:S.workflowDraft,entity_id:S.workflowSampleId})});
      toast(result.valid===false?"Validation failed":"Workflow definition checked");
    }catch(error){toast(error.message||"Validation failed","error")}
    return;
  }
  return wfV42PreviousClick(target);
};
const wfV42PreviousChange=workflowChange;
workflowChange=function(ev){
  const t=ev.target;
  if(t.classList.contains("wf-child-id")){
    wfCapture();
    const n=wfNode();
    if(S.workflowDraft?.actions[n.index]?.type==="run_workflow"){
      S.workflowDraft.actions[n.index].input_mapping={};
      renderWorkflowEditor();
    }
    return;
  }
  return wfV42PreviousChange(ev);
};


/* v4.3 staged publishing: draft changes never alter the active workflow. */
const wfV43PreviousClick=workflowClick;
workflowClick=async function(target){
  const action=target.dataset.action;
  if(action==="wf-save-draft"){
    if(!S.workflowSelected)return toast("Save a new workflow first","error");
    wfCapture();
    try{
      const result=await api(`/api/workflows/${S.workflowSelected}/draft`,{
        method:"POST",body:JSON.stringify(S.workflowDraft)});
      S.workflowDraftBaseVersion=result.base_version;
      toast("Draft saved. Active workflow unchanged.");
    }catch(error){toast(error.message||"Draft was not saved","error")}
    return;
  }
  if(action==="wf-publish-draft"){
    if(!S.workflowSelected)return;
    try{
      const existing=await api(`/api/workflows/${S.workflowSelected}/draft`);
      if(!existing)return toast("Save a draft before publishing","error");
      if(!confirm("Publish draft version? New workflow triggers will use the published definition."))return;
      const result=await api(`/api/workflows/${S.workflowSelected}/publish`,{
        method:"POST",body:JSON.stringify({expected_version:existing.base_version})});
      S.workflowDraft=null;S.workflowDraftBaseVersion=null;
      await refresh();
      toast(`Workflow version ${result.version} published`);
    }catch(error){toast(error.message||"Publish failed","error")}
    return;
  }
  return wfV43PreviousClick(target);
};


/* v4.4 optional separate-person workflow approval. */
const wfPreviousV44Click=workflowClick;
workflowClick=async function(target){
  if(target.dataset.action==="wf-approval"){
    if(!S.workflowSelected)return;
    try{
      const path=`/api/workflows/${S.workflowSelected}/approval`;
      const status=await api(path);
      if(!status.has_draft)return toast("Save a workflow draft first","error");
      if(status.approved)return toast(`Draft already approved by user #${status.approved_by}`);
      if(!confirm("Approve this exact workflow draft? The approver must be the workspace owner and cannot be its author."))return;
      await api(path,{method:"POST",body:"{}"});
      toast("Current draft approved");
    }catch(error){toast(error.message||"Approval unsuccessful","error")}
    return;
  }
  return wfPreviousV44Click(target);
};
