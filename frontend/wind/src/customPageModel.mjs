export function visiblePages(pages,role) {
 return pages.filter(page=>!page.archived_at && (role==='owner'||role==='admin'||page.read_roles?.includes(role)));
}
export function canEditPage(page,role){
 return Boolean(page&&!page.archived_at&&visiblePages([page],role).length && (role==='owner'||role==='admin'||page.write_roles?.includes(role)));
}
export function encodePageValues(fields,values){
 const result={};
 for(const field of fields){
  const raw=values[field.key];
  if(raw===''||raw===undefined||raw===null){
   if(field.required)throw new Error('Required field: '+field.label);
   result[field.key]=null;continue;
  }
  if(field.type==='number'){
   const number=Number(raw);
   if(!Number.isFinite(number))throw new Error(field.label+' must be a finite number');
   result[field.key]=number;
  }else if(field.type==='relation'){
   const id=Number(raw);
   if(!Number.isInteger(id)||id<=0)throw new Error(field.label+' must reference a record');
   result[field.key]=id;
  }else if(field.type==='boolean'){
   if(typeof raw!=='boolean')throw new Error(field.label+' must be boolean');
   result[field.key]=raw;
  }else result[field.key]=String(raw);
 }
 return result;
}

/** Resolve relation records through an authorized page, or admin collection fallback. */
export function relationRecordsPath(collectionId,pages,role,wid){
 if(!Number.isInteger(collectionId)||collectionId<=0)return null;
 const target=visiblePages(pages,role).find(page=>page.collection_id===collectionId);
 if(target)return '/api/w/'+wid+'/pages/'+target.id+'/records';
 if(role==='owner'||role==='admin')return '/api/w/'+wid+'/data-setup/'+collectionId+'/records';
 return null;
}
