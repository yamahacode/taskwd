/** UI capabilities must never exceed backend workspace-member authorization. */
export function assignableRoles(actorRole){
 return actorRole==='owner'?['owner','admin','member','viewer']:
  actorRole==='admin'?['member','viewer']:[];
}
export function canChangeMemberRole(actorRole,person,actorId,newRole){
 if(!person||person.id===actorId)return false;
 if(!assignableRoles(actorRole).includes(newRole))return false;
 if(person.role==='owner')return false; // final owner and ownership transfers remain a protected operation.
 if(person.role==='admin'&&actorRole!=='owner')return false;
 return true;
}
export function canRemoveMember(actorRole,person,actorId,ownerCount){
 if(!person||person.id===actorId)return false;
 if(actorRole!=='admin'&&actorRole!=='owner')return false;
 if(person.role==='owner')return false; // conservatively disallow removing owners through UI.
 if(person.role==='admin'&&actorRole!=='owner')return false;
 return true;
}
