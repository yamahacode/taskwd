"""M3 contract tests: versioned form-to-process-step mappings and guarded execution."""
import unittest
from test_m1_process_foundation import TestM1ProcessFoundation, Client
import server


class TestM3ProcessForms(TestM1ProcessFoundation):
    def form(self):
        result=self.admin.call(self.root+'/forms','POST',{
            'name':'Maintenance intake','status':'published',
            'fields':[{'id':'severity','label':'Severity','type':'select','options':['high','low'],'required':True},
                      {'id':'notes','label':'Notes','type':'text','required':False}]},201)
        return result['id']

    def member_user(self):
        u=Client(self.host)
        _,email=u.register()
        self.admin.call(self.root+'/members','POST',{'email':email,'role':'member'},201)
        return u

    def process(self,fid, form_version=None):
        step={'key':'request','title':'Request','type':'form','form_id':fid,'field_map':{'severity':'severity'},
              'required_fields':['severity'],'routes':[{'field':'severity','equals':'high','to':'approval'}],
              'next':'execute'}
        if form_version is not None:step['form_version']=form_version
        obj=self.admin.call(self.root+'/process-definitions','POST',{'name':'Equipment service','steps':[
            step,{'key':'approval','title':'Approve','type':'approval'},
            {'key':'execute','title':'Execute','type':'task'}]},201)
        self.admin.call(self.root+f"/process-definitions/{obj['id']}/publish",'POST',
                        {'expected_revision':obj['draft_revision']})
        return obj['id']

    def test_form_step_submission_and_route_is_pinned(self):
        fid=self.form();pid=self.process(fid);member=self.member_user()
        run=member.call(self.root+'/process-instances','POST',{'definition_id':pid},201)
        path=self.root+f"/process-instances/{run['id']}"
        published=member.call(path+'/form')
        self.assertEqual(published['version'],1)
        self.assertEqual(published['form_id'],fid)
        member.call(path+'/advance','POST',{'expected_step_key':'request','decision':'complete','idempotency_key':'early'},409)
        submission=member.call(path+'/form-submissions','POST',{'answers':{'severity':'high','notes':'leak'},'idempotency_key':'response1'},201)
        self.assertEqual(submission['form_version'],1)
        self.assertEqual(member.call(path+'/form-submissions','POST',{'answers':{'severity':'high','notes':'leak'},'idempotency_key':'response1'})['id'],submission['id'])
        member.call(path+'/form-submissions','POST',{'answers':{'severity':'low'},'idempotency_key':'response1'},409)
        member.call(path+'/advance','POST',{'expected_step_key':'request','decision':'complete','idempotency_key':'override',
                                           'data':{'severity':'low'}},409)
        out=member.call(path+'/advance','POST',{'expected_step_key':'request','decision':'complete','idempotency_key':'ok'})
        self.assertEqual(out['current_step_key'],'approval')
        detail=member.call(path)
        self.assertEqual(detail['form_submissions'][0]['id'],submission['id'])
        self.assertIn('step_form_submitted',[e['event_type'] for e in detail['events']])

    def test_form_version_pinned_when_form_changes(self):
        fid=self.form();pid=self.process(fid);member=self.member_user()
        old=member.call(self.root+'/process-instances','POST',{'definition_id':pid},201)
        self.admin.call(f'/api/forms/{fid}/draft','POST',{
            'fields':[{'id':'replacement','label':'Replacement','type':'text','required':True}]})
        self.admin.call(f'/api/forms/{fid}/publish','POST',{'expected_version':1})
        form=member.call(self.root+f"/process-instances/{old['id']}/form")
        self.assertEqual(form['version'],1)
        self.assertEqual(form['fields'][0]['id'],'severity')
        sub=member.call(self.root+f"/process-instances/{old['id']}/form-submissions",'POST',
                        {'answers':{'severity':'low'},'idempotency_key':'pinned'},201)
        self.assertEqual(sub['form_version'],1)
        self.assertEqual(sub['integration'], 'deferred_version_mismatch')
        self.assertIn('form_integration_deferred', [e['event_type'] for e in member.call(
            self.root+f"/process-instances/{old['id']}")['events']])
        rec=self.admin.call(self.root+f'/process-definitions/{pid}','PATCH',{'expected_revision':1,'steps':[
            {'key':'request','title':'New request','type':'form','form_id':fid,'field_map':{'severity':'replacement'}},
            {'key':'execute','title':'Execute','type':'task'}]})
        self.admin.call(self.root+f'/process-definitions/{pid}/publish','POST',{'expected_revision':rec['draft_revision']})
        newer=member.call(self.root+'/process-instances','POST',{'definition_id':pid},201)
        self.assertEqual(member.call(self.root+f"/process-instances/{newer['id']}/form")['version'],2)

    def test_invalid_references_block_publish_and_delete(self):
        fid=self.form();pid=self.process(fid)
        self.admin.call(self.root+f'/forms/{fid}','DELETE',expected=409)
        revision=self.admin.call(self.root+f'/process-definitions/{pid}','PATCH',{
            'expected_revision':1,'steps':[{'key':'request','title':'Bad','type':'form','form_id':fid,
                    'field_map':{'severity':'does_not_exist'}}]},400)
        self.assertIn('error',revision)
        bad=self.admin.call(self.root+'/process-definitions','POST',{'name':'Missing','steps':[
            {'key':'request','title':'Request','type':'form','form_id':999999}]},400)
        self.assertIn('error',bad)
        impact=self.admin.call(self.root+f'/process-definitions/{pid}/impact')
        self.assertTrue(impact['valid'])

    def test_member_isolation_and_standalone_submission_does_not_unlock_step(self):
        fid=self.form();pid=self.process(fid);member=self.member_user()
        run=member.call(self.root+'/process-instances','POST',{'definition_id':pid},201)
        path=self.root+f"/process-instances/{run['id']}"
        member.call(self.root+f'/forms/{fid}/submissions','POST',{'answers':{'severity':'high'}},201)
        member.call(path+'/advance','POST',{'expected_step_key':'request','decision':'complete','idempotency_key':'standalone'},409)
        outsider=Client(self.host);outsider.register()
        outsider.call(path+'/form',expected=404)
        outsider.call(path+'/form-submissions','POST',{'answers':{'severity':'high'},'idempotency_key':'illegal'},404)
        viewer=Client(self.host);_,email=viewer.register()
        self.admin.call(self.root+'/members','POST',{'email':email,'role':'viewer'},201)
        viewer.call(path+'/form-submissions','POST',{'answers':{'severity':'high'},'idempotency_key':'viewer'},403)
        member.call(path+'/form-submissions','POST',{'answers':{'severity':'high'},'idempotency_key':'valid'},201)
        viewer.call(path+'/advance','POST',{'expected_step_key':'request','decision':'complete','idempotency_key':'viewer'},403)


    def test_form_submission_retry_after_step_advances(self):
        fid=self.form();pid=self.process(fid);member=self.member_user()
        run=member.call(self.root+'/process-instances','POST',{'definition_id':pid},201)
        path=self.root+f"/process-instances/{run['id']}"
        payload={'answers':{'severity':'low'},'idempotency_key':'retry-after-step'}
        first=member.call(path+'/form-submissions','POST',payload,201)
        member.call(path+'/advance','POST',{'expected_step_key':'request','decision':'complete','idempotency_key':'finish-request'})
        second=member.call(path+'/form-submissions','POST',payload)
        self.assertEqual(second['id'],first['id'])
        self.assertEqual(len(member.call(path)['form_submissions']),1)

    def test_pinned_file_upload_survives_form_republication(self):
        import base64
        fid=self.admin.call(self.root+'/forms','POST',{'name':'Evidence','status':'published','fields':[
            {'id':'finding','label':'Finding','type':'text','required':True},
            {'id':'attachment','label':'Evidence','type':'file','required':True}]},201)['id']
        obj=self.admin.call(self.root+'/process-definitions','POST',{'name':'Inspection','steps':[
            {'key':'inspect','title':'Inspect','type':'form','form_id':fid}]},201)
        self.admin.call(self.root+f"/process-definitions/{obj['id']}/publish",'POST',
                        {'expected_revision':obj['draft_revision']})
        member=self.member_user()
        run=member.call(self.root+'/process-instances','POST',{'definition_id':obj['id']},201)
        self.admin.call(f'/api/forms/{fid}/draft','POST',{'fields':[
            {'id':'new_finding','label':'New Finding','type':'text','required':True}]})
        self.admin.call(f'/api/forms/{fid}/publish','POST',{'expected_version':1})
        path=self.root+f"/process-instances/{run['id']}"
        upload=member.call(path+'/form-upload','POST',{'field_id':'attachment','filename':'proof.png',
            'content_type':'image/png','data_base64':base64.b64encode(b'\x89PNG\r\n\x1a\nsynthetic').decode()},201)
        result=member.call(path+'/form-submissions','POST',{'answers':{
            'finding':'passes','attachment':upload['id']},'idempotency_key':'pinned-evidence'},201)
        self.assertEqual(result['form_version'],1)
        self.assertEqual(member.call(path+'/advance','POST',{'expected_step_key':'inspect',
           'decision':'complete','idempotency_key':'evidence-complete'})['status'],'completed')
        self.assertEqual(member.call(path)['form_submissions'][0]['id'],result['id'])


    def test_end_to_end_request_approve_execute_verify_with_form(self):
        fid=self.form();pid=self.process(fid);member=self.member_user()
        run=member.call(self.root+'/process-instances','POST',{'definition_id':pid},201)
        path=self.root+f"/process-instances/{run['id']}"
        member.call(path+'/form-submissions','POST',{'answers':{'severity':'high'},'idempotency_key':'e2e-intake'},201)
        member.call(path+'/advance','POST',{'expected_step_key':'request','decision':'complete','idempotency_key':'e2e-request'})
        member.call(path+'/advance','POST',{'expected_step_key':'approval','decision':'approve','idempotency_key':'e2e-self'},403)
        self.admin.call(path+'/advance','POST',{'expected_step_key':'approval','decision':'approve','idempotency_key':'e2e-approve'})
        last=member.call(path+'/advance','POST',{'expected_step_key':'execute','decision':'complete','idempotency_key':'e2e-finish'})
        self.assertEqual(last['status'],'completed')
        details=self.admin.call(path)
        self.assertEqual([x['step_key'] for x in details['step_instances']],['request','approval','execute'])
        self.assertEqual(len(details['task_links']),3)
        self.assertEqual(len(details['form_submissions']),1)
        self.assertIn('instance_completed',[x['event_type'] for x in details['events']])

    def test_cross_workspace_form_reference_is_blocked(self):
        other=self.member_user();other_workspace,_=other.register()
        other_form=other.call(f'/api/w/{other_workspace}/forms','POST',{
            'name':'Private form','status':'published',
            'fields':[{'id':'note','label':'Note','type':'text','required':True}]},201)['id']
        other_id=self.admin.call(self.root+'/process-definitions','POST',{'name':'Unsafe',
           'steps':[{'key':'request','title':'Request','type':'form','form_id':other_form}]},400)
        self.assertIn('error',other_id)

if __name__=='__main__':unittest.main()
