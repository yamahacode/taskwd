import { Button, Card } from '@uipath/apollo-wind/components/ui';
import { Database, Trash2 } from 'lucide-react';
import { changeAutofillSource, createAutofill, setAutofillFieldMapping } from './formAuthoringModel.mjs';

export type Autofill={collection_id:number;lookup_form_field:string;lookup_record_field:string;
 field_map:Record<string,string>};
export type DataCollection={id:number;name:string;archived_at?:string|null;
 fields:{key:string;label?:string;type:string}[]};
type Field={id:string;label:string;type:string};
type Props={fields:Field[];config:Autofill|null;collections:DataCollection[];
 onChange:(config:Autofill|null)=>void;onError:(error:string)=>void};
const lookupTypes=['text','email','number','select'];
const compatible=(target:string,source:string)=>{
 if(target==='checkbox')return source==='boolean';
 if(target==='select'||target==='radio')return source==='text'||source==='select';
 return source!=='relation'&&source!=='boolean';
};
export function FormAutofill({fields,config,collections,onChange,onError}:Props){
 const current=collections.find(row=>row.id===config?.collection_id);
 const usable=collections.filter(row=>!row.archived_at);
 const lookups=fields.filter(f=>lookupTypes.includes(f.type));
 const columns=current?.fields||[];
 const possibleSources=columns.filter(f=>lookupTypes.includes(f.type));
 const apply=(fn:()=>Autofill|null)=>{try{onChange(fn())}catch(error){onError((error as Error).message)}};
 return <Card className="wind-surface" data-surface="admin-form-autofill">
  <div className="wind-section-head"><div><h2><Database size={17}/> Autofill from Data Setup</h2>
   <p>Map permitted workspace collection records to your form. This changes only the draft until published.</p></div>
   {config&&<Button size="sm" variant="outline" onClick={()=>onChange(null)}>
    <Trash2 size={15}/> Disable autofill</Button>}
  </div>
  {!config?<div className="wind-form">
   <label>Source collection<select aria-label="Autofill source collection" value=""
    onChange={e=>{
     const row=usable.find(item=>item.id===Number(e.target.value));
     if(!row)return;
     apply(()=>createAutofill({fields},row) as Autofill);
    }}>
    <option value="">Choose a collection to enable autofill</option>
    {usable.map(row=><option key={row.id} value={row.id}>{row.name}</option>)}
   </select></label>
   {!usable.length&&<p className="wind-note">Create a collection through the existing governed Data Setup API before configuring autofill.</p>}
  </div>:<div className="wind-form">
   <label>Source collection<select aria-label="Autofill source collection" value={config.collection_id}
    onChange={e=>{
     const row=usable.find(item=>item.id===Number(e.target.value));
     if(row)apply(()=>createAutofill({fields},row) as Autofill);
    }}>
    {collections.map(row=><option key={row.id} value={row.id}>{row.name}</option>)}
   </select></label>
   <div className="wind-studio-fields">
    <label>Form lookup field<select aria-label="Autofill form lookup field" value={config.lookup_form_field}
     onChange={e=>apply(()=>changeAutofillSource(config,{
      lookup_form_field:e.target.value,field_map:Object.fromEntries(Object.entries(config.field_map)
       .filter(([key])=>key!==e.target.value))}) as Autofill)}>
     {lookups.map(f=><option key={f.id} value={f.id}>{f.label}</option>)}
    </select></label>
    <label>Source record lookup column<select aria-label="Autofill source lookup column" value={config.lookup_record_field}
     onChange={e=>apply(()=>changeAutofillSource(config,{lookup_record_field:e.target.value}) as Autofill)}>
     {possibleSources.map(f=><option key={f.key} value={f.key}>{f.label||f.key}</option>)}
    </select></label>
   </div>
   <h3>Mapped fields</h3>
   {fields.filter(field=>field.type!=='file'&&field.id!==config.lookup_form_field).map(field=>
    <label key={field.id}>{field.label}
     <select aria-label={'Autofill '+field.label} value={config.field_map[field.id]||''}
      onChange={e=>apply(()=>setAutofillFieldMapping(config,field.id,e.target.value) as Autofill)}>
      <option value="">Do not autofill</option>
      {columns.filter(column=>compatible(field.type,column.type)).map(column=>
       <option key={column.key} value={column.key}>{column.label||column.key}</option>)}
     </select>
    </label>)}
   <p className="wind-note">A valid autofill needs a lookup pair and 1–20 mapped targets. The server checks collection access and source compatibility on save.</p>
  </div>}
 </Card>;
}
