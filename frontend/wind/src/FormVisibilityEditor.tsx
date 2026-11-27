import { Button } from '@uipath/apollo-wind/components/ui';
import { Plus, Trash2 } from 'lucide-react';
import { addVisibilityRule, removeVisibilityRule,
 setVisibilityMode, updateVisibilityRule, visibilityEditor } from './formAuthoringModel.mjs';

type Atom={field:string;equals?:string|boolean;not_equals?:string|boolean};
type Field={id:string;label:string;type:string;options?:string[];show_if?:unknown};
type FormShape={fields:Field[]};
type Props<T extends FormShape>={form:T;fieldId:string;onChange:(form:T)=>void;onError:(message:string)=>void};
const choiceTypes=['select','radio','checkbox'];
export function FormVisibilityEditor<T extends FormShape>({form,fieldId,onChange,onError}:Props<T>){
 const current=form.fields.find(x=>x.id===fieldId);
 const index=form.fields.findIndex(x=>x.id===fieldId);
 if(!current)return null;
 const sources=form.fields.slice(0,index).filter(item=>choiceTypes.includes(item.type));
 const editor=visibilityEditor(form,fieldId) as {mode:'always'|'all'|'any';rules:Atom[]};
 const run=(fn:()=>T)=>{try{onChange(fn())}catch(error){onError((error as Error).message)}};
 return <section className="wind-form-visibility" aria-label="Field visibility conditions">
  <label>Field visibility<select aria-label="Field visibility mode" value={editor.mode}
   onChange={e=>run(()=>setVisibilityMode(form,fieldId,e.target.value) as T)}>
   <option value="always">Always visible</option>
   <option value="all">All conditions (AND)</option>
   <option value="any">Any condition (OR)</option>
  </select></label>
  {editor.mode!=='always'&&<>
   <p className="quiet">Rules refer to earlier choice or checkbox fields. Only currently visible parent answers are used.</p>
   {editor.rules.map((rule,row)=>{
    const source=sources.find(x=>x.id===rule.field);
    const operator=Object.hasOwn(rule,'not_equals')?'not_equals':'equals';
    const value=rule[operator];
    return <div className="wind-visibility-row" key={fieldId+'-visibility-'+row}>
     <label>Source<select aria-label={'Visibility source '+(row+1)} value={rule.field}
      onChange={e=>{
       const target=sources.find(item=>item.id===e.target.value);
       if(!target)return;
       const nextValue=target.type==='checkbox'?true:target.options?.[0]||'';
       run(()=>updateVisibilityRule(form,fieldId,row,{
        field:target.id,[operator]:nextValue}) as T);
      }}>
      {sources.map(item=><option key={item.id} value={item.id}>{item.label}</option>)}
     </select></label>
     <label>Comparison<select aria-label={'Visibility comparison '+(row+1)} value={operator}
      onChange={e=>run(()=>updateVisibilityRule(form,fieldId,row,{
       [e.target.value]:value}) as T)}>
      <option value="equals">Equals</option><option value="not_equals">Does not equal</option>
     </select></label>
     <label>Value<select aria-label={'Visibility value '+(row+1)} value={String(value??'')}
      onChange={e=>run(()=>updateVisibilityRule(form,fieldId,row,{
       [operator]:source?.type==='checkbox'?e.target.value==='true':e.target.value}) as T)}>
      {(source?.type==='checkbox'?['true','false']:source?.options||[]).map(item=>
       <option value={item} key={item}>{item}</option>)}
     </select></label>
     <Button size="xs" variant="ghost" aria-label={'Remove visibility condition '+(row+1)}
      onClick={()=>run(()=>removeVisibilityRule(form,fieldId,row) as T)}>
      <Trash2 size={14}/></Button>
    </div>;
   })}
   <Button size="sm" variant="outline" disabled={!sources.length||editor.rules.length>=8}
    onClick={()=>run(()=>addVisibilityRule(form,fieldId) as T)}>
    <Plus size={15}/> Add visibility condition</Button>
  </>}
  {!sources.length&&<p className="quiet">Add a select, radio or checkbox field before this field to use conditions.</p>}
 </section>;
}
