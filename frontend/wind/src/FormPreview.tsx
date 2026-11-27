import { useEffect, useState } from 'react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { ArrowLeft, ArrowRight, Eye } from 'lucide-react';
import { cleanFormAnswers, fieldsInStage } from './formSubmissionModel.mjs';

type Field={id:string;type:string;label:string;help?:string;placeholder?:string;required:boolean;
 options?:string[];show_if?:unknown;step_id?:string};
type Definition={name:string;description:string;fields:Field[];
 steps:{id:string;title:string;description?:string}[]};
type Props={definition:Definition;onClose:()=>void};

export function FormPreview({definition,onClose}:Props){
 const [answers,setAnswers]=useState<Record<string,unknown>>({});
 const [stage,setStage]=useState(0);
 const count=Math.max(1,definition.steps.length);
 const fields:Field[]=fieldsInStage(definition,stage,answers);
 const visible=cleanFormAnswers(definition,answers);
 useEffect(()=>{setStage(0);setAnswers({})},[definition.name]);
 const update=(key:string,value:unknown)=>setAnswers(prev=>({...prev,[key]:value}));
 const fieldControl=(field:Field)=>{
  const current=answers[field.id];
  if(field.type==='textarea')return <textarea aria-label={field.label}
   value={String(current??'')} placeholder={field.placeholder||''}
   onChange={e=>update(field.id,e.target.value)}/>;
  if(field.type==='select')return <select aria-label={field.label} value={String(current??'')}
   onChange={e=>update(field.id,e.target.value)}>
   <option value="">Choose…</option>
   {(field.options||[]).map(option=><option key={option} value={option}>{option}</option>)}
  </select>;
  if(field.type==='radio')return <div className="wind-radio-options">
   {(field.options||[]).map(option=><label key={option} className="wind-inline">
    <input type="radio" name={'preview-'+field.id} value={option}
     checked={current===option} onChange={()=>update(field.id,option)}/>{option}</label>)}
  </div>;
  if(field.type==='checkbox')return <label className="wind-inline">
   <input type="checkbox" checked={current===true}
    onChange={e=>update(field.id,e.target.checked)}/> Yes</label>;
  if(field.type==='file')return <div className="wind-note">File upload appears here for a published form. Preview never creates an attachment.</div>;
  return <Input type={['email','number','date'].includes(field.type)?field.type:'text'}
   aria-label={field.label} value={String(current??'')} placeholder={field.placeholder||''}
   onChange={e=>update(field.id,e.target.value)}/>;
 };
 return <Card className="wind-surface" data-surface="form-draft-preview">
  <div className="wind-section-head"><div><h2><Eye size={17}/> Preview: {definition.name}</h2>
   <p>{definition.description||'Preview uses your unsaved draft. No data is submitted.'}</p></div>
   <Button size="sm" variant="outline" onClick={onClose}>Close preview</Button>
  </div>
  <Badge variant="secondary">{definition.steps.length?'Stage '+(stage+1)+' of '+count:'Single-page preview'}</Badge>
  {definition.steps.length>0&&<h3>{definition.steps[stage]?.title}</h3>}
  {definition.steps[stage]?.description&&<p>{definition.steps[stage].description}</p>}
  <div className="wind-form wind-fields">
   {fields.map(field=><div className="wind-preview-field" key={field.id}>
    <label className="wind-preview-label">{field.label}{field.required?' *':''}</label>
    {fieldControl(field)}
    {field.help&&<small className="quiet">{field.help}</small>}
   </div>)}
   {!fields.length&&<p className="quiet">No visible fields at this stage. Check earlier conditional answers.</p>}
  </div>
  <div className="wind-actions">
   <Button size="sm" variant="outline" disabled={stage===0} onClick={()=>setStage(n=>n-1)}>
    <ArrowLeft size={14}/> Previous</Button>
   {stage<count-1&&<Button size="sm" onClick={()=>setStage(n=>n+1)}>
    Next stage <ArrowRight size={14}/></Button>}
  </div>
  <p className="wind-note" role="status">Preview only · {Object.keys(visible).length} currently visible answers · No submission or upload.</p>
 </Card>;
}
