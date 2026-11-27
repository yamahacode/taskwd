/* M3 Process Studio: step cards, governed form bindings and submission UI. */
"use strict";
let m3Editor=null;
function m3Step(id,title,type="task") {return {key:id,title,type};}
function m3Options(arr,value,blank="None"){
  return `<option value="">${esc(blank)}</option>`+arr.map(([v,l])=>`<option value="${esc(v)}" ${String(v)===String(value??"")?"selected":""}>${esc(l)}</option>`).join("");
}
function m3Form(step){return (S.data.forms||[]).find(x=>x.id===Number(step.form_id) && x.status==="published");}
function m3StepCard(step,i){
  const keys=m3Editor.steps.slice(i+1).map(s=>[s.key,s.title||s.key]);
  const forms=(S.data.forms||[]).filter(f=>f.status==="published");
  const form=m3Form(step),fieldMap=step.field_map||{},pinned=Boolean(form&&step.form_version&&step.form_version!==form.version);
  const fields=pinned?Object.entries(fieldMap).map(([k,v])=>({id:v,label:v})):(form?.fields||[]).filter(f=>f.type!=="file");
  const mapping=form?`<div class="m3-editor-mappings"><label>Form → process data</label>${fields.map(f=>`<div class="m3-map-row"><span>${esc(f.label)}</span><input data-m3-map="${esc(f.id)}" value="${esc(Object.keys(fieldMap).find(k=>fieldMap[k]===f.id)||"")}" placeholder="Optional process key" aria-label="Map ${esc(f.label)} to process data"></div>`).join("")}</div>`:"";
  const routes=(step.routes||[]).map((route,j)=>`<div class="m3-route-row" data-m3-route="${j}">
    <input data-m3-r="field" value="${esc(route.field)}" placeholder="Field" aria-label="Route field">
    <input data-m3-r="equals" value="${esc(String(route.equals))}" placeholder="Equals" aria-label="Route comparison value">
    <select data-m3-r="type" aria-label="Comparison type">${m3Options([["text","Text"],["number","Number"],["boolean","Yes/No"]],typeof route.equals==="boolean"?"boolean":typeof route.equals==="number"?"number":"text","Type")}</select>
    <select data-m3-r="to" aria-label="Route destination">${m3Options(keys,route.to,"Destination")}</select>
    <button class="btn sm" type="button" data-m3-action="remove-route" data-index="${i}" data-route="${j}" aria-label="Remove route">×</button>
  </div>`).join("");
  return `<section class="m3-step" data-m3-step="${i}" aria-label="Process step ${i+1}">
     <div class="m3-step-head"><strong>${i+1}. ${esc(step.title||step.key)}</strong>
     <div class="m3-step-controls"><button class="btn sm" type="button" data-m3-action="up" data-index="${i}" ${i===0?"disabled":""} aria-label="Move step up">↑</button>
     <button class="btn sm" type="button" data-m3-action="down" data-index="${i}" ${i===m3Editor.steps.length-1?"disabled":""} aria-label="Move step down">↓</button>
     <button class="btn sm" type="button" data-m3-action="remove" data-index="${i}" ${m3Editor.steps.length===1?"disabled":""} aria-label="Remove step">×</button></div></div>
     <div class="m3-three"><label>Step ID<input data-m3-prop="key" value="${esc(step.key)}" maxlength="40" required pattern="[a-z][a-z0-9_]*"></label>
     <label>Title<input data-m3-prop="title" value="${esc(step.title)}" maxlength="140" required></label>
     <label>Type<select data-m3-prop="type">${m3Options([["task","Task"],["form","Form"],["approval","Approval"],["automation","Automation"]],step.type,"Type")}</select></label></div>
     <div class="m3-three"><label>Assigned to<select data-m3-prop="assignee_id">${m3Options((S.data.members||[]).filter(m=>m.role!=="viewer").map(m=>[m.id,m.name]),step.assignee_id,"Process starter / Manager")}</select></label>
     <label>Attached form<select data-m3-prop="form_id" ${step.type==="automation"?"disabled":""}>${m3Options(forms.map(f=>[f.id,`${f.name} · v${f.version}`]),step.form_id,"No attached form")}</select></label>
     <label>Required process data<input data-m3-prop="required_fields" value="${esc((step.required_fields||[]).join(", "))}" placeholder="e.g. severity, location"></label></div>
     ${form?`<p class="small-note">Form v${step.form_version||form.version}${pinned?` · Current v${form.version} <button class="btn sm" type="button" data-m3-action="latest" data-index="${i}">Use latest version</button>`:""}</p>${mapping}`:""}
     <div class="m3-three"><label>Next step<select data-m3-prop="next">${m3Options(keys,step.next,"Next in order")}</select></label>
     <label>Rejection route<select data-m3-prop="on_reject" ${step.type!=="approval"?"disabled":""}>${m3Options(keys,step.on_reject,"End when rejected")}</select></label>
     <span class="m3-add-route"><button class="btn sm" type="button" data-m3-action="add-route" data-index="${i}" ${(step.routes||[]).length>=8?"disabled":""}>+ Condition</button></span></div>
     ${routes?`<div class="m3-routes"><span class="small-note">If field equals value → jump to later step</span>${routes}</div>`:""}
   </section>`;
}
function m3Capture(){
  if(!m3Editor)return;
  document.querySelectorAll('#m3-steps [data-m3-step]').forEach(root=>{
    const i=Number(root.dataset.m3Step),step=m3Editor.steps[i];if(!step)return;
    for(const property of ['key','title','type','required_fields','assignee_id','form_id','next','on_reject']){
      const el=root.querySelector(`[data-m3-prop="${property}"]`);if(!el)continue;
      let value=el.value;
      if(property==='required_fields')value=value.split(',').map(x=>x.trim()).filter(Boolean);
      if(property==='assignee_id'||property==='form_id')value=value?Number(value):null;
      if(value===null||value===''||(Array.isArray(value)&&!value.length))delete step[property];
      else step[property]=value;
    }
    const form=m3Form(step);
    if(!form){delete step.form_version;delete step.field_map}
    else{step.form_version=step.form_version||form.version;
      const mapped={};root.querySelectorAll('[data-m3-map]').forEach(x=>{if(x.value.trim())mapped[x.value.trim()]=x.dataset.m3Map});
      step.field_map=mapped;
    }
    step.routes=[...root.querySelectorAll('[data-m3-route]')].map(el=>{
      const read=k=>el.querySelector(`[data-m3-r="${k}"]`).value.trim();
      const typed=read('type'),str=read('equals');
      const equals=typed==='boolean'?str.toLowerCase()==='true':typed==='number'?Number(str):str;
      return {field:read('field'),equals,to:read('to')};
    });
    if(!step.routes.length)delete step.routes;
  });
}
function m3Render(){
  const body=document.querySelector('#m3-steps');if(!body||!m3Editor)return;
  body.innerHTML=m3Editor.steps.map(m3StepCard).join('');
}
function processEditModal(id=null){
  if(!allowedAdmin())return;
  const found=(S.data.processDefinitions||[]).find(d=>d.id===id);
  const initial=found?.draft||{name:'',description:'',steps:[m3Step('request','Submit request'),m3Step('approve','Review request','approval'),m3Step('execute','Perform work')]};
  m3Editor=JSON.parse(JSON.stringify(initial));
  modal(found?'Edit process draft':'New process',`
    ${input('name','Process name',m3Editor.name,'text','required maxlength="120"')}
    ${area('description','Description',m3Editor.description||'')}
    <div class="m3-editor-head"><h3>Process steps <span class="count-chip">${m3Editor.steps.length}</span></h3>
      <button type="button" class="btn sm" id="m3-add-step">+ Step</button></div>
    <div id="m3-steps" class="m3-steps"></div>
    <p class="small-note">Published processes and running instances remain unchanged until a new version is published.</p>`,async form=>{
    m3Capture();
    const data=values(form),payload={name:data.name,description:data.description,steps:m3Editor.steps};
    if(found){payload.expected_revision=found.draft_revision;
      await api(`${wid()}/process-definitions/${id}`,{method:'PATCH',body:JSON.stringify(payload)});
    }else await api(`${wid()}/process-definitions`,{method:'POST',body:JSON.stringify(payload)});
    m3Editor=null;
  },'Save draft');
  document.querySelector('#modal-root .modal')?.classList.add('m3-process-modal');
  m3Render();
  const panel=document.querySelector('#m3-steps');
  document.querySelector('#m3-add-step').onclick=()=>{
    m3Capture();if(m3Editor.steps.length>=24)return toast('Maximum 24 steps','error');
    let k=1;while(m3Editor.steps.some(s=>s.key===`step_${k}`))k++;
    m3Editor.steps.push(m3Step(`step_${k}`,`New step ${k}`));m3Render();
  };
  panel.addEventListener('click',ev=>{
    const button=ev.target.closest('[data-m3-action]');if(!button)return;
    m3Capture();const i=Number(button.dataset.index),op=button.dataset.m3Action;
    if(op==='remove'&&m3Editor.steps.length>1)m3Editor.steps.splice(i,1);
    if(op==='up'&&i>0)[m3Editor.steps[i-1],m3Editor.steps[i]]=[m3Editor.steps[i],m3Editor.steps[i-1]];
    if(op==='down'&&i<m3Editor.steps.length-1)[m3Editor.steps[i+1],m3Editor.steps[i]]=[m3Editor.steps[i],m3Editor.steps[i+1]];
    if(op==='add-route'){
      const t=m3Editor.steps[i],target=m3Editor.steps[i+1];
      if(!target)return toast('A condition must route to a later step','error');
      (t.routes||(t.routes=[])).push({field:'',equals:'',to:target.key});
    }
    if(op==='remove-route'){m3Editor.steps[i].routes?.splice(Number(button.dataset.route),1)}
    if(op==='latest'){
      const item=m3Form(m3Editor.steps[i]);if(item){m3Editor.steps[i].form_version=item.version;delete m3Editor.steps[i].field_map;}
    }
    m3Render();
  });
  panel.addEventListener('change',ev=>{
    if(ev.target.matches('[data-m3-prop="form_id"]')){
      const i=Number(ev.target.closest('[data-m3-step]').dataset.m3Step),old=m3Editor.steps[i].form_id;
      m3Capture();if(Number(old)!==Number(m3Editor.steps[i].form_id)){
        delete m3Editor.steps[i].form_version;delete m3Editor.steps[i].field_map;
      }
      m3Render();
    }
    if(ev.target.matches('[data-m3-prop="type"]')){m3Capture();m3Render()}
  });
}
async function processFillFormModal(instanceId){
  const form=await api(`${wid()}/process-instances/${instanceId}/form`);
  if(form.submitted_id)return toast(`Form already submitted as #${form.submitted_id}`);
  const sections=(form.steps||[]).length?form.steps:[{id:'single',title:'Details'}];
  modal(`${esc(form.name)} · v${form.version}`,`
    <p class="small-note">Process #${form.instance_id} · ${esc(form.step_key)} · Published form v${form.version}</p>
    <div id="m3-bound-form" data-form-id="${form.form_id}">${sections.map(stage=>`<section class="m3-form-stage"><h3>${esc(stage.title)}</h3>
      ${form.fields.filter(f=>(f.step_id||sections[0].id)===stage.id).map(field=>`
      <div data-m3-form-field="${esc(field.id)}" class="fb-answer-row"><label id="m3-bound-label-${esc(field.id)}" for="fb-answer-${esc(field.id)}">${esc(field.label)} ${field.required?'*':''}</label>
      ${field.type==='radio'?'<div role="group" aria-labelledby="m3-bound-label-'+esc(field.id)+'">'+fbFieldInput(field)+'</div>':fbFieldInput(field)}</div>`).join('')}</section>`).join('')}</div>
    <p class="small-note">This submission will be permanently linked to the active process step.</p>`,async()=>{
    const fields=document.querySelectorAll('#m3-bound-form [data-m3-form-field]'),answers={};
    for(const row of fields){
      if(row.hidden)continue;
      const id=row.dataset.m3FormField,def=form.fields.find(f=>f.id===id),input=row.querySelector(`[data-fb-answer="${id}"]`);
      if(def.type==='checkbox')answers[id]=Boolean(input.checked);
      else if(def.type==='radio')answers[id]=row.querySelector('input:checked')?.value||'';
      else if(def.type==='file'){
        const file=input.files?.[0];
        if(!file){answers[id]=null;continue}
        if(file.size>512*1024)throw Error('File exceeds 512 KiB');
        const types={pdf:'application/pdf',png:'image/png',jpg:'image/jpeg',jpeg:'image/jpeg',txt:'text/plain'};
        const up=await api(`${wid()}/process-instances/${instanceId}/form-upload`,{method:'POST',body:JSON.stringify({
          field_id:id,filename:file.name,content_type:file.type||types[file.name.split('.').pop().toLowerCase()],data_base64:await fbFileData(file)
        })});
        answers[id]=up.id;
      }else answers[id]=input?.value||'';
    }
    await api(`${wid()}/process-instances/${instanceId}/form-submissions`,{
      method:'POST',body:JSON.stringify({answers,idempotency_key:crypto.randomUUID()})});
    return {nextModal:async()=>{await refresh();await processViewModal(instanceId)}};
  },'Submit form');
  function setVisible(){
    const values={};
    form.fields.forEach(f=>{
      const row=document.querySelector(`[data-m3-form-field="${f.id}"]`);if(!row)return;
      const visible=fbConditionVisible(f.show_if,values);
      row.hidden=!visible;row.querySelectorAll('input,select,textarea').forEach(x=>{x.disabled=!visible});
      if(visible){const el=row.querySelector(`[data-fb-answer="${f.id}"]`);
        values[f.id]=f.type==='checkbox'?Boolean(el?.checked):f.type==='radio'?row.querySelector('input:checked')?.value||'':el?.value||'';}
    });
  }
  document.querySelector('#m3-bound-form').addEventListener('change',setVisible);
  document.querySelector('#m3-bound-form').addEventListener('input',setVisible);
  setVisible();
}
