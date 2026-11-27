export function validateCollectionDraft(draft) {
 const name=String(draft.name||'').trim(), slug=String(draft.slug||'');
 if(!name||name.length>100)throw new Error('Collection name must contain 1–100 characters');
 if(!/^[a-z][a-z0-9_]{0,39}$/.test(slug))throw new Error('Collection slug must use lowercase letters, digits or underscores');
 const fields=(draft.fields||[]).map(field=>field.type==='select'?{
  ...field,options:(field.options||[]).map(value=>String(value).trim()).filter(Boolean)
 }:field);
 if(fields.length<1||fields.length>40)throw new Error('Configure 1–40 fields');
 const keys=new Set();
 for(const field of fields){
  if(!/^[a-z][a-z0-9_]{0,39}$/.test(field.key||'')||keys.has(field.key))throw new Error('Field keys must be unique lowercase identifiers');
  keys.add(field.key);
  if(!field.label||field.label.trim().length>100)throw new Error('Field label is required');
  if(!['text','number','boolean','date','email','select','relation'].includes(field.type))throw new Error('Unsupported field type');
  if(field.type==='select'&&(field.options?.length<2||new Set(field.options).size!==field.options.length))throw new Error('Select fields require unique choices');
  if(field.type==='relation'&&!(Number.isInteger(field.target_collection_id)&&field.target_collection_id>0))throw new Error('Relation fields need a target collection');
 }
 return {...draft,name,fields};
}
export function encodeRecordValues(fields,values) {
 const encoded={};
 for(const field of fields){
  const value=values[field.key];
  if(value===undefined&&field.type==='boolean'){
   encoded[field.key]=false;continue;
  }
  if(value===''||value===undefined||value===null){encoded[field.key]=null;continue}
  if(field.type==='boolean'){encoded[field.key]=value===true||value==='true';continue}
  if(field.type==='number'||field.type==='relation'){
   const number=Number(value);
   if(!Number.isFinite(number)||(field.type==='relation'&&(!Number.isInteger(number)||number<1)))throw new Error(field.key+' must be a valid number');
   encoded[field.key]=number;continue;
  }
  encoded[field.key]=String(value);
 }
 return encoded;
}
