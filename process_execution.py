"""M2 transactional human-step orchestration. No external I/O inside transitions."""
import hashlib
import json
import math

import process_foundation as foundation

SCHEMA = """
CREATE TABLE IF NOT EXISTS process_commands (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE RESTRICT,
 instance_id INTEGER NOT NULL REFERENCES process_instances(id) ON DELETE RESTRICT,
 command_key TEXT NOT NULL,
 request_hash TEXT NOT NULL,
 result_json TEXT NOT NULL,
 actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(instance_id,command_key)
);
CREATE INDEX IF NOT EXISTS idx_process_commands_instance ON process_commands(instance_id,id);
CREATE TRIGGER IF NOT EXISTS process_commands_no_update BEFORE UPDATE ON process_commands
 BEGIN SELECT RAISE(ABORT,'Process commands cannot be edited'); END;
CREATE TRIGGER IF NOT EXISTS process_commands_no_delete BEFORE DELETE ON process_commands
 BEGIN SELECT RAISE(ABORT,'Process commands cannot be deleted'); END;
"""


def schema(c):
    c.executescript(SCHEMA)


def _json(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'))


def _role(c,wid,actor):
    member=c.execute('SELECT role FROM members WHERE workspace_id=? AND user_id=?',(wid,actor)).fetchone()
    if not member:
        raise PermissionError('User is not a workspace member')
    return member['role']


def _admin(c,wid,actor):
    if _role(c,wid,actor) not in ('admin','owner'):
        raise PermissionError('Administrator permission required')


def _transaction(c):
    if not c.in_transaction:
        c.execute('BEGIN IMMEDIATE')


def _step(c,run):
    step=c.execute("SELECT * FROM process_step_instances WHERE instance_id=? AND step_key=? AND status='active'",
                   (run['id'],run['current_step_key'])).fetchone()
    if not step:
        raise FileExistsError('Process has no active step')
    return step


def _idempotent(c,run_id,actor,payload):
    key=foundation._string(payload.get('idempotency_key'), 'idempotency key', 120)
    digest=hashlib.sha256(_json({'actor':actor,'payload':payload}).encode()).hexdigest()
    previous=c.execute('SELECT request_hash,result_json FROM process_commands WHERE instance_id=? AND command_key=?',
                       (run_id,key)).fetchone()
    if previous:
        if previous['request_hash']!=digest:
            raise FileExistsError('Idempotency key reused with changed arguments')
        return key,digest,json.loads(previous['result_json'])
    return key,digest,None


def _store(c,wid,run_id,actor,key,digest,result):
    c.execute('INSERT INTO process_commands (workspace_id,instance_id,command_key,request_hash,result_json,actor_id) VALUES(?,?,?,?,?,?)',
              (wid,run_id,key,digest,_json(result),actor))


def _input_data(raw):
    if not isinstance(raw,dict) or len(raw)>30:
        raise ValueError('Step data must be an object of up to 30 fields')
    for k,v in raw.items():
        if not isinstance(k,str) or not k.isidentifier() or len(k)>64:
            raise ValueError('Invalid step data field')
        if type(v) not in (str,int,float,bool) or (isinstance(v,str) and len(v)>1000) or (type(v) is float and not math.isfinite(v)):
            raise ValueError('Step data values must be short scalar values')
    return raw


def _next_index(snapshot,position,choice,data):
    step=snapshot['steps'][position]
    next_key = step.get('next', snapshot['steps'][position+1]['key'] if position+1<len(snapshot['steps']) else None)
    if choice=='reject':
        next_key=step.get('on_reject')
    else:
        for route in step.get('routes',[]):
            if route['field'] in data and data[route['field']]==route['equals']:
                next_key=route['to']
                break
    if next_key is None:
        return None
    for index,part in enumerate(snapshot['steps']):
        if part['key']==next_key and index>position:
            return index
    raise ValueError('Invalid process transition target')


def _new_step(c,wid,instance_id,snapshot,index,actor):
    target=snapshot['steps'][index]
    cur=c.execute('INSERT INTO process_step_instances(workspace_id,instance_id,step_key,position,step_type) VALUES(?,?,?,?,?)',
                  (wid,instance_id,target['key'],index,target['type']))
    assigned=target.get('assignee_id')
    if assigned is None and target['type']=='approval':
        user=c.execute("SELECT m.user_id FROM members m JOIN process_instances i ON i.id=? WHERE m.workspace_id=? AND m.role IN ('owner','admin') AND m.user_id!=i.started_by ORDER BY CASE m.role WHEN 'owner' THEN 0 ELSE 1 END,m.user_id LIMIT 1",(instance_id,wid)).fetchone()
        assigned=user['user_id'] if user else None
    if assigned is None and target['type']!='approval':
        starter=c.execute('SELECT started_by FROM process_instances WHERE id=?',(instance_id,)).fetchone()
        assigned=starter['started_by'] if starter else None
    if assigned is None:
        assigned=actor
    task=c.execute("INSERT INTO tasks(workspace_id,title,description,status,priority,assigned_to,created_by) VALUES(?,?,?,'todo','medium',?,?)",
                   (wid,target['title'],f"Process: {snapshot['name']}",assigned,actor))
    c.execute('INSERT INTO process_task_links(workspace_id,instance_id,step_instance_id,task_id,linked_by) VALUES(?,?,?,?,?)',
              (wid,instance_id,cur.lastrowid,task.lastrowid,actor))
    foundation._event(c,wid,instance_id,'step_activated',actor,{'step_key':target['key'],'position':index})
    foundation._event(c,wid,instance_id,'task_linked',actor,{'step_key':target['key'],'task_id':task.lastrowid})
    if target['type']=='approval':
        # Approval notifications are transactional with activation, not the result
        # of a fragile workflow action. The workflow trigger is also available
        # for owner-defined routing and escalation policies.
        import alerts
        import durable_queue
        alerts.create(c,wid,[assigned],None,"warning",
            "Process approval required",str(target['title'])[:140],
            "tasks",task.lastrowid)
        durable_queue.enqueue_event(c,wid,"approval_required",task.lastrowid,actor)
    return task.lastrowid


def advance(c,wid,run_id,actor,payload):
    if not isinstance(payload,dict) or set(payload)-{'expected_step_key','decision','idempotency_key','data'}:
        raise ValueError('Invalid transition request')
    _transaction(c)
    run=foundation._instance(c,wid,run_id)
    key,digest,previous=_idempotent(c,run_id,actor,payload)
    if previous is not None:
        return previous,False
    if run['status']!='active':
        raise FileExistsError('Process is not active')
    expected=foundation._string(payload.get('expected_step_key'),'expected step key',40)
    if expected!=run['current_step_key']:
        raise FileExistsError('Step changed; reload the process')
    step_instance=_step(c,run)
    snapshot=json.loads(run['definition_json'])
    current=snapshot['steps'][step_instance['position']]
    role=_role(c,wid,actor)
    if role=='viewer':
        raise PermissionError('Read-only member cannot transition a process')
    decision=payload.get('decision')
    if current['type']=='approval':
        if decision not in ('approve','reject'):
            raise ValueError('An approval requires an approve or reject decision')
        if role not in ('admin','owner') or run['started_by']==actor:
            raise PermissionError('An independent administrator must decide approvals')
    elif decision!='complete':
        raise ValueError('Use complete for a non-approval step')
    links=c.execute('SELECT t.id,t.status,t.assigned_to FROM process_task_links l JOIN tasks t ON t.id=l.task_id WHERE l.step_instance_id=? ORDER BY l.id',
                    (step_instance['id'],)).fetchall()
    if not links:
        raise FileExistsError('Active step has no linked tasks')
    # A member can act on their own assigned work. Admins may intervene except on self-approval.
    if role not in ('admin','owner') and not any(t['assigned_to']==actor for t in links):
        raise PermissionError('This step is not assigned to you')
    if any(t['status']!='done' for t in links[1:]):
        raise FileExistsError('All additional step tasks must be completed before advancing')
    data=_input_data(payload.get('data',{}))
    if decision!='reject' and current.get('form_id'):
        import process_forms
        mapped=process_forms.mapped_answers(c,wid,run,step_instance,current)
        for field,value in mapped.items():
            if field in data and data[field]!=value:
                raise FileExistsError('Step data conflicts with its recorded form submission')
            data[field]=value
    if decision!='reject':
        missing=[field for field in current.get('required_fields',[]) if field not in data or data[field] in ('',None)]
        if missing:
            raise ValueError('Missing required step fields: '+', '.join(missing))
    index=_next_index(snapshot,step_instance['position'],decision,data)
    c.execute("UPDATE process_step_instances SET status='completed',completed_at=CURRENT_TIMESTAMP WHERE id=? AND status='active'",(step_instance['id'],))
    c.execute("UPDATE tasks SET status='done',updated_at=CURRENT_TIMESTAMP WHERE id=?",(links[0]['id'],))
    foundation._event(c,wid,run_id,'approval_'+ ('approved' if decision=='approve' else 'rejected') if current['type']=='approval' else 'step_completed',
                      actor,{'step_key':current['key'],'decision':decision,'data':data})
    new_task_id=None
    if index is None:
        end='cancelled' if decision=='reject' else 'completed'
        c.execute('UPDATE process_instances SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(end,run_id))
        foundation._event(c,wid,run_id,'instance_rejected' if decision=='reject' else 'instance_completed',actor,
                          {'last_step_key':current['key']})
    else:
        new_task_id=_new_step(c,wid,run_id,snapshot,index,actor)
        c.execute('UPDATE process_instances SET current_step_key=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',
                  (snapshot['steps'][index]['key'],run_id))
    result=foundation.list_summary(c,wid,run_id)
    result.update({'new_task_id':new_task_id,'completed_task_id':links[0]['id'],'previous_step_key':current['key']})
    _store(c,wid,run_id,actor,key,digest,result)
    return result,True


def cancel(c,wid,run_id,actor,payload):
    _transaction(c)
    _admin(c,wid,actor)
    if not isinstance(payload,dict) or set(payload)!={'reason'}:
        raise ValueError('Cancellation reason is required')
    reason=foundation._string(payload['reason'],'reason',500)
    run=foundation._instance(c,wid,run_id)
    if run['status']!='active':
        raise FileExistsError('Process is already closed')
    # Retire the active work from employees' assigned queues without erasing its record.
    c.execute("""UPDATE tasks SET assigned_to=NULL,status='backlog',updated_at=CURRENT_TIMESTAMP
        WHERE id IN (SELECT l.task_id FROM process_task_links l JOIN process_step_instances s
        ON s.id=l.step_instance_id WHERE s.instance_id=? AND s.status='active' AND status!='done')""",(run_id,))
    c.execute("UPDATE process_step_instances SET status='cancelled',completed_at=CURRENT_TIMESTAMP WHERE instance_id=? AND status='active'",(run_id,))
    c.execute("UPDATE process_instances SET status='cancelled',updated_at=CURRENT_TIMESTAMP WHERE id=?",(run_id,))
    foundation._event(c,wid,run_id,'instance_cancelled',actor,{'reason':reason})
    return foundation.list_summary(c,wid,run_id)


def reassign(c,wid,run_id,actor,payload):
    _transaction(c)
    _admin(c,wid,actor)
    if not isinstance(payload,dict) or set(payload)!={'assignee_id'}:
        raise ValueError('Assignee is required')
    user_id=foundation._positive(payload['assignee_id'],'assignee')
    if _role(c,wid,user_id)=='viewer':
        raise ValueError('Assignee must be an editable workspace member')
    run=foundation._instance(c,wid,run_id)
    if run['status']!='active':
        raise FileExistsError('Process is closed')
    step=_step(c,run)
    ids=[r['task_id'] for r in c.execute('SELECT task_id FROM process_task_links WHERE step_instance_id=?',(step['id'],))]
    for tid in ids:
        c.execute('UPDATE tasks SET assigned_to=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(user_id,tid))
    foundation._event(c,wid,run_id,'task_reassigned',actor,{'step_key':step['step_key'],'task_ids':ids,'assignee_id':user_id})
    return {'ok':True,'task_ids':ids,'assignee_id':user_id}


def bound_task_guard(c,wid,task_id,old_status,new_status,old_assignee,new_assignee):
    record=c.execute('SELECT i.status FROM process_task_links l JOIN process_instances i ON i.id=l.instance_id WHERE l.workspace_id=? AND l.task_id=?',
                     (wid,task_id)).fetchone()
    if record and (new_status!=old_status or new_assignee!=old_assignee):
        raise FileExistsError('Process-linked task status and assignment are controlled by process commands')


def complete_linked_task(c,wid,run_id,actor,payload):
    """Complete a supplementary task, without advancing its process step."""
    if not isinstance(payload,dict) or set(payload)!={'task_id'}:
        raise ValueError('Task ID is required')
    task_id=foundation._positive(payload['task_id'],'task')
    _transaction(c)
    run=foundation._instance(c,wid,run_id)
    if run['status']!='active':
        raise FileExistsError('Process is closed')
    step=_step(c,run)
    links=c.execute('''SELECT t.id,t.status,t.assigned_to FROM process_task_links l JOIN tasks t ON t.id=l.task_id
                      WHERE l.step_instance_id=? ORDER BY l.id''',(step['id'],)).fetchall()
    if not links or links[0]['id']==task_id:
        raise FileExistsError('Use the process transition to complete the primary task')
    match=next((x for x in links[1:] if x['id']==task_id),None)
    if not match:
        raise LookupError('Task is not linked to the active process step')
    role=_role(c,wid,actor)
    if role not in ('owner','admin') and (role=='viewer' or match['assigned_to']!=actor):
        raise PermissionError('Task is not assigned to you')
    if match['status']=='done':
        return {'task_id':task_id,'already_completed':True},False
    c.execute("UPDATE tasks SET status='done',updated_at=CURRENT_TIMESTAMP WHERE id=?",(task_id,))
    foundation._event(c,wid,run_id,'linked_task_completed',actor,{'step_key':step['step_key'],'task_id':task_id})
    return {'task_id':task_id,'already_completed':False},True
