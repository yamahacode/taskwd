import {useState,type FormEvent} from 'react';
import {Card,Button,Input} from '@uipath/apollo-wind/components/ui';
import {applyTheme,readTheme,saveTheme} from './themePreference.mjs';

type Props={name:string;email:string;workspace:string;role:string;wid:number;onOpenAdmin:()=>void;onCreateWorkspace:(name:string)=>Promise<void>};
export function WorkspaceSettings({name,email,workspace,role,wid,onOpenAdmin,onCreateWorkspace}:Props){
 const [newName,setNewName]=useState('');
 const [creating,setCreating]=useState(false);
 const [createError,setCreateError]=useState('');
 async function createWorkspace(event:FormEvent<HTMLFormElement>){
  event.preventDefault();
  if(!newName.trim()||creating)return;
  setCreating(true);setCreateError('');
  try{await onCreateWorkspace(newName.trim());setNewName('')}
  catch(cause){setCreateError((cause as Error).message)}
  finally{setCreating(false)}
 }
 const admin=role==='owner'||role==='admin';
 const [theme,setTheme]=useState(()=>readTheme());
 const chooseTheme=(value:string)=>setTheme(applyTheme(document.documentElement,saveTheme(undefined,value),document.body));
 return <div className="wind-studio" data-surface="workspace-settings">
  <Card className="wind-surface"><h2>Account</h2>
   <p className="quiet">Account information is maintained by the existing TaskAFDY authentication service.</p>
   <dl><dt>Name</dt><dd>{name}</dd><dt>Email</dt><dd>{email}</dd></dl>
  </Card>
  <Card className="wind-surface"><h2>Current workspace</h2>
   <dl><dt>Workspace</dt><dd>{workspace}</dd><dt>Your role</dt><dd>{role}</dd></dl>
   <p>Switch workspaces using the selector in the top bar.</p>
   <form onSubmit={createWorkspace} className="wind-form">
    <label>Workspace name
     <Input aria-label="Workspace name" maxLength={100} required value={newName}
      onChange={e=>setNewName(e.target.value)}/>
    </label>
    <Button type="submit" disabled={creating}>{creating?'Creating…':'Create workspace'}</Button>
   </form>
   {createError&&<p role="alert">{createError}</p>}
   {admin?<Button size="sm" variant="outline" onClick={onOpenAdmin}>Open administration</Button>:
    <p className="quiet">Workspace governance is managed by administrators.</p>}
  </Card>
  <Card className="wind-surface"><h2>Your data</h2>
   <p>TaskAFDY stores your workspace data in its local SQLite database. Back up your installation before upgrades or moving computers.</p>
   <a className="wind-link" href={'/api/w/'+wid+'/export'} download>Export workspace (JSON)</a>
   <p className="quiet">For a restorable database backup, use the verified backup and restore commands in Help & Documentation.</p>
  </Card>
  <Card className="wind-surface"><h2>Appearance</h2>
   <p className="quiet">Stored only in this browser. It is shared with the legacy interface and is not an account setting.</p>
   <div className="wind-actions" role="group" aria-label="Color theme">
    <Button size="sm" variant={theme==='light'?'default':'outline'} aria-pressed={theme==='light'} onClick={()=>chooseTheme('light')}>Light</Button>
    <Button size="sm" variant={theme==='dark'?'default':'outline'} aria-pressed={theme==='dark'} onClick={()=>chooseTheme('dark')}>Dark</Button>
   </div>
  </Card>
  <Card className="wind-surface"><h2>Account preferences</h2>
   <p>The existing backend does not provide an account-preferences API. No settings are stored locally or silently changed by this screen.</p>
  </Card>
 </div>;
}
export function HelpDocumentation(){
 return <div className="wind-studio" data-surface="help-documentation">
  <Card className="wind-surface"><h2>Getting started</h2><p>Use Overview to find current work, My Work for assigned tasks, and My Day to prioritize deadlines.</p>
   <p>Work Items group related tasks. Task Board and Calendar provide alternate planning views.</p></Card>
  <Card className="wind-surface"><h2>Processes and forms</h2>
   <p>Open Processes to start published processes and complete assigned steps. Process-bound tasks must be completed through the process controls.</p>
   <p>Open Forms to complete published forms. Submitted responses may be subject to administrator review.</p></Card>
  <Card className="wind-surface"><h2>Custom Pages</h2>
   <p>Custom Pages lists only the pages your role is allowed to read. Record editing appears only where your role has write access.</p>
   <p>Ask a workspace administrator if an expected page is not visible.</p></Card>
  <Card className="wind-surface"><h2>Administration and data</h2>
   <p>Owners and administrators can configure published forms, workflows, process definitions, collections, integrations, and page permissions from Administration.</p>
   <p>Changes to external integrations may require separate connection and tenant permissions.</p></Card>
  <Card className="wind-surface"><h2>Installation and offline operation</h2>
   <p>Run the local Python server before opening TaskAFDY. Windows, macOS and Linux launchers are included in the application folder.</p>
   <p>Core workspace work is local-first. Cloud sync, email delivery and remote webhooks require network connectivity.</p>
  </Card>
  <Card className="wind-surface"><h2>Database backup and restoration</h2>
   <p>Before upgrades or moving computers, make a verified backup and keep an encrypted copy separately.</p>
   <pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere',minWidth:0}}><code>{'python manage.py backup --output backups/taskafdy-manual.sqlite3\npython manage.py verify --file backups/taskafdy-manual.sqlite3'}</code></pre>
   <p>Stop the TaskAFDY server before restoring an authorized backup.</p>
   <pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere',minWidth:0}}><code>python manage.py restore --input backups/taskafdy-manual.sqlite3 --server-stopped</code></pre>
   <p>Restart the application and verify your records and workflow history after restoration. See BACKUPS.md for detailed instructions.</p>
  </Card>
  <Card className="wind-surface"><h2>Integrations</h2>
   <p>Microsoft 365 SharePoint and Excel connections require tenant consent, appropriate Microsoft Graph permissions and network access. Review connection status and mappings in Administration.</p>
   <p>Incoming webhooks use their generated secret and unique event identifiers. Check delivery and run history before retrying an outgoing event.</p>
  </Card>
  <Card className="wind-surface"><h2>Support and troubleshooting</h2>
   <p>For a loading error, verify the TaskAFDY Python server is running, confirm the selected workspace, and use Refresh.</p>
   <p>For permission errors, ask a workspace owner to review access. Do not bypass process approvals or role restrictions.</p>
  </Card>
 </div>;
}
