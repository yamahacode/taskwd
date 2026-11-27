import { useEffect, useState, type FormEvent } from 'react';
import { Badge, Button, Card, Input } from '@uipath/apollo-wind/components/ui';
import { RefreshCw, UserPlus, Users, Trash2 } from 'lucide-react';
import { assignableRoles, canChangeMemberRole, canRemoveMember } from './teamPolicy.mjs';
import { isAdministrator } from './model.mjs';

type Member={id:number;name:string;email:string;role:'owner'|'admin'|'member'|'viewer'};
type Props={wid:number;csrf:string;role:string;userId:number;
 onError:(message:string)=>void;onNotice:(message:string)=>void};
async function api<T>(path:string,csrf:string,options:RequestInit={}):Promise<T>{
 const response=await fetch(path,{credentials:'same-origin',...options,headers:{
  ...(options.body?{'Content-Type':'application/json'}:{}),
  ...(options.method&&options.method!=='GET'?{'X-CSRF-Token':csrf}:{}),
  ...options.headers}});
 const body=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(body.error||'Request failed ('+response.status+')');
 return body as T;
}
export function TeamStudio({wid,csrf,role,userId,onError,onNotice}:Props){
 const [people,setPeople]=useState<Member[]>([]);
 const [email,setEmail]=useState('');
 const [newRole,setNewRole]=useState('member');
 const [loading,setLoading]=useState(false);
 const [busy,setBusy]=useState(false);
 const [refresh,setRefresh]=useState(0);
 const url='/api/w/'+wid+'/members';
 const roles=assignableRoles(role).filter(r=>r!=='owner');
 useEffect(()=>{
  let live=true;setLoading(true);
  api<Member[]>(url,csrf).then(items=>{if(live)setPeople(items)})
   .catch(error=>{if(live)onError((error as Error).message)})
   .finally(()=>{if(live)setLoading(false)});
  return ()=>{live=false};
 },[url,csrf,refresh,onError]);
 const perform=async(fn:()=>Promise<void>)=>{
  setBusy(true);onError('');
  try{await fn();setRefresh(n=>n+1)}catch(error){onError((error as Error).message)}
  finally{setBusy(false)}
 };
 const add=(event:FormEvent)=>{event.preventDefault();void perform(async()=>{
  if(!email.trim())throw new Error('Enter an existing registered user email.');
  if(!roles.includes(newRole))throw new Error('This role cannot be assigned.');
  await api(url,csrf,{method:'POST',body:JSON.stringify({email:email.trim(),role:newRole})});
  setEmail('');onNotice('Workspace member added.');
 })};
 const update=(person:Member,nextRole:string)=>{
  if(!canChangeMemberRole(role,person,userId,nextRole))return;
  void perform(async()=>{
   await api(url+'/'+person.id,csrf,{method:'PATCH',body:JSON.stringify({role:nextRole})});
   onNotice('Member role updated.');
  });
 };
 const remove=(person:Member)=>{
  if(!canRemoveMember(role,person,userId,people.filter(p=>p.role==='owner').length))return;
  if(!window.confirm('Remove '+person.name+' from this workspace? This revokes access, unassigns their tasks and retains historical records.'))return;
  void perform(async()=>{
   await api(url+'/'+person.id,csrf,{method:'DELETE'});
   onNotice('Member removed from the workspace.');
  });
 };
 const manage=isAdministrator(role);
 return <div className="wind-studio" data-surface={manage?'admin-team':'team-roster'}>
  {manage&&<Card className="wind-surface">
   <div className="wind-section-head"><div><h2>Team and access</h2>
    <p>Manage registered workspace members. The backend protects owners, self-changes and privileged roles.</p></div>
    <Button size="sm" variant="outline" disabled={loading} onClick={()=>setRefresh(n=>n+1)}><RefreshCw size={15}/> Refresh</Button>
   </div>
   <form className="wind-team-add" onSubmit={add}>
    <label>Registered email<Input type="email" required value={email}
     onChange={e=>setEmail(e.target.value)} placeholder="colleague@example.com"/></label>
    <label>Role<select value={newRole} onChange={e=>setNewRole(e.target.value)}>
     {roles.map(r=><option key={r} value={r}>{r}</option>)}
    </select></label>
    <Button type="submit" disabled={busy||!email.trim()}><UserPlus size={15}/> Add member</Button>
   </form>
   <p className="wind-note">The user must register locally before they can be added to a workspace. Owner permissions cannot be granted through the quick-add control.</p>
  </Card>}
  <Card className="wind-surface">
   <div className="wind-section-head"><div><h2>Workspace members</h2>
    <p>{people.length} current members{manage?'':'. Role changes are managed by workspace administrators.'}</p></div></div>
   {people.map(person=>{
    const canEdit=manage&&person.id!==userId&&person.role!=='owner'&&
      !(person.role==='admin'&&role!=='owner');
    return <div className="wind-register-row" key={person.id}>
     <Users size={17}/><div><strong>{person.name}{person.id===userId?' (you)':''}</strong>
      <small>{person.email}</small></div>
     {canEdit?<label className="wind-member-role">Role<select
      value={person.role} disabled={busy}
      onChange={e=>update(person,e.target.value)}>
      {[...new Set([...roles,person.role])].map(next=><option key={next} value={next}
       disabled={!canChangeMemberRole(role,person,userId,next)}>{next}</option>)}
      </select></label>:<Badge variant="secondary">{person.role}</Badge>}
     {manage&&<Button size="xs" variant="outline" disabled={busy||!canRemoveMember(role,person,userId,people.filter(p=>p.role==='owner').length)}
      aria-label={'Remove '+person.name} onClick={()=>remove(person)}><Trash2 size={15}/></Button>}
    </div>;
   })}
   {!people.length&&<div className="wind-empty"><Users size={22}/><strong>No members found</strong></div>}
  </Card>
 </div>;
}
