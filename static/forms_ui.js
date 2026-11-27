/* TaskAFDY Forms Studio v3.8 — internal members only. */
"use strict";
const FB_TYPES={
  text:["Short answer","Aa"],
  textarea:["Long answer","¶"],
  email:["Email address","@"],
  number:["Number","№"],
  date:["Date","▦"],
  select:["Dropdown","⌄"],
  radio:["Single choice","◉"],
  checkbox:["Yes / No","☑"],
  file:["File attachment","⇧"]
};
const FB_DEFAULT_OPTIONS=["Option 1","Option 2"];
const fbCopy=v=>JSON.parse(JSON.stringify(v));
const fbNew=()=>({name:"Untitled internal form",description:"",status:"draft",
  submit_roles:["owner","admin","member"],fields:[],steps:[],autofill:null,version:1});
const fbInitial=()=>({formSelected:null,formDraft:null,fieldSelected:null,formId:null,
  fillMode:false,fillStep:0,stepSelected:null,submissionSelected:null,submissions:[],formPreview:false,dirty:false,inspectorOpen:false,
  tab:"design",connection:null,connectionDraft:null,connectionDirty:false,connectionPreview:null,connectionError:null,previewAnswers:{}});
Object.assign(S, {formsState:fbInitial()});
const FB=()=>S.formsState;
const fbForm=id=>S.data.forms.find(f=>f.id===id);
const fbStatusLabel=s=>({published:"Published",draft:"Draft",archived:"Archived"}[s]||s);
function fbAdopt(form=null){
  const state=FB();
  state.formSelected=form?.id||null;
  state.formDraft=fbCopy(form||fbNew());
  state.fieldSelected=state.formDraft.fields?.[0]?.id||null;
  state.stepSelected=state.formDraft.steps?.[0]?.id||null;
  state.formPreview=false;state.dirty=false;state.inspectorOpen=false;
  state.tab="design";state.connection=null;state.connectionDraft=null;
  state.connectionDirty=false;state.connectionPreview=null;state.connectionError=null;state.previewAnswers={};
}
function fbFieldDefault(type){
  const existing=new Set((FB().formDraft?.fields||[]).map(f=>f.id));
  let i=1;while(existing.has(`${type}_${i}`))i++;
  return {id:`${type}_${i}`,type,label:FB_TYPES[type][0],help:"",placeholder:"",
    required:false,options:["select","radio"].includes(type)?[...FB_DEFAULT_OPTIONS]:[],show_if:null,
    ...(FB().formDraft.steps?.length?{step_id:FB().stepSelected||FB().formDraft.steps[0].id}:{})};
}
function fbEnsure(){
  if(FB().formDraft)return;
  fbAdopt(S.data.forms[0]||null);
}
function fbChoiceOptions(items,selected){return items.map(x=>`<option value="${esc(x[0])}" ${String(x[0])===String(selected)?"selected":""}>${esc(x[1])}</option>`).join("")}
function formsPage(){
  const list=S.data.forms.filter(x=>x.status==="published"),admin=allowedAdmin();
  return `${titleRow(admin?`<button class="btn primary" data-nav="formbuilder">${ico("plus",16)} Build a form</button>`:"")}
    ${!list.length?`<section class="fb-welcome"><div><h2>Employee forms</h2><p>Published internal forms appear here.</p></div>
      <span class="fb-welcome-mark">${ico("form",38)}</span></section>`:""}
    <div class="fb-list-top"><h3>Available forms <span class="fb-muted-count">${list.length}</span></h3></div>
    <section class="fb-form-directory">
      ${list.length?list.map(f=>`<article class="fb-directory-card">
        <div class="fb-icon">${ico("form",21)}</div>

        <h3>${esc(f.name)}</h3>${f.description?`<p>${esc(f.description)}</p>`:""}
        <div class="fb-directory-footer"><span>${f.fields.length} fields</span>
           <div class="fb-directory-actions"><button class="btn sm" data-action="form-submissions" data-id="${f.id}">History</button>
           <button class="btn primary sm" data-action="form-open" data-id="${f.id}">Open ${ico("arrow",14)}</button></div></div>
      </article>`).join(""):empty("No internal forms available","When an administrator publishes an employee form, it will appear here.",admin?`<button class="btn primary" data-nav="formbuilder">Open Form Builder</button>`:"")}
    </section>
    <section class="fb-recent card"><div class="fb-recent-head"><strong>My recent submissions</strong><span>${S.data.myFormSubmissions.length} in your workspace</span></div>
       ${S.data.myFormSubmissions.slice(0,6).map(r=>`<button class="fb-recent-row" data-action="form-my-response" data-id="${r.id}">
         <span>${ico("form",16)}<span><strong>${esc(r.form_name)}</strong><small>${esc(r.created_at)}</small></span></span>
         <span class="fb-status ${esc(r.status)}">${esc(r.status.replace("_"," "))}</span></button>`).join("")||`<p class="fb-recent-empty">You haven't submitted a form yet.</p>`}
    </section>
`;
}
function fbBuilderPage(){
  fbEnsure();
  if(FB().tab==="connections")return fcSummaryPage();
  const d=FB().formDraft;
  const formList=S.data.forms;
  const selected=FB().fieldSelected;
  const field=d.fields.find(x=>x.id===selected);
  const dirty=FB().dirty?" · Unsaved changes":"";
  return `<div class="fb-builder-head card">
      <div><h1 class="page-title">Form Builder</h1></div>
      <div class="fb-builder-ops">
          <button class="icon-action" data-nav="forms" title="Employee forms" aria-label="Open employee forms">${ico("forms",19)}</button>
         <span class="fb-status ${d.status}">${esc(fbStatusLabel(d.status))}${esc(dirty)}</span>
         <button class="btn" data-action="form-autofill-config">Autofill setup</button>
         ${FB().formSelected?`<button class="btn sm" data-action="form-history" title="Restore an earlier form version">${ico("undo",14)} Versions</button>`:""}
         <button class="btn" data-action="form-save">Save draft</button>
         <button class="btn primary" data-action="form-publish">Publish</button>
      </div>
    </div>
    <div class="fc-main-tabs" role="tablist" aria-label="Form Builder sections">
       <button class="fc-tab active" role="tab" aria-selected="true" data-action="form-tab" data-tab="design">Design</button>
       <button class="fc-tab" role="tab" aria-selected="false" data-action="form-tab" data-tab="connections" ${!FB().formSelected?"disabled title='Save this form first'":""}>Connections</button>
       ${FB().formSelected?`<button class="fc-tab" data-action="form-submissions" data-id="${FB().formSelected}">Responses</button>`:""}
     </div>
    <div class="fb-layout">
      <aside class="fb-library card">
        <div class="fb-aside-head"><strong>Forms</strong><button class="fb-small-plus" data-action="form-new" aria-label="Create a new form">${ico("plus",15)}</button></div>
        <div class="fb-form-list">${formList.map(form=>`<button class="fb-form-choice ${FB().formSelected===form.id?"active":""}" data-action="form-select" data-id="${form.id}">
          <span class="fb-form-choice-icon">${ico("form",17)}</span><span><strong>${esc(form.name)}</strong><small>${esc(fbStatusLabel(form.status))} · ${form.fields.length} fields</small></span></button>`).join("")}
          ${!formList.length?'<div class="fb-aside-note">No saved forms yet. Start with a field below.</div>':""}</div>
        <div class="fb-divider"></div>
        <div class="fb-aside-head"><strong>Fields</strong></div>
        <div class="fb-type-list">${Object.entries(FB_TYPES).map(([type,[label,icon]])=>`<button type="button" class="fb-type-button" draggable="true" data-fb-palette="${type}" title="Add ${esc(label)}">
          <span class="fb-type-icon">${esc(icon)}</span><span>${esc(label)}</span><span class="fb-type-plus">+</span></button>`).join("")}</div>

      </aside>
      <section class="fb-canvas">
        <div class="fb-stage-controls card">
          <div class="fb-stage-tabs">${(d.steps||[]).map((step,i)=>`<button class="btn sm ${FB().stepSelected===step.id?'primary':''}" type="button" data-action="form-stage-select" data-step="${esc(step.id)}" title="Select stage ${i+1}">${i+1}. ${esc(step.title)}</button>`).join("")}
          ${!d.steps?.length?`<span class="fb-stage-hint">Single-page form</span>`:""}
          <button class="btn sm" type="button" data-action="form-stage-add" ${d.steps?.length>=8?'disabled':''}>+ Stage</button></div>
          ${d.steps?.length?`<div class="fb-stage-edit"><label for="fb-stage-title">Stage</label><input id="fb-stage-title" maxlength="80" value="${esc(d.steps.find(step=>step.id===FB().stepSelected)?.title||d.steps[0].title)}" aria-label="Selected stage title">
          <button type="button" class="btn sm" data-action="form-stage-up" title="Move stage earlier" aria-label="Move stage earlier">↑</button>
          <button type="button" class="btn sm" data-action="form-stage-down" title="Move stage later" aria-label="Move stage later">↓</button>
          <button type="button" class="btn sm" data-action="form-stage-remove" title="Remove selected stage">Remove stage</button></div>`:""}
        </div>
        <div class="fb-canvas-toolbar"><span>${ico("form",15)} Preview</span>
          <span>${d.fields.length} fields</span></div>
        <div class="fb-paper card">
          <div class="fb-paper-top"><div class="fb-paper-accent"></div>
            <label for="fb-title">Form title</label><input id="fb-title" value="${esc(d.name)}" maxlength="120" placeholder="Form name">
            <label for="fb-description">Instructions</label><textarea id="fb-description" rows="2" maxlength="800" placeholder="A short description for employees">${esc(d.description)}</textarea></div>
          <div class="fb-paper-fields" id="fb-paper-fields" data-fb-drop="fields">
            ${d.fields.map((f,i)=>`${d.steps?.length&&(i===0||d.fields[i-1].step_id!==f.step_id)?`<div class="fb-stage-divider">${esc(d.steps.find(step=>step.id===f.step_id)?.title||"Stage")}</div>`:""}<div class="fb-field-shell ${selected===f.id?"selected":""}" draggable="true" data-fb-field="${esc(f.id)}" tabindex="0" role="button" aria-label="Edit ${esc(f.label)}" aria-pressed="${selected===f.id}">
              <div class="fb-field-top"><span class="fb-field-index">${String(i+1).padStart(2,"0")}</span><strong>${esc(f.label)}</strong>
                ${f.required?'<span class="fb-req">Required</span>':""}
                <span class="fb-grip" aria-hidden="true">⠿</span></div>
              ${f.help?`<p class="fb-field-help">${esc(f.help)}</p>`:""}
              <div class="fb-field-sample">${fbExample(f)}</div>
              ${f.show_if?`<small class="fb-conditional">${f.show_if.all||f.show_if.any?
        `Advanced condition: ${f.show_if.all?"ALL":"ANY"} of ${(f.show_if.all||f.show_if.any).length} rules`:
        `Visible when ${esc(d.fields.find(x=>x.id===f.show_if.field)?.label||f.show_if.field)} = ${esc(String(f.show_if.equals??f.show_if.not_equals))}`}</small>`:""}
              <div class="fb-field-move"><button data-action="form-up" data-id="${esc(f.id)}" ${i===0?"disabled":""} aria-label="Move ${esc(f.label)} up">↑</button>
                 <button data-action="form-down" data-id="${esc(f.id)}" ${i===d.fields.length-1?"disabled":""} aria-label="Move ${esc(f.label)} down">↓</button>
                 <button data-action="form-remove" data-id="${esc(f.id)}" aria-label="Remove ${esc(f.label)}">Remove</button></div>
            </div>`).join("")}
            ${!d.fields.length?`<div class="fb-drop-empty">${ico("plus",26)}<h3>Start with a field</h3>
                <p>Choose an input from the library or drag it here. No coding needed.</p></div>`:""}
          </div>
          <button class="fb-insert-cta" data-action="form-add" data-type="text">+ Add a field</button>

        </div>
        <div class="fb-canvas-after">
          <div class="fb-config-note">${ico("workflows",17)} <div><strong>Connect your workflow</strong><p>Use a <b>Form submitted</b> trigger in the Workflow Builder. Submitted answers can become Work Items or tasks using <code>{{answer.field_key}}</code>.</p></div>
             <button class="btn sm" data-nav="workflows">Workflows ${ico("arrow",13)}</button></div>
        </div>
      </section>
      <div class="fb-inspector-backdrop ${FB().inspectorOpen?"open":""}" data-action="form-close-settings"></div>
      <aside class="fb-inspector card ${FB().inspectorOpen?"open":""}" aria-label="Field settings">
        <div class="fb-property-top"><strong>Properties</strong><span>${field?esc(FB_TYPES[field.type]?.[0]):"Form"}</span>
          <button class="fb-property-close" data-action="form-close-settings" aria-label="Close field settings">✕</button></div>
        ${field?fbProperties(d,field):`<div class="fb-blank-props"><span>${ico("form",32)}</span><h3>Select a field</h3>
           <p>Click any field on the form to customize its label, validation, options and visibility.</p></div>`}
        <div class="fb-properties-footer"><div class="fb-role-title">Who can submit?</div>
          ${[["owner","Owners"],["admin","Admins"],["member","Employees"]].map(([role,label])=>`<label class="fb-role-check"><input type="checkbox" data-fb-role="${role}" ${d.submit_roles.includes(role)?"checked":""}>${label}</label>`).join("")}
          <p>Only signed-in members of this workspace can access published forms. Review access is admin-only.</p>
          ${FB().formSelected?`<div class="fb-bottom-actions"><button class="btn sm" data-action="form-submissions" data-id="${FB().formSelected}">View responses</button>
          ${d.status==="published"?`<button class="btn sm" data-action="form-unpublish">Unpublish</button>`:""}
          ${d.status!=="archived"?`<button class="btn sm" data-action="form-archive">Archive</button>`:""}
          </div>`:""}
        </div>
      </aside>
    </div>`;
}
function fbExample(f){
  if(f.type==="textarea")return `<div class="fb-fake-textarea">Long-form response</div>`;
  if(f.type==="checkbox")return `<div class="fb-fake-check">□ Yes</div>`;
  if(f.type==="radio")return f.options.map(o=>`<div class="fb-fake-radio">◯ ${esc(o)}</div>`).join("");
  if(f.type==="select")return `<div class="fb-fake-input">${esc(f.options[0]||"Select an option")} <span>⌄</span></div>`;
  if(f.type==="file")return `<div class="fb-fake-upload">⇧ &nbsp; Choose PDF, image or text file</div>`;
  return `<div class="fb-fake-input">${esc(f.placeholder||({number:"Enter a number",date:"Choose a date",email:"name@example.com"}[f.type]||"Type your answer"))}</div>`;
}
function fbProperties(d,f){
  const parents=d.fields.slice(0,d.fields.findIndex(x=>x.id===f.id)).filter(x=>["select","radio","checkbox"].includes(x.type));
  const complex=f.show_if&&(f.show_if.all||f.show_if.any);
  const parent=d.fields.find(x=>x.id===f.show_if?.field);
  return `<div class="fb-property-body">
     <label for="fb-field-label">Field label</label><input id="fb-field-label" maxlength="100" value="${esc(f.label)}">
     <details class="settings-advanced"><summary>${ico("info",15)} Advanced mapping</summary>
       <label for="fb-field-id">Field key</label><input id="fb-field-id" maxlength="32" value="${esc(f.id)}" spellcheck="false">
       <p class="fb-prop-hint">Workflow token: <code>{{answer.${esc(f.id)}}}</code></p></details>
     ${d.steps?.length?`<label for="fb-field-step">Stage</label><select id="fb-field-step">${fbChoiceOptions(d.steps.map(st=>[st.id,st.title]),f.step_id||d.steps[0].id)}</select>`:""}
     <label for="fb-field-type">Input component</label><select id="fb-field-type">${fbChoiceOptions(Object.entries(FB_TYPES).map(([k,v])=>[k,v[0]]),f.type)}</select>
     <label for="fb-field-help">Help text</label><textarea id="fb-field-help" rows="2" maxlength="220" placeholder="An optional note for employees">${esc(f.help||"")}</textarea>
     ${!["checkbox","file","radio"].includes(f.type)?`<label for="fb-field-placeholder">Placeholder</label><input id="fb-field-placeholder" maxlength="120" value="${esc(f.placeholder||"")}">`:""}
     ${["select","radio"].includes(f.type)?`<label for="fb-field-options">Choices <small>one per line</small></label><textarea id="fb-field-options" rows="5" maxlength="1500" placeholder="Option 1&#10;Option 2">${esc(f.options.join("\n"))}</textarea>`:""}
     <label class="fb-toggle-line"><input id="fb-field-required" type="checkbox" ${f.required?"checked":""}> Required field</label>
     <div class="fb-props-section"><strong>Conditional visibility</strong>
        <p>Show this field based on earlier answers, including conditional answers.</p>
        ${complex?`<p>Advanced ${f.show_if.all?"ALL":"ANY"} rule (${(f.show_if.all||f.show_if.any).length} comparisons)</p>`:
         `<label for="fb-when-field">Show when</label><select id="fb-when-field"><option value="">Always visible</option>${fbChoiceOptions(parents.map(p=>[p.id,p.label]),f.show_if?.field)}</select>
         ${parent?`<label for="fb-when-equals">Matches</label><select id="fb-when-equals">${fbChoiceOptions(parent.type==="checkbox"?[[true,"Yes"],[false,"No"]]:parent.options.map(o=>[o,o]),f.show_if?.equals)}</select>`:""}`}
        <button class="btn sm" type="button" data-action="form-condition-advanced">Configure AND / OR rules</button>
        ${f.show_if?'<button class="btn sm" type="button" data-action="form-condition-clear">Clear condition</button>':""}
      </div>
      <p class="fb-prop-hint">Up to 8 comparisons using earlier dropdown, choice or checkbox fields.</p>
   </div>`;
}
function fbCapture(){
  const root=document.querySelector(".fb-layout"),d=FB().formDraft;
  if(!root||!d)return;
  const previous=JSON.stringify(d);
  d.name=root.querySelector("#fb-title")?.value??d.name;
  d.description=root.querySelector("#fb-description")?.value??d.description;
  const selectedStep=d.steps?.find(step=>step.id===FB().stepSelected);
  if(selectedStep)selectedStep.title=root.querySelector("#fb-stage-title")?.value??selectedStep.title;
  const roles=[...root.querySelectorAll("[data-fb-role]")].filter(el=>el.checked).map(el=>el.dataset.fbRole);
  d.submit_roles=roles;
  const selected=FB().fieldSelected,f=d.fields.find(x=>x.id===selected);
  if(!f){if(JSON.stringify(d)!==previous)FB().dirty=true;return;}
  const oldid=f.id;
  const label=root.querySelector("#fb-field-label")?.value;
  if(label!==undefined)f.label=label;
  const key=root.querySelector("#fb-field-id")?.value;
  if(key!==undefined && key!==oldid){
    f.id=key;
    d.fields.forEach(x=>fbRenameCondition(x.show_if,oldid,key));
    FB().fieldSelected=key;
  }
  f.help=root.querySelector("#fb-field-help")?.value??f.help;
  f.placeholder=root.querySelector("#fb-field-placeholder")?.value??f.placeholder;
  f.required=!!root.querySelector("#fb-field-required")?.checked;
  if(["select","radio"].includes(f.type)){
    const options=root.querySelector("#fb-field-options")?.value;
    if(options!==undefined)f.options=options.split("\n").map(x=>x.trim()).filter(Boolean);
  }
  const source=root.querySelector("#fb-when-field")?.value||"";
  if(source){
    const parent=d.fields.find(x=>x.id===source);
    let equals=root.querySelector("#fb-when-equals")?.value;
    if(equals===undefined || equals==="")equals=parent?.type==="checkbox"?"true":parent?.options[0]||"";
    f.show_if={field:source,equals:parent?.type==="checkbox"?equals==="true":equals};
  } else if(!(f.show_if&&(f.show_if.all||f.show_if.any)))f.show_if=null;
  if(JSON.stringify(d)!==previous)FB().dirty=true;
}
function fbConditionRefs(when){
  if(!when)return [];
  return (when.all||when.any||[when]).map(rule=>rule.field);
}
function fbRenameCondition(when,oldid,newid){
  if(!when)return;
  (when.all||when.any||[when]).forEach(rule=>{if(rule.field===oldid)rule.field=newid});
}
function fbConditionValidOnOrder(field,fields,index){
  return fbConditionRefs(field.show_if).every(ref=>{
    const at=fields.findIndex(x=>x.id===ref);
    return at>=0&&at<index;
  });
}
function fbConditionVisible(when,answers){
  if(!when)return true;
  const check=rule=>{
    if(!Object.prototype.hasOwnProperty.call(answers,rule.field))return false;
    if("equals" in rule)return answers[rule.field]===rule.equals;
    return answers[rule.field]!==rule.not_equals;
  };
  if(when.all)return when.all.every(check);
  if(when.any)return when.any.some(check);
  return check(when);
}
function fbFieldsChangedOnClick(){
  fbCapture();
}
function fbRenderBuilder(){if(S.view==="formbuilder"){const root=document.querySelector(".content");if(root)root.innerHTML=fbBuilderPage()}}
function fbSelectField(id){
  fbCapture();FB().fieldSelected=id;FB().inspectorOpen=true;fbRenderBuilder();
  if(window.innerWidth>760)document.querySelector(".fb-property-body input")?.focus();
}
function fbAddField(type,index=null){
  fbCapture();
  if(!FB_TYPES[type])return;
  const d=FB().formDraft;
  if(d.fields.length>=35)return toast("A form can have up to 35 fields","error");
  const field=fbFieldDefault(type);
  if(index===null||index<0||index>d.fields.length){
    if(d.steps?.length){
      const order=Object.fromEntries(d.steps.map((step,i)=>[step.id,i]));
      const next=d.fields.findIndex(existing=>order[existing.step_id]>order[field.step_id]);
      d.fields.splice(next<0?d.fields.length:next,0,field);
    }else d.fields.push(field);
  }else{
    if(d.steps?.length)field.step_id=d.fields[index]?.step_id||d.steps[d.steps.length-1].id;
    d.fields.splice(index,0,field);
  }
  FB().fieldSelected=field.id;FB().inspectorOpen=true;FB().dirty=true;fbRenderBuilder();
}
function fbShiftField(id,delta){
  fbCapture();
  const d=FB().formDraft,i=d.fields.findIndex(x=>x.id===id),j=i+delta;
  if(i<0||j<0||j>=d.fields.length)return;
  if(d.steps?.length&&d.fields[i].step_id!==d.fields[j].step_id){
    return toast("Move fields between stages using Field settings → Stage","error");
  }
  [d.fields[i],d.fields[j]]=[d.fields[j],d.fields[i]];
  // Conditions must only reference earlier fields; remove invalid references.
  d.fields.forEach((f,k)=>{if(f.show_if&&!fbConditionValidOnOrder(f,d.fields,k))f.show_if=null});
  FB().dirty=true;fbRenderBuilder();
}
function fbEnsureStages(){
  const d=FB().formDraft;
  if(d.steps?.length)return;
  d.steps=[{id:"stage_1",title:"Stage 1",description:""}];
  d.fields.forEach(f=>f.step_id="stage_1");
  FB().stepSelected="stage_1";
}
function fbAddStage(){
  fbCapture();const d=FB().formDraft;fbEnsureStages();
  if(d.steps.length>=8)return toast("Maximum eight form stages","error");
  let n=1;while(d.steps.some(x=>x.id===`stage_${n}`))n++;
  const id=`stage_${n}`;
  d.steps.push({id,title:`Stage ${d.steps.length+1}`,description:""});
  FB().stepSelected=id;FB().dirty=true;fbRenderBuilder();
}
function fbMoveStage(delta){
  fbCapture();const d=FB().formDraft;
  const at=d.steps?.findIndex(step=>step.id===FB().stepSelected),to=at+delta;
  if(at<0||to<0||to>=d.steps.length)return;
  [d.steps[at],d.steps[to]]=[d.steps[to],d.steps[at]];
  const order=Object.fromEntries(d.steps.map((step,i)=>[step.id,i]));
  d.fields.sort((a,b)=>order[a.step_id]-order[b.step_id]);
  d.fields.forEach((f,i)=>{if(f.show_if&&!fbConditionValidOnOrder(f,d.fields,i))f.show_if=null});
  FB().dirty=true;fbRenderBuilder();
}
function fbRemoveStage(){
  fbCapture();const d=FB().formDraft;if(!d.steps?.length)return;
  const at=d.steps.findIndex(step=>step.id===FB().stepSelected);
  if(d.steps.length===1){d.steps=[];d.fields.forEach(f=>delete f.step_id);FB().stepSelected=null;}
  else{
    const replacement=d.steps[at>0?at-1:at+1];
    d.fields.forEach(f=>{if(f.step_id===FB().stepSelected)f.step_id=replacement.id});
    d.steps.splice(at,1);FB().stepSelected=replacement.id;
    const order=Object.fromEntries(d.steps.map((step,i)=>[step.id,i]));
    d.fields.sort((a,b)=>order[a.step_id]-order[b.step_id]);
    d.fields.forEach((f,i)=>{if(f.show_if&&!fbConditionValidOnOrder(f,d.fields,i))f.show_if=null});
  }
  FB().dirty=true;fbRenderBuilder();
}
function fbMoveFieldToStage(key,stepId){
  const d=FB().formDraft,source=d.fields.find(f=>f.id===key);
  if(!source||!d.steps?.some(s=>s.id===stepId))return;
  source.step_id=stepId;FB().stepSelected=stepId;
  const order=Object.fromEntries(d.steps.map((st,i)=>[st.id,i]));
  d.fields.sort((a,b)=>order[a.step_id]-order[b.step_id]);
  d.fields.forEach((f,i)=>{if(f.show_if&&!fbConditionValidOnOrder(f,d.fields,i))f.show_if=null});
  FB().dirty=true;fbRenderBuilder();
}
async function fbHistory(){
  if(!FB().formSelected)return;
  const versions=await api(`/api/forms/${FB().formSelected}/versions`);
  modal("Form versions",`<p>Restoring creates a new version; historical submissions are unchanged.</p>
    <div class="fb-version-list">${versions.map(v=>`<div class="fb-version-row"><span>Version ${v.version}</span>
    <button type="button" class="btn sm" data-action="form-rollback" data-version="${v.version}">Restore</button></div>`).join("")}</div>`);
}
async function fbRollback(version){
  const id=FB().formSelected;if(!id)return;
  if(!confirm(`Restore version ${version}? A new published version will be created.`))return;
  const out=await api(`/api/forms/${id}/rollback`,{method:"POST",body:JSON.stringify({version})});
  closeModal();await refresh();fbAdopt(fbForm(id));render();
  toast(`Version ${version} restored as version ${out.version}`);
}
function fbCheckClient(d,status){
  if(!d.name?.trim())return "Enter a form title.";
  if(status==="published"&&!d.fields.length)return "Add at least one field before publishing.";
  if(!d.submit_roles?.length)return "Allow at least one internal role to submit.";
  const keys=new Set();
  for(const field of d.fields){
    if(!/^[a-z][a-z0-9_]*$/.test(field.id)||field.id.length>32||keys.has(field.id))
      return "Field keys must be unique lowercase names using letters, numbers and underscores.";
    keys.add(field.id);
    if(!field.label.trim())return "All fields need labels.";
    if(["select","radio"].includes(field.type)&&field.options.length<2)
      return `Add at least two choices to ${field.label}.`;
  }
  return "";
}
async function fbSave(status){
  fbCapture();const state=FB(),d=state.formDraft;
  if(status)d.status=status;
  const warning=fbCheckClient(d,d.status);
  if(warning)return toast(warning,"error");
  if(!state.formSelected){
    const saved=await api(`${wid()}/forms`,{method:"POST",body:JSON.stringify(d)});
    await refresh();fbAdopt(fbForm(saved.id));S.view="formbuilder";render();
    return toast(status==="published"?"Form published":"Draft created");
  }
  const id=state.formSelected,base=fbForm(id);
  const definition={name:d.name,description:d.description,status:d.status,
    submit_roles:d.submit_roles,fields:d.fields,steps:d.steps||[],autofill:d.autofill};
  const draft=await api(`/api/forms/${id}/draft`,{method:"POST",body:JSON.stringify(definition)});
  if(status){
    const impact=await api(`/api/forms/${id}/impact`,{method:"POST",body:JSON.stringify(draft.definition)});
    if(impact.blocked)return toast("Cannot publish: "+impact.blockers.join("; "),"error");
    await api(`/api/forms/${id}/publish`,{method:"POST",body:JSON.stringify({expected_version:base.version})});
  }
  await refresh();fbAdopt(fbForm(id));
  if(!status){state.formDraft=fbCopy(draft.definition);state.dirty=false}
  S.view="formbuilder";render();
  toast(status?"Form version published":"Draft saved — live form unchanged");
}
async function fbFormListPageSelected(id){
  const found=fbForm(id);
  if(found){
    fbAdopt(found);
    const pending=await api(`/api/forms/${id}/draft`);
    if(pending?.definition){FB().formDraft=fbCopy(pending.definition);FB().stepSelected=FB().formDraft.steps?.[0]?.id||null}
    S.view="formbuilder";render();
  }
}
async function fbSubmissionList(fid){
  FB().formId=fid;
  FB().submissions=await api(`${wid()}/forms/${fid}/submissions`);
  FB().submissionSelected=FB().submissions[0]?.id||null;
  S.view="formsubmissions";render();
}
function fbFormOpen(id){
  const form=fbForm(id);
  if(!form||form.status!=="published")return toast("This form is not available","error");
  FB().formId=id;FB().fillMode=true;FB().formPreview=false;FB().fillStep=0;
  S.view="formfill";render();
}
function fbFieldInput(f){
  const inputId="fb-answer-"+f.id, req=f.required?"required":"";
  const placeholder=f.placeholder?`placeholder="${esc(f.placeholder)}"`:"";
  if(f.type==="textarea")return `<textarea id="${inputId}" data-fb-answer="${f.id}" maxlength="4000" rows="4" ${placeholder} ${req}></textarea>`;
  if(f.type==="checkbox")return `<label class="fb-answer-boolean"><input id="${inputId}" type="checkbox" data-fb-answer="${f.id}" ${req}> <span>Yes</span></label>`;
  if(f.type==="select")return `<select id="${inputId}" data-fb-answer="${f.id}" ${req}><option value="">Choose an option</option>${f.options.map(o=>`<option value="${esc(o)}">${esc(o)}</option>`).join("")}</select>`;
  if(f.type==="radio")return `<div class="fb-radio-options">${f.options.map((o,i)=>`<label><input type="radio" name="fb-radio-${f.id}" data-fb-answer="${f.id}" value="${esc(o)}" ${req&&i===0?"required":""}>${esc(o)}</label>`).join("")}</div>`;
  if(f.type==="file")return `<input id="${inputId}" type="file" data-fb-answer="${f.id}" accept=".pdf,.png,.jpg,.jpeg,.txt" ${req}><small class="fb-file-help">PDF, PNG, JPEG or TXT · 512 KiB max · stored locally</small>`;
  return `<input id="${inputId}" data-fb-answer="${f.id}" type="${f.type==="number"?"number":f.type==="email"?"email":f.type==="date"?"date":"text"}"
    ${f.type==="number"?'step="any"':""} maxlength="${f.type==="text"?"500":"254"}" ${placeholder} ${req}>`;
}
function fbFillPage(){
  const form=fbForm(FB().formId);
  if(!form)return empty("Form not found","Return to My Forms and choose an available form.",'<button class="btn" data-nav="forms">My Forms</button>');
  const steps=form.steps?.length?form.steps:[{id:"single",title:"Details",description:""}];
  const active=Math.min(FB().fillStep||0,steps.length-1);
  return `<div class="fb-fill-shell"><div class="fb-fill-top"><button class="btn sm" data-nav="forms">← All forms</button><span>${ico("lock",15)} INTERNAL USE ONLY</span></div>
    <div class="fb-fill-card card"><div class="fb-fill-accent"></div><div class="fb-fill-intro">
       <span class="eyebrow">TASKAFDY / INTERNAL FORMS</span><h1>${esc(form.name)}</h1><p>${esc(form.description||"Fill in the details below. Your response is saved within this workspace.")}</p>
       <div class="fb-fill-meta"><span>${form.fields.length} fields</span><span>Workspace members only</span></div></div>
       ${steps.length>1?`<nav class="fb-fill-stages" aria-label="Form progress">${steps.map((step,i)=>`<span class="fb-fill-stage ${i===active?"active":""}" ${i===active?'aria-current="step"':''}>${i+1}. ${esc(step.title)}</span>`).join("")}</nav>`:""}
       <form id="fb-fill-form">
         ${form.autofill?`<div class="fb-autofill card" style="padding:12px;margin:12px 0">
           <p>Enter ${esc(form.fields.find(f=>f.id===form.autofill.lookup_form_field)?.label||"a lookup value")} below,
             then choose <strong>Autofill from records</strong>. Only records you are permitted to view are used.</p>
           <button type="button" class="btn" data-action="form-autofill">Autofill from records</button></div>`:""}
         ${form.fields.map((field,i)=>`<div class="fb-answer-row" data-fb-step="${esc(field.step_id||steps[0].id)}" data-fb-input-row="${esc(field.id)}" ${steps[active].id!==(field.step_id||steps[0].id)?"hidden":""}>
          <label for="fb-answer-${esc(field.id)}"><span class="fb-answer-num">${String(i+1).padStart(2,"0")}</span>${esc(field.label)} ${field.required?'<em>*</em>':""}</label>
          ${field.help?`<p class="fb-answer-help">${esc(field.help)}</p>`:""}
          ${fbFieldInput(field)}
         </div>`).join("")}
         <div class="fb-fill-actions"><span>${ico("lock",15)} Visible to you and workspace admins.</span>
            ${steps.length>1&&active>0?`<button class="btn sm" type="button" data-action="form-step-prev">Previous</button>`:""}
            ${steps.length>1&&active<steps.length-1?`<button class="btn primary" type="button" data-action="form-step-next">Next ${ico("arrow",15)}</button>`:
            `<button id="fb-submit-button" type="submit" class="btn primary">Submit request ${ico("arrow",15)}</button>`}</div>
       </form></div></div>`;
}
async function fbRunAutofill(){
  const form=fbForm(FB().formId),config=form?.autofill;
  if(!config)return toast("Autofill is not configured","error");
  const row=document.querySelector(`[data-fb-input-row="${config.lookup_form_field}"]`);
  if(!row||row.hidden)return toast("The lookup field is not currently visible","error");
  const input=row.querySelector(`[data-fb-answer="${config.lookup_form_field}"]`);
  const value=input?.value?.trim()||"";
  if(!value)return toast("Enter a lookup value first","error");
  try{
    const result=await api(`${wid()}/forms/${form.id}/autofill`,{
      method:"POST",body:JSON.stringify({lookup_value:value})});
    for(const [fieldKey,val] of Object.entries(result.answers)){
      const f=form.fields.find(x=>x.id===fieldKey);
      const target=document.querySelector(`[data-fb-input-row="${fieldKey}"]`);
      if(!f||!target)continue;
      if(f.type==="radio"){
        const choice=[...target.querySelectorAll('input[type="radio"]')].find(el=>el.value===val);
        if(choice)choice.checked=true;
      }else{
        const el=target.querySelector(`[data-fb-answer="${fieldKey}"]`);
        if(el){if(f.type==="checkbox")el.checked=!!val;else el.value=String(val)}
      }
    }
    fbFormVisibility();toast("Fields populated from your workspace data");
  }catch(e){logerr(e)}
}
function fbAdvancedConditionModal(){
  fbCapture();
  const d=FB().formDraft;
  const f=d?.fields.find(x=>x.id===FB().fieldSelected);
  if(!f)return;
  const parents=d.fields.slice(0,d.fields.indexOf(f)).filter(x=>["select","radio","checkbox"].includes(x.type));
  if(!parents.length)return toast("Add a choice or yes/no field before this field first","error");
  const existing=f.show_if?.all||f.show_if?.any|| (f.show_if?[f.show_if]:[]);
  const choices=(source)=>parents.find(x=>x.id===source);
  const first=parents[0].id;
  const row=(rule={field:first,equals:parents[0].type==="checkbox"?true:parents[0].options[0]})=>`
    <div class="fb-advanced-rule" style="display:grid;grid-template-columns:1fr 100px 1fr auto;gap:5px;margin-bottom:7px">
      <select class="fb-rule-source" aria-label="Source field">${fbChoiceOptions(parents.map(x=>[x.id,x.label]),rule.field)}</select>
      <select class="fb-rule-op" aria-label="Comparison">${fbChoiceOptions([["equals","Equals"],["not_equals","Not equals"]],("not_equals" in rule)?"not_equals":"equals")}</select>
      <select class="fb-rule-value" aria-label="Expected answer"></select>
      <button class="btn fb-remove-rule" type="button" aria-label="Remove rule">×</button>
    </div>`;
  modal("Advanced field visibility",`
    <p>Choose ALL (AND) or ANY (OR). Rules may use an earlier field that is itself conditional. Hidden parent answers never activate dependent fields.</p>
    <label>Combination</label><select name="logic"><option value="all" ${f.show_if?.any?"":"selected"}>Match ALL rules (AND)</option>
      <option value="any" ${f.show_if?.any?"selected":""}>Match ANY rule (OR)</option></select>
    <div id="fb-advanced-rules">${(existing.length?existing:[{field:first,equals:parents[0].type==="checkbox"?true:parents[0].options[0]}]).map(row).join("")}</div>
    <button class="btn" type="button" id="fb-add-rule">＋ Add comparison</button>`,
    form=>{
      const rules=[...form.querySelectorAll(".fb-advanced-rule")].map(el=>{
        const source=el.querySelector(".fb-rule-source").value;
        const op=el.querySelector(".fb-rule-op").value;
        const parent=choices(source);
        const raw=el.querySelector(".fb-rule-value").value;
        const value=parent.type==="checkbox"?raw==="true":raw;
        return {field:source,[op]:value};
      });
      if(!rules.length)throw Error("Add at least one comparison");
      f.show_if={[form.elements.logic.value]:rules};
      FB().dirty=true;fbRenderBuilder();
    },"Apply visibility");
  const root=document.querySelector("#fb-advanced-rules");
  const update=el=>{
    const p=choices(el.querySelector(".fb-rule-source").value);
    const select=el.querySelector(".fb-rule-value");
    const selected=select.value;
    select.innerHTML=fbChoiceOptions(p.type==="checkbox"?
      [["true","Yes"],["false","No"]]:p.options.map(o=>[o,o]),selected);
  };
  [...root.children].forEach((el,i)=>{
    const rule=existing[i];
    update(el);
    if(rule){
      const raw=("not_equals" in rule)?rule.not_equals:rule.equals;
      el.querySelector(".fb-rule-value").value=String(raw);
    }
  });
  root.addEventListener("change",e=>{
    if(e.target.matches(".fb-rule-source"))update(e.target.closest(".fb-advanced-rule"));
  });
  root.addEventListener("click",e=>{
    if(!e.target.matches(".fb-remove-rule"))return;
    if(root.children.length<=1)return toast("At least one rule is required","error");
    e.target.closest(".fb-advanced-rule").remove();
  });
  document.querySelector("#fb-add-rule").onclick=()=>{
    if(root.children.length>=8)return toast("Maximum 8 comparisons","error");
    root.insertAdjacentHTML("beforeend",row());
    update(root.lastElementChild);
  };
}


async function fbAutofillSetup(){
  fbCapture();
  const d=FB().formDraft;
  if(!d||d.fields.length<2)return toast("Add a lookup and at least one destination field first","error");
  const data=await api(`${wid()}/data-setup`);
  const collections=data.collections.filter(x=>!x.archived_at);
  if(!collections.length)return toast("Create a Data Setup collection first","error");
  const initial=d.autofill||{};
  const formKeys=d.fields.filter(f=>["text","email","number","select"].includes(f.type));
  if(!formKeys.length)return toast("Add a text/email/number/choice lookup field first","error");
  const chosen=collections.find(x=>x.id===initial.collection_id)||collections[0];
  modal("Autofill from workspace records",`
    <p>Choose a source collection and match one form lookup field to a stored column. Select which other form fields should be filled automatically. Employees can only query sources published for their role.</p>
    ${select("collection_id","Source collection",collections.map(c=>[c.id,c.name]),chosen.id)}
    ${select("lookup_form_field","Employee enters",formKeys.map(f=>[f.id,f.label]),initial.lookup_form_field||formKeys[0].id)}
    <label>Find record by source column</label><select name="lookup_record_field" id="autofill-record-key"></select>
    <div id="autofill-mappings"></div>
    <p class="muted">Use exact identifiers for lookup. Duplicate matching records produce an error.</p>
    <label><input type="checkbox" id="autofill-disabled"> Disable autofill on this form</label>`,
    form=>{
      if(form.querySelector("#autofill-disabled").checked)d.autofill=null;
      else{
        const field_map={};
        form.querySelectorAll("[data-auto-map]").forEach(el=>{if(el.value)field_map[el.dataset.autoMap]=el.value});
        if(!Object.keys(field_map).length)throw Error("Map at least one form field");
        d.autofill={collection_id:Number(form.elements.collection_id.value),
          lookup_form_field:form.elements.lookup_form_field.value,
          lookup_record_field:form.elements.lookup_record_field.value,
          field_map};
      }
      FB().dirty=true;fbRenderBuilder();
    },"Apply autofill");
  const root=document.querySelector("#modal-form");
  const renderMap=()=>{
    const collection=collections.find(c=>c.id===Number(root.elements.collection_id.value));
    const lookupSource=root.querySelector("#autofill-record-key");
    lookupSource.innerHTML=fbChoiceOptions(collection.fields.filter(f=>["text","email","number","select"].includes(f.type)).map(f=>[f.key,f.label]),
      collection.id===initial.collection_id?initial.lookup_record_field:undefined);
    const lookupForm=root.elements.lookup_form_field.value;
    const fields=d.fields.filter(f=>f.id!==lookupForm&&f.type!=="file");
    root.querySelector("#autofill-mappings").innerHTML=fields.map(f=>`
      <label>${esc(f.label)} ← source column</label>
      <select data-auto-map="${esc(f.id)}"><option value="">Do not autofill</option>
        ${fbChoiceOptions(collection.fields.map(src=>[src.key,src.label]),
         collection.id===initial.collection_id?initial.field_map?.[f.id]:undefined)}</select>`).join("");
  };
  root.elements.collection_id.addEventListener("change",renderMap);
  root.elements.lookup_form_field.addEventListener("change",renderMap);
  renderMap();
}

function fbDisplayStep(){
  const form=fbForm(FB().formId);if(!form)return;
  const steps=form.steps?.length?form.steps:[{id:"single",title:"Details"}];
  const current=steps[Math.min(FB().fillStep||0,steps.length-1)].id;
  document.querySelectorAll("[data-fb-input-row]").forEach(row=>{
    const visible=row.dataset.conditionHidden!=="true";
    row.hidden=!visible||row.dataset.fbStep!==current;
    row.querySelectorAll("input,select,textarea").forEach(el=>el.disabled=row.hidden);
  });
  document.querySelectorAll(".fb-fill-stage").forEach((el,i)=>{
    el.classList.toggle("active",i===FB().fillStep);
    if(i===FB().fillStep)el.setAttribute("aria-current","step");else el.removeAttribute("aria-current");
  });
  document.querySelector("[data-action=form-step-prev]")?.remove();
  document.querySelector("[data-action=form-step-next]")?.remove();
  const submit=document.querySelector("#fb-submit-button");if(submit)submit.remove();
  const actions=document.querySelector(".fb-fill-actions");if(!actions)return;
  if(steps.length>1&&FB().fillStep>0)actions.insertAdjacentHTML("beforeend",`<button class="btn sm" type="button" data-action="form-step-prev">Previous</button>`);
  if(steps.length>1&&FB().fillStep<steps.length-1)actions.insertAdjacentHTML("beforeend",`<button class="btn primary" type="button" data-action="form-step-next">Next →</button>`);
  else actions.insertAdjacentHTML("beforeend",`<button id="fb-submit-button" type="submit" class="btn primary">Submit request →</button>`);
}
function fbNavigateStep(delta){
  const form=fbForm(FB().formId);if(!form)return;
  if(delta>0){
    fbFormVisibility();
    const current=document.querySelector("#fb-fill-form");
    if(current&&!current.reportValidity())return;
  }
  const length=form.steps?.length||1;
  FB().fillStep=Math.max(0,Math.min(length-1,(FB().fillStep||0)+delta));
  fbFormVisibility();fbDisplayStep();
  document.querySelector(".fb-fill-stages")?.scrollIntoView({block:"nearest"});
}
function fbFormVisibility(){
  const form=fbForm(FB().formId);
  if(!form||S.view!=="formfill")return;
  const answers={};
  for(const f of form.fields){
    const row=document.querySelector(`[data-fb-input-row="${f.id}"]`);
    if(!row)continue;
    const when=f.show_if;
    const visible=fbConditionVisible(when,answers);
    row.dataset.conditionHidden=visible?"false":"true";
    const steps=form.steps?.length?form.steps:[{id:"single"}];
    const current=steps[Math.min(FB().fillStep||0,steps.length-1)].id;
    row.hidden=!visible||row.dataset.fbStep!==current;
    row.querySelectorAll("input,select,textarea").forEach(x=>{
      x.disabled=row.hidden;
      if(!visible&&x.type!=="file"&&x.type!=="checkbox")x.value="";
      if(!visible&&x.type==="checkbox")x.checked=false;
    });
    const input=row.querySelector(`[data-fb-answer="${f.id}"]`);
    if(visible){
      if(f.type==="checkbox")answers[f.id]=!!input?.checked;
      else if(f.type==="radio")answers[f.id]=row.querySelector("input:checked")?.value||"";
      else if(f.type!=="file")answers[f.id]=input?.value||"";
    }
  }
}
function fbFileData(file){
  return file.arrayBuffer().then(buffer=>{
    const bytes=new Uint8Array(buffer);
    let output="";
    for(let i=0;i<bytes.length;i+=0x6000)output+=String.fromCharCode(...bytes.slice(i,i+0x6000));
    return btoa(output);
  });
}
async function fbSend(){
  const form=fbForm(FB().formId);
  const formEl=document.querySelector("#fb-fill-form");
  if(!form||!formEl)return;
  fbFormVisibility();
  if(!formEl.reportValidity())return;
  const button=document.querySelector("#fb-submit-button");
  button.disabled=true;button.textContent="Saving your request…";
  try{
    const answers={};
    for(const f of form.fields){
      const row=document.querySelector(`[data-fb-input-row="${f.id}"]`);
      if(!row||row.dataset.conditionHidden==="true")continue;
      const inp=row.querySelector(`[data-fb-answer="${f.id}"]`);
      if(f.type==="checkbox")answers[f.id]=!!inp.checked;
      else if(f.type==="radio")answers[f.id]=row.querySelector("input:checked")?.value||"";
      else if(f.type==="file"){
        const file=inp.files?.[0];
        if(file){
          if(file.size>512*1024)throw Error("File is larger than 512 KiB. Choose a smaller file.");
          const inferred={"pdf":"application/pdf","png":"image/png","jpg":"image/jpeg","jpeg":"image/jpeg","txt":"text/plain"};
          const mime=file.type||inferred[file.name.split(".").pop().toLowerCase()];
          const up=await api(`${wid()}/forms/${form.id}/uploads`,{method:"POST",body:JSON.stringify({
            field_id:f.id,filename:file.name,content_type:mime,data_base64:await fbFileData(file)
          })});
          answers[f.id]=up.id;
        }else answers[f.id]=null;
      }else answers[f.id]=inp?.value||"";
    }
    const submitted=await api(`${wid()}/forms/${form.id}/submissions`,{method:"POST",body:JSON.stringify({answers})});
    await refresh();
    if(submitted.automation?.some(x=>x.result==="failed"))
      toast("Form saved, but a connected automation failed. Ask an admin to check Workflow Runs.","error");
    S.view="forms";render();
    toast("Form submitted successfully");
  }catch(e){logerr(e)}
  finally{button.disabled=false;button.innerHTML=`Submit request ${ico("arrow",15)}`}
}
function fbAnswerSummary(sub){
  return sub.fields_snapshot.map(f=>{
    let val=sub.answers[f.id];
    if(val===undefined||val===null||val==="")return null;
    if(f.type==="checkbox")val=val?"Yes":"No";
    if(f.type==="file")return `<div class="fb-response-detail"><dt>${esc(f.label)}</dt><dd><a class="fb-file-link" href="${wid()}/form-files/${Number(val)}" download>${ico("form",15)} Download attachment</a></dd></div>`;
    return `<div class="fb-response-detail"><dt>${esc(f.label)}</dt><dd>${esc(String(val))}</dd></div>`;
  }).filter(Boolean).join("")||"<p>No answers captured.</p>";
}
function fbLinkedRecords(sub){
   const records=sub.linked_records||[];
   if(!records.length)return "";
   const labels={work_item:"Work Item",task:"Task",event:"Scheduled event"};
   return `<section class="fc-response-links" aria-label="Created work"><h4>Connected records</h4>
     <p>Open the work generated by this submission. Only permitted workspace members can access these records.</p>
     <div class="fc-linked-list">${records.map(r=>`<button class="fc-linked-record" type="button"
       data-action="form-open-linked" data-kind="${esc(r.type)}" data-id="${Number(r.id)}" ${!r.available?"disabled":""}>
       <span><strong>${esc(labels[r.type]||"Record")}</strong><small>${esc(r.name)}</small></span>
       ${r.available?ico("arrow",16):"<span>Unavailable</span>"}</button>`).join("")}</div></section>`;
 }
function fbResponsesPage(){
  const form=fbForm(FB().formId);
  const rows=FB().submissions;
  const selected=rows.find(x=>x.id===FB().submissionSelected)||rows[0];
  const admin=allowedAdmin();
  return `${titleRow(`<button class="btn" data-nav="${admin?"formbuilder":"forms"}">← ${admin?"Form Builder":"My Forms"}</button>`)}
    <div class="fb-responses-head card"><div><span class="eyebrow">INTERNAL RESPONSE HISTORY</span>
      <h2>${esc(form?.name||"Form responses")}</h2><p>${admin?"Review employee submissions, update their review status, and inspect attached files.":"Only your submissions are visible here."}</p></div>
      ${admin&&form?`<a class="btn" href="${wid()}/forms/${form.id}/responses.xlsx" download>Export to Excel</a>`:""}
       <span class="fb-count-chip">${rows.length} submissions</span></div>
    <div class="fb-responses-layout">
     <div class="fb-response-list card"><div class="fb-response-list-title"><strong>Submissions</strong><span>Newest first</span></div>
       ${rows.map(r=>`<button class="fb-response-row ${selected?.id===r.id?"active":""}" data-action="form-response-select" data-id="${r.id}">
        <div><strong>#${r.id} · ${esc(r.submitted_name||"Employee")}</strong><small>${esc(r.created_at)}</small></div>
        <span class="fb-status ${esc(r.status)}">${esc(r.status.replace("_"," "))}</span></button>`).join("")||`<div class="fb-no-responses">No submissions yet. Employee responses appear here after submission.</div>`}
     </div>
     <section class="fb-response-detail-card card">
      ${selected?`<div class="fb-response-heading"><span class="eyebrow">RESPONSE #${selected.id}</span><h3>${esc(selected.form_name)}</h3>
         <p>Submitted by ${esc(selected.submitted_name||"Employee")} · ${esc(selected.created_at)}</p></div>
         ${admin?`<div class="fb-review-control"><label for="fb-review-status">Review status</label>
          <select id="fb-review-status" data-submission-id="${selected.id}">${fbChoiceOptions([["submitted","Submitted"],["in_review","In review"],["completed","Completed"],["rejected","Rejected"]],selected.status)}</select></div>`:""}
         ${admin?`<div class="fb-review-control"><button class="btn" data-action="form-revise-answers" data-id="${selected.id}">Correct answers (save revision)</button>
          ${Number(selected.sync_revisions||0)>0?`<small>${selected.sync_revisions} revision(s); original answers preserved</small>`:""}</div>`:""}
         <dl class="fb-response-answers">${fbAnswerSummary(selected)}</dl>
         ${fbLinkedRecords(selected)}`:
         `<div class="fb-no-responses">Choose a response to see its answers.</div>`}
     </section></div>`;
}
async function fbReviseAnswers(id){
  const sub=await api(`${wid()}/form-submissions/${id}`);
  const fields=(sub.fields_snapshot||[]).filter(f=>f.type!=="file");
  if(!fields.length){toast("No editable answer fields","error");return;}
  const rows=fields.map(f=>{
    const value=sub.answers?.[f.id];
    const key="revision_"+f.id;
    if(f.type==="checkbox"){
      return `<label><input name="${esc(key)}" type="checkbox" ${value?"checked":""}> ${esc(f.label)}</label>`;
    }
    if(f.type==="select"||f.type==="radio"){
      return select(key,f.label,[["","— Select —"],...(f.options||[]).map(o=>[o,o])],value??"");
    }
    return input(key,f.label,value??"","text");
  }).join("");
  modal("Correct submitted answers",`
    <p>Corrections are saved as a new revision. Original employee answers remain unchanged, and submitting this correction does not trigger workflows.</p>
    ${rows}`,
    async form=>{
      const entries=new FormData(form),changes={};
      for(const field of fields){
        const key="revision_"+field.id;
        const value=field.type==="checkbox"?entries.has(key):String(entries.get(key)??"").trim();
        if(value!==(sub.answers?.[field.id]??(field.type==="checkbox"?false:"")))changes[field.id]=value;
      }
      if(!Object.keys(changes).length){toast("No answer changes");return;}
      await api(`${wid()}/form-submissions/${id}/revisions`,{method:"POST",
        body:JSON.stringify({expected_revision:sub.sync_revisions||0,changes})});
      FB().submissions=await api(`${wid()}/forms/${FB().formId}/submissions`);
      render();toast("Correction saved as a new revision");
    },"Save revision");
}

async function fbReviewStatus(id,status){
  await api(`${wid()}/form-submissions/${id}`,{method:"PATCH",body:JSON.stringify({status})});
  FB().submissions=await api(`${wid()}/forms/${FB().formId}/submissions`);
  render();toast("Review status updated");
}
async function formClick(target){
  const a=target.dataset.action,id=Number(target.dataset.id);
  if(a==="form-tab"){await fcTab(target.dataset.tab);return}
  if(a==="form-open-managed-workflow"){await wfOpenFormAutomation(id);return}
  if(a?.startsWith("form-connection-")){await fcAction(target);return}
  if(a==="form-revise-answers"){await fbReviseAnswers(id);return}
   if(a==="form-autofill"){await fbRunAutofill();return}
  if(a==="form-autofill-config"){await fbAutofillSetup();return}
  if(a==="form-condition-advanced"){fbAdvancedConditionModal();return}
  if(a==="form-condition-clear"){
    fbCapture();const f=FB().formDraft.fields.find(x=>x.id===FB().fieldSelected);
    if(f){f.show_if=null;FB().dirty=true;fbRenderBuilder()}return;
  }
  if(a==="form-new"){fbAdopt();S.view="formbuilder";render();return}
  if(a==="form-stage-add"){fbAddStage();return}
  if(a==="form-stage-select"){fbCapture();FB().stepSelected=target.dataset.step;fbRenderBuilder();return}
  if(a==="form-stage-up"||a==="form-stage-down"){fbMoveStage(a==="form-stage-up"?-1:1);return}
  if(a==="form-stage-remove"){fbRemoveStage();return}
  if(a==="form-history"){await fbHistory();return}
  if(a==="form-rollback"){await fbRollback(Number(target.dataset.version));return}
  if(a==="form-step-prev"||a==="form-step-next"){fbNavigateStep(a==="form-step-next"?1:-1);return}
  if(a==="form-select"){fbCapture();await fbFormListPageSelected(id);return}
  if(a==="form-add"){fbAddField(target.dataset.type||"text");return}
  if(a==="form-up"||a==="form-down"){fbShiftField(target.dataset.id,a==="form-up"?-1:1);return}
  if(a==="form-remove"){
    fbCapture();const d=FB().formDraft,key=target.dataset.id;
    d.fields=d.fields.filter(f=>f.id!==key);
    d.fields.forEach(f=>{if(fbConditionRefs(f.show_if).includes(key))f.show_if=null});
    FB().fieldSelected=d.fields[0]?.id||null;
    FB().dirty=true;fbRenderBuilder();return;
  }
  if(a==="form-close-settings"){fbCapture();FB().inspectorOpen=false;fbRenderBuilder();return}
  if(a==="form-open"){fbFormOpen(id);return}
  if(a==="form-my-response"){
    const submission=await api(`${wid()}/form-submissions/${id}`);
    FB().formId=submission.form_id;
    FB().submissions=[submission];
    FB().submissionSelected=id;
    S.view="formsubmissions";render();return;
  }
  if(a==="form-save"){await fbSave();return}
  if(a==="form-publish"){await fbSave("published");return}
  if(a==="form-unpublish"){await fbSave("draft");return}
  if(a==="form-archive"){
    if(!confirm("Archive this form? Employees will no longer be able to submit it."))return;
    await fbSave("archived");return;
  }
  if(a==="form-submissions"){await fbSubmissionList(id);return}
  if(a==="form-open-source"){
    closeModal();
    const sub=await api(`${wid()}/form-submissions/${id}`);
    FB().formId=sub.form_id;FB().submissions=[sub];FB().submissionSelected=id;
    S.view="formsubmissions";render();return;
  }
  if(a==="form-open-linked"){
    closeModal();
    const kind=target.dataset.kind;
    if(kind==="work_item"){S.activeWorkItemId=id;S.view="workitem";render();return}
    if(kind==="task"){S.view="tasks";render();taskModal(id);return}
    if(kind==="event"){
      const record=S.data.events.find(x=>x.id===id);
      if(record?.start_at){const d=new Date(record.start_at.slice(0,10)+"T12:00:00");S.month=new Date(d.getFullYear(),d.getMonth(),1)}
      S.view="calendar";render();return;
    }
  }
  if(a==="form-response-select"){FB().submissionSelected=id;render();return}
}
document.addEventListener("click",ev=>{
  const btn=ev.target.closest("[data-fb-palette]");
  if(btn&&S.view==="formbuilder"){ev.preventDefault();ev.stopImmediatePropagation();fbAddField(btn.dataset.fbPalette);return}
  const field=ev.target.closest("[data-fb-field]");
  if(field&&S.view==="formbuilder"&&!ev.target.closest("[data-action]")){
    ev.preventDefault();ev.stopImmediatePropagation();fbSelectField(field.dataset.fbField);
  }
},true);
document.addEventListener("keydown",ev=>{
  if(ev.key==="Enter"&&ev.target.matches(".fb-field-shell[data-fb-field]")){
    ev.preventDefault();fbSelectField(ev.target.dataset.fbField);
  }
});
document.addEventListener("change",ev=>{
  if(ev.target.matches("#fb-field-step")){
    fbCapture();fbMoveFieldToStage(FB().fieldSelected,ev.target.value);return;
  }
  if(ev.target.matches("#fb-field-type")){
    fbCapture();const f=FB().formDraft.fields.find(x=>x.id===FB().fieldSelected);
    if(f){f.type=ev.target.value;f.options=["select","radio"].includes(f.type)?[...FB_DEFAULT_OPTIONS]:[];f.show_if=null;
      FB().formDraft.fields.forEach(other=>{if(fbConditionRefs(other.show_if).includes(f.id))other.show_if=null});
      fbRenderBuilder();}return;
  }
  if(ev.target.matches("#fb-when-field,#fb-when-equals")){
    const sourceChanging=ev.target.id==="fb-when-field";
    fbCapture();
    const f=FB().formDraft.fields.find(x=>x.id===FB().fieldSelected);
    if(sourceChanging&&f?.show_if){
      const p=FB().formDraft.fields.find(x=>x.id===f.show_if.field);
      f.show_if.equals=p?.type==="checkbox"?true:p?.options[0]||"";
    }
    fbRenderBuilder();return;
  }
  if(ev.target.matches("[data-fb-role]")){fbCapture();return}
  if(ev.target.matches("#fb-review-status")){fbReviewStatus(Number(ev.target.dataset.submissionId),ev.target.value).catch(logerr);return}
  if(ev.target.closest("#fb-fill-form"))fbFormVisibility();
});
document.addEventListener("input",ev=>{
  if(ev.target.matches("#fb-stage-title,#fb-field-label,#fb-title,#fb-description,#fb-field-id,#fb-field-help,#fb-field-options,#fb-field-placeholder")){
    FB().dirty=true;
  }
  if(ev.target.closest("#fb-fill-form"))fbFormVisibility();
});
document.addEventListener("submit",ev=>{
  if(ev.target.id==="fb-fill-form"){ev.preventDefault();fbSend()}
});
let fbDragging=null;
document.addEventListener("dragstart",ev=>{
  const btn=ev.target.closest("[data-fb-palette]");
  if(btn&&S.view==="formbuilder"){fbDragging={kind:"palette",type:btn.dataset.fbPalette};ev.dataTransfer.setData("text/plain",btn.dataset.fbPalette);ev.dataTransfer.effectAllowed="copy";return}
  const field=ev.target.closest("[data-fb-field]");
  if(field&&S.view==="formbuilder"){fbDragging={kind:"field",id:field.dataset.fbField};ev.dataTransfer.setData("text/plain",field.dataset.fbField);ev.dataTransfer.effectAllowed="move"}
});
document.addEventListener("dragover",ev=>{
  if(fbDragging&&ev.target.closest("[data-fb-drop]")){ev.preventDefault();ev.dataTransfer.dropEffect=fbDragging.kind==="palette"?"copy":"move"}
});
document.addEventListener("drop",ev=>{
  if(S.view!=="formbuilder"||!fbDragging||!ev.target.closest("[data-fb-drop]"))return;
  ev.preventDefault();ev.stopImmediatePropagation();
  const dropped=fbDragging;fbDragging=null;fbCapture();
  const d=FB().formDraft,dest=ev.target.closest("[data-fb-field]")?.dataset.fbField;
  let at=dest?d.fields.findIndex(x=>x.id===dest):d.fields.length;
  if(dropped.kind==="palette"){fbAddField(dropped.type,at);return}
  const old=d.fields.findIndex(x=>x.id===dropped.id);
  if(old<0||old===at)return;
  const field=d.fields.splice(old,1)[0];
  if(at>old)at--;
  d.fields.splice(at,0,field);
  d.fields.forEach((f,i)=>{if(f.show_if&&!fbConditionValidOnOrder(f,d.fields,i))f.show_if=null});
  FB().fieldSelected=field.id;FB().inspectorOpen=true;FB().dirty=true;fbRenderBuilder();
});
document.addEventListener("dragend",()=>{fbDragging=null});
