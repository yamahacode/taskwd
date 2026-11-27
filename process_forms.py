"""M3 immutable form evidence for process steps (published form version pinned per process)."""
import hashlib
import json
import math
import process_foundation as foundation
import process_execution as execution
import forms_engine as forms

SCHEMA="""
CREATE TABLE IF NOT EXISTS process_form_submissions (
 id INTEGER PRIMARY KEY,
 workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE RESTRICT,
 instance_id INTEGER NOT NULL REFERENCES process_instances(id) ON DELETE RESTRICT,
 step_instance_id INTEGER NOT NULL UNIQUE REFERENCES process_step_instances(id) ON DELETE RESTRICT,
 form_id INTEGER NOT NULL REFERENCES forms(id) ON DELETE RESTRICT,
 form_version INTEGER NOT NULL,
 submission_id INTEGER NOT NULL UNIQUE REFERENCES form_submissions(id) ON DELETE RESTRICT,
 idempotency_key TEXT NOT NULL,
 request_hash TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(instance_id,idempotency_key)
);
CREATE INDEX IF NOT EXISTS idx_process_form_submissions_instance ON process_form_submissions(instance_id);
CREATE TRIGGER IF NOT EXISTS process_form_submission_no_update BEFORE UPDATE ON process_form_submissions
 BEGIN SELECT RAISE(ABORT,'Bound submissions cannot be edited'); END;
CREATE TRIGGER IF NOT EXISTS process_form_submission_no_delete BEFORE DELETE ON process_form_submissions
 BEGIN SELECT RAISE(ABORT,'Bound submissions cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS process_form_submission_workspace_guard BEFORE INSERT ON process_form_submissions
 WHEN NOT EXISTS(SELECT 1 FROM process_step_instances s WHERE s.id=NEW.step_instance_id
                 AND s.instance_id=NEW.instance_id AND s.workspace_id=NEW.workspace_id)
 OR NOT EXISTS(SELECT 1 FROM form_submissions f WHERE f.id=NEW.submission_id
                 AND f.workspace_id=NEW.workspace_id AND f.form_id=NEW.form_id AND f.form_version=NEW.form_version)
 BEGIN SELECT RAISE(ABORT,'Process form association must match workspace, step and published version'); END;
"""


def schema(c):c.executescript(SCHEMA)


def _active(c,wid,run_id):
    run=foundation._instance(c,wid,run_id)
    if run['status']!='active':raise FileExistsError('Process is no longer active')
    step=execution._step(c,run)
    definition=json.loads(run['definition_json'])['steps'][step['position']]
    if not definition.get('form_id'):
        raise LookupError('This step has no attached form')
    return run,step,definition


def _snapshot(c,step):
    saved=c.execute('SELECT definition_json FROM form_versions WHERE form_id=? AND version=?',
                    (step['form_id'],step['form_version'])).fetchone()
    if not saved:raise FileExistsError('Pinned form version is unavailable')
    return json.loads(saved['definition_json'])


def active_form(c,wid,run_id):
    _,step,defn=_active(c,wid,run_id)
    body=_snapshot(c,defn)
    submission=c.execute('SELECT submission_id FROM process_form_submissions WHERE step_instance_id=?',(step['id'],)).fetchone()
    return {'instance_id':run_id,'step_key':defn['key'],'form_id':defn['form_id'],
            'version':defn['form_version'],'name':body['name'],'description':body['description'],
            'fields':body['fields'],'steps':body['steps'],'submit_roles':body['submit_roles'],
            'submitted_id':submission['submission_id'] if submission else None}


def submit(c,wid,run_id,actor,payload):
    if not isinstance(payload,dict) or set(payload)!={'answers','idempotency_key'}:
        raise ValueError('Answers and idempotency key required')
    answers=payload['answers']
    key=foundation._string(payload['idempotency_key'],'idempotency key',120)
    execution._transaction(c)
    foundation._instance(c,wid,run_id)  # Workspace-isolated before replay lookup.
    fingerprint=hashlib.sha256(json.dumps({'actor':actor,'answers':answers},sort_keys=True,separators=(',',':')).encode()).hexdigest()
    replay=c.execute('''SELECT p.submission_id,p.form_id,p.form_version,p.request_hash,s.submitted_by
       FROM process_form_submissions p JOIN form_submissions s ON s.id=p.submission_id
       WHERE p.workspace_id=? AND p.instance_id=? AND p.idempotency_key=?''',(wid,run_id,key)).fetchone()
    if replay:
        if replay['request_hash']==fingerprint and replay['submitted_by']==actor:
            return {'id':replay['submission_id'],'form_id':replay['form_id'],'form_version':replay['form_version']},False
        raise FileExistsError('Idempotency key is already used with different submission data')
    run,step,defn=_active(c,wid,run_id)
    role=execution._role(c,wid,actor)
    if role=='viewer':raise PermissionError('Read-only members cannot submit forms')
    # Restrict form evidence to the person assigned this step, or an authorized administrator.
    if role not in ('owner','admin'):
        assigned=c.execute('''SELECT t.assigned_to FROM process_task_links l JOIN tasks t ON t.id=l.task_id
                              WHERE l.step_instance_id=? ORDER BY l.id LIMIT 1''',(step['id'],)).fetchone()
        if not assigned or assigned['assigned_to']!=actor:
            raise PermissionError('This form is not assigned to you')
    if defn['type']=='approval' and (role not in ('admin','owner') or run['started_by']==actor):
        raise PermissionError('Independent manager approval is required')
    snapshot=_snapshot(c,defn)
    if role not in snapshot['submit_roles']:
        raise PermissionError('Your role cannot submit this form')
    previous=c.execute('SELECT submission_id,idempotency_key,request_hash FROM process_form_submissions WHERE step_instance_id=?',
                       (step['id'],)).fetchone()
    if previous:
        if previous['idempotency_key']==key and previous['request_hash']==fingerprint:
            return {'id':previous['submission_id'],'form_id':defn['form_id'],'form_version':defn['form_version']},False
        raise FileExistsError('Step already has a submitted form; changes require an authorized revision process')
    normalized,uploads=forms.validate_answers(c,wid,defn['form_id'],actor,snapshot['fields'],answers)
    cur=c.execute('''INSERT INTO form_submissions(workspace_id,form_id,form_version,form_name,fields_snapshot_json,answers_json,submitted_by)
        VALUES(?,?,?,?,?,?,?)''',(wid,defn['form_id'],defn['form_version'],snapshot['name'],
           json.dumps(snapshot['fields']),json.dumps(normalized),actor))
    sid=cur.lastrowid
    if uploads:
        c.executemany('UPDATE form_uploads SET submission_id=? WHERE id=? AND submission_id IS NULL',[(sid,x) for x in uploads])
    c.execute('''INSERT INTO process_form_submissions(workspace_id,instance_id,step_instance_id,form_id,form_version,submission_id,idempotency_key,request_hash)
        VALUES(?,?,?,?,?,?,?,?)''',(wid,run_id,step['id'],defn['form_id'],defn['form_version'],sid,key,fingerprint))
    foundation._event(c,wid,run_id,'step_form_submitted',actor,
                      {'step_key':defn['key'],'form_id':defn['form_id'],'form_version':defn['form_version'],'submission_id':sid})
    return {'id':sid,'form_id':defn['form_id'],'form_version':defn['form_version']},True

def upload(c,wid,run_id,actor,payload):
    """Upload to a pinned form snapshot, including when the live form changed later."""
    if not isinstance(payload,dict) or set(payload)!={'field_id','filename','content_type','data_base64'}:
        raise ValueError('Field, file name, content type and base64 data required')
    run,step,defn=_active(c,wid,run_id)
    role=execution._role(c,wid,actor)
    if role=='viewer':raise PermissionError('Read-only members cannot upload forms')
    if role not in ('owner','admin'):
        assigned=c.execute('''SELECT t.assigned_to FROM process_task_links l JOIN tasks t ON t.id=l.task_id
           WHERE l.step_instance_id=? ORDER BY l.id LIMIT 1''',(step['id'],)).fetchone()
        if not assigned or assigned['assigned_to']!=actor:raise PermissionError('Form not assigned to you')
    if defn['type']=='approval' and (role not in ('owner','admin') or run['started_by']==actor):
        raise PermissionError('Independent manager approval required')
    snapshot=_snapshot(c,defn)
    if role not in snapshot['submit_roles']:raise PermissionError('Role is not permitted to submit the form')
    if c.execute('SELECT 1 FROM process_form_submissions WHERE step_instance_id=?',(step['id'],)).fetchone():
        raise FileExistsError('Form has already been submitted')
    field=next((x for x in snapshot['fields'] if x['id']==payload['field_id']),None)
    if not field or field['type']!='file':raise ValueError('Choose a file field in the pinned form')
    blob=forms.validate_upload(field,payload['filename'],payload['content_type'],payload['data_base64'])
    cur=c.execute('''INSERT INTO form_uploads(workspace_id,form_id,submitted_by,field_id,filename,content_type,file_size,blob)
      VALUES(?,?,?,?,?,?,?,?)''',(wid,defn['form_id'],actor,field['id'],payload['filename'],payload['content_type'],len(blob),blob))
    return {'id':cur.lastrowid}


def mapped_answers(c,wid,run,step_instance,definition):
    row=c.execute('''SELECT s.answers_json FROM process_form_submissions p
       JOIN form_submissions s ON s.id=p.submission_id
       WHERE p.workspace_id=? AND p.instance_id=? AND p.step_instance_id=? AND p.form_id=? AND p.form_version=?''',
       (wid,run['id'],step_instance['id'],definition['form_id'],definition['form_version'])).fetchone()
    if not row:raise FileExistsError('Submit the assigned form before completing this process step')
    answers=json.loads(row['answers_json']);snapshot=_snapshot(c,definition)
    types={f['id']:f['type'] for f in snapshot['fields']}
    result={}
    for dest,src in definition.get('field_map',{}).items():
        if src not in answers or answers[src] in ('',None):continue
        value=answers[src]
        if types[src]=='number':
            try:value=float(value)
            except (ValueError,TypeError):raise FileExistsError('Invalid saved numerical answer')
            if not math.isfinite(value):raise FileExistsError('Invalid numerical answer')
        result[dest]=value
    return result


def summaries(c,wid,run_id):
    return [dict(x) for x in c.execute('''SELECT p.step_instance_id,st.step_key,p.form_id,p.form_version,
        p.submission_id AS id,p.created_at FROM process_form_submissions p
        JOIN process_step_instances st ON st.id=p.step_instance_id
        WHERE p.workspace_id=? AND p.instance_id=? ORDER BY p.id''',(wid,run_id))]
