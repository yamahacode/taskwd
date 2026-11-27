// Parses the import-source field mapping the administrator typed; never surfaces raw JSON.parse errors.
export function parseFieldMapping(text){
 let value;
 try{value=JSON.parse(String(text||'').trim()||'{}')}
 catch{throw new Error('Field mapping must be valid JSON, for example {"title":"external_title"}.')}
 if(typeof value!=='object'||value===null||Array.isArray(value))
  throw new Error('Map destination field keys to source keys, for example {"title":"external_title"}.');
 for(const [key,source] of Object.entries(value))
  if(typeof source!=='string'||!source.trim())throw new Error('Mapping for "'+key+'" must be a source key name.');
 return value;
}
