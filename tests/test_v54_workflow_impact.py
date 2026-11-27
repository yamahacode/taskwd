"""Governed activation checks: parent/child contracts and form answer consumers."""
from test_workflows import TestWorkflows
from test_forms import TestInternalForms

class TestWorkflowActivationImpact(TestWorkflows):
    def test_child_control_cannot_break_active_parent_mapping(self):
        child=self.request(f'/api/w/{self.ws}/workflows','POST',{
            **self.flow(),"enabled":True,"child_only":True,
            "custom_controls":[{"key":"destination","label":"Destination","type":"text","default":""}]})['id']
        parent=self.request(f'/api/w/{self.ws}/workflows','POST',self.flow(actions=[{
            "type":"run_workflow","workflow_id":child,"input_mapping":{"destination":"title"},"on_failure":"fail"}]))['id']
        self.assertTrue(parent)
        self.request(f'/api/workflows/{child}/draft','POST',{"custom_controls":[]})
        impact=self.request(f'/api/workflows/{child}/impact','POST',{"custom_controls":[]})
        self.assertTrue(impact['blocked'])
        self.request(f'/api/workflows/{child}/publish','POST',{"expected_version":1},fail=409)
        self.assertEqual(len(self.request(f'/api/workflows/{child}')['custom_controls']),1)

class TestFormWorkflowImpact(TestInternalForms):
    def test_active_form_answer_token_blocks_field_deletion(self):
        fid=self.create(fields=[{"id":"issue","type":"text","label":"Issue","required":True}])
        wid=self.admin.request(self.root+'/workflows','POST',{
            "name":"Route issue","trigger":"form_submitted","enabled":True,
            "conditions":[{"field":"form_id","operator":"is","value":fid}],
            "actions":[{"type":"create_task","title":"{{answer.issue}}","priority":"medium"}]})['id']
        self.assertTrue(wid)
        changes={"fields":[{"id":"other","type":"text","label":"Other","required":True}]}
        report=self.admin.request(f'/api/forms/{fid}/impact','POST',changes)
        self.assertTrue(report['blocked'])
        self.admin.request(f'/api/forms/{fid}/draft','POST',changes)
        self.admin.request(f'/api/forms/{fid}/publish','POST',{'expected_version':1},error=409)
        self.assertEqual(self.admin.request(self.root+f'/forms/{fid}')['fields'][0]['id'],'issue')

    def test_active_form_condition_blocks_field_deletion(self):
        fid=self.create(fields=[{"id":"issue","type":"text","label":"Issue","required":True}])
        flow=self.admin.request(self.root+'/workflows','POST',{
            "name":"Conditional routing","trigger":"form_submitted","enabled":True,
            "conditions":[{"field":"form_id","operator":"is","value":fid},
                          {"field":"answer:issue","operator":"is","value":"critical"}],
            "actions":[{"type":"create_task","title":"Review issue","priority":"medium"}]})['id']
        self.assertTrue(flow)
        changes={"fields":[{"id":"other","type":"text","label":"Other","required":True}]}
        report=self.admin.request(f'/api/forms/{fid}/impact','POST',changes)
        self.assertTrue(report['blocked'])
        self.assertIn('issue',' '.join(report['blockers']))
        self.admin.request(f'/api/forms/{fid}/draft','POST',changes)
        self.admin.request(f'/api/forms/{fid}/publish','POST',{'expected_version':1},error=409)

    def test_unrelated_form_workflow_does_not_block_this_form(self):
        fid=self.create(fields=[{"id":"issue","type":"text","label":"Issue","required":True}])
        otherfid=self.create(fields=[{"id":"issue","type":"text","label":"Issue","required":True}])
        self.admin.request(self.root+'/workflows','POST',{
            "name":"Other form routing","trigger":"form_submitted","enabled":True,
            "conditions":[{"field":"form_id","operator":"is","value":otherfid}],
            "actions":[{"type":"create_task","title":"{{answer.issue}}","priority":"medium"}]})
        changes={"fields":[{"id":"replacement","type":"text","label":"Replacement","required":True}]}
        report=self.admin.request(f'/api/forms/{fid}/impact','POST',changes)
        self.assertFalse(report['blocked'])
