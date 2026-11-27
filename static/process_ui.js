/* M2 Process Execution. Compact role-aware operator commands. */
"use strict";
function processesPage(){
  const defs=S.data.processDefinitions||[], runs=S.data.processInstances||[];
  const stepsOf=d=>d.draft?.steps||d.definition?.steps||[];
  const nameOf=d=>d.draft?.name||d.definition?.name||d.name||"Process";
  return titleRow(allowedAdmin()?primary("New process","process-new"):"")+`
  <section class="card" style="padding:16px;margin-bottom:12px">
    <div class="panel-header"><h2>Published processes</h2><span class="count-chip">${defs.filter(x=>x.published_version).length}</span></div>
    ${defs.length?defs.map(d=>`<div class="work-row" style="padding:12px 4px;gap:12px;align-items:center">
      <div class="work-row-copy" style="flex:1;min-width:0"><strong>${esc(nameOf(d))}</strong>
        <div class="muted">${d.published_version?`v${d.published_version} · `:"Draft · "}${stepsOf(d).length} steps</div></div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">
        ${d.published_version&&allowedEdit()?`<button class="btn sm" data-action="process-start" data-id="${d.id}">${ico("plus",14)} Start</button>`:""}
        ${allowedAdmin()?`<button class="btn sm" data-action="process-edit" data-id="${d.id}" aria-label="Edit ${esc(nameOf(d))}">${ico("edit",14)}</button>
          ${d.draft_revision!==d.published_revision?`<button class="btn sm" data-action="process-publish" data-id="${d.id}" title="Publish saved draft">Publish</button>`:""}`:""}
      </div></div>`).join(""):"<p class='small-note'>No processes available. An administrator can create and publish one.</p>"}
  </section>
  <section class="card" style="padding:16px">
    <div class="panel-header"><h2>Process instances</h2><span class="count-chip">${runs.length}</span></div>
    ${runs.length?runs.map(r=>`<div class="work-row" style="padding:12px 4px;gap:12px;align-items:center">
      <div class="work-row-copy" style="flex:1;min-width:0"><strong>${esc(r.process_name)} <span class="muted">#${r.id}</span></strong>
        <div class="muted">v${r.version} · ${esc(r.current_step_key)} · ${esc(r.status)}</div></div>
      <button class="btn sm" data-action="process-view" data-id="${r.id}">History</button></div>`).join(""):
      "<p class='small-note'>No process instances yet.</p>"}
  </section>`;
}
function processEditModal(id=null){
  if(!allowedAdmin())return;
  const found=S.data.processDefinitions.find(d=>d.id===id);
  const def=found?.draft||{name:"",description:"",steps:[
    {key:"request",title:"Submit request",type:"task"},{key:"review",title:"Review",type:"approval"},
    {key:"execute",title:"Perform work",type:"task"}]};
  const rows=def.steps.map(s=>{
    const {key,title,type,...options}=s;
    return `${key} | ${title} | ${type}${Object.keys(options).length?` | ${JSON.stringify(options)}`:''}`;
  }).join("\n");
  modal(found?"Edit process draft":"New process",`
    ${input("name","Process name",def.name,"text",'required maxlength="120"')}
    ${area("description","Description",def.description||"")}
    <div class="form-field"><label for="process-step-rows">Steps</label>
      <textarea id="process-step-rows" name="step_rows" rows="6" required maxlength="4000">${esc(rows)}</textarea>
      <small class="muted">key | title | type | optional JSON options. Options: required_fields, next, on_reject, routes, assignee_id. Transitions must target later steps.</small></div>
    ${found?`<p class="small-note">Saving a draft does not change published processes or running instances.</p>`:""}
  `,async form=>{
    const d=values(form);
    const steps=d.step_rows.split(/\r?\n/).map(l=>l.trim()).filter(Boolean).map(line=>{
      const [key,title,type,...rest]=line.split("|").map(x=>x.trim());
      if(rest.length>1||!key||!title||!type)throw Error("Use key | title | type | optional JSON on each line");
      const options=rest.length?JSON.parse(rest[0]):{};
      if(!options||typeof options!=="object"||Array.isArray(options))throw Error("Step options must be a JSON object");
      return {key,title,type,...options};
    });
    if(!steps.length)throw Error("Add at least one step");
    const payload={name:d.name,description:d.description,steps};
    if(found){payload.expected_revision=found.draft_revision;
      await api(`${wid()}/process-definitions/${id}`,{method:"PATCH",body:JSON.stringify(payload)});
    }else await api(`${wid()}/process-definitions`,{method:"POST",body:JSON.stringify(payload)});
  },"Save draft");
}
function activeStepId(run){
  return run.step_instances.find(x=>x.step_key===run.current_step_key&&x.status==='active')?.id;
}
async function processViewModal(id){
  const r=await api(`${wid()}/process-instances/${id}`);
  const steps=r.definition.steps.map((s,i)=>{
    const state=r.step_instances.find(x=>x.step_key===s.key);
    const status=state?.status||(r.status==='cancelled'?'Not reached':'Not started');
    return `<div class="work-row" style="padding:8px 0"><span class="count-chip">${i+1}</span>
    <div class="work-row-copy"><strong>${esc(s.title)}</strong><div class="muted">${esc(s.type)} · ${esc(status)}</div></div></div>`;
  }).join("");
  const active=r.definition.steps.find(s=>s.key===r.current_step_key);
  const linked=r.task_links.map(x=>`Task #${x.task_id}`).join(", ")||"None";
  const activeLinks=r.task_links.filter(x=>x.step_instance_id===activeStepId(r));
  const submittedForm=r.form_submissions?.find(x=>x.step_instance_id===activeStepId(r));
  const supplement=activeLinks.slice(1).filter(x=>x.task_status!=="done");
  const secondaryActions=supplement.map(x=>allowedEdit()&&(allowedAdmin()||x.assigned_to===S.user?.id)?
    `<button class="btn sm" data-action="process-complete-task" data-id="${r.id}" data-task-id="${x.task_id}">Complete ${esc(x.task_title||`Task #${x.task_id}`)}</button>`:"").join("");
  const history=r.events.map(e=>`<div class="small-note">${esc(e.created_at)} · ${esc(e.event_type.replaceAll("_"," "))}</div>`).join("");
  const activeStep=r.step_instances.find(x=>x.step_key===r.current_step_key&&x.status==='active');
  const formAction=active?.form_id&&r.status==='active'?submittedForm?
    `<span class="small-note">Form submitted #${submittedForm.id} · v${submittedForm.form_version}</span>`:
    `<button class="btn primary sm" data-action="process-fill-form" data-id="${r.id}" ${allowedEdit()?"":"disabled"}>Fill attached form</button>`:"";
  const actions=r.status==='active'&&activeStep?`
    <div class="form-actions" style="display:flex;gap:8px;flex-wrap:wrap">
      ${allowedEdit()&&(active.type!=='approval'||(allowedAdmin()&&r.started_by!==S.user?.id))?active.type==='approval'?`
        <button type="button" class="btn primary sm" data-action="process-advance" data-id="${r.id}" data-decision="approve">Approve</button>
        <button type="button" class="btn sm" data-action="process-advance" data-id="${r.id}" data-decision="reject">Reject</button>`:
        `<button type="button" class="btn primary sm" data-action="process-advance" data-id="${r.id}" data-decision="complete">Complete step</button>`:""}
      ${formAction}
      ${secondaryActions}
      ${allowedAdmin()?`<button type="button" class="btn sm" data-action="process-reassign" data-id="${r.id}">Reassign</button>
        <button type="button" class="btn sm" data-action="process-cancel" data-id="${r.id}">Cancel process</button>`:""}
    </div>`:"";
  modal(`${esc(r.definition.name)} · v${r.version}`,`
    <div class="small-note">Instance #${r.id} · ${esc(r.status)} · Current: ${esc(r.current_step_key)}</div>
    <section style="margin:12px 0">${steps}</section>
    ${active?.required_fields?.length&&r.status==='active'?`<p class="small-note">Required: ${active.required_fields.map(esc).join(', ')}</p>`:""}
    ${actions}
    <div class="small-note">Linked work: ${esc(linked)}</div>
    <div class="task-extra-heading"><h3>Execution history</h3></div>${history||"No events"}
  `,null,"Close");
}
async function processAdvance(id,decision){
  const run=await api(`${wid()}/process-instances/${id}`);
  if(run.status!=='active')throw Error('Process is already closed');
  const step=run.definition.steps.find(s=>s.key===run.current_step_key);
  const data={};
  for(const field of (decision==='reject'?[]:step.required_fields||[])){
    if(step.field_map && Object.hasOwn(step.field_map,field))continue;
    const value=prompt(`Required — ${field}`);
    if(value===null)return;
    data[field]=value;
  }
  for(const route of step.routes||[]){
    if(step.field_map && Object.hasOwn(step.field_map,route.field))continue;
    if(Object.hasOwn(data,route.field))continue;
    const value=prompt(`Routing value — ${route.field} (optional)`);
    if(value===null)return;
    if(value!==''){
      data[route.field]=typeof route.equals==='number'?Number(value):
        typeof route.equals==='boolean'?value.toLowerCase()==='true':value;
    }
  }
  for(const route of step.routes||[]){
    if(Object.hasOwn(data,route.field)&&typeof route.equals==='number')data[route.field]=Number(data[route.field]);
    if(Object.hasOwn(data,route.field)&&typeof route.equals==='boolean')data[route.field]=String(data[route.field]).toLowerCase()==='true';
  }
  const req={expected_step_key:step.key,decision,data,idempotency_key:crypto.randomUUID()};
  const result=await api(`${wid()}/process-instances/${id}/advance`,{method:'POST',body:JSON.stringify(req)});
  await refresh();toast(result.status==='completed'?'Process completed':`Step ${step.title} recorded`);
  await processViewModal(id);
}
