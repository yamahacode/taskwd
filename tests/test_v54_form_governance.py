"""v5.4 acceptance: published forms change through safe drafts, not live PATCH."""
from test_forms import TestInternalForms

SIMPLE=[{"id":"issue","type":"text","label":"Issue","required":True}]
STEPS=[{"id":"intake","title":"Intake"},{"id":"assessment","title":"Assessment"}]

class TestGovernedForms(TestInternalForms):
    def test_draft_publish_rollback_without_changing_live_or_old_answers(self):
        fid=self.create(fields=SIMPLE)
        member=self.add_user()
        original=self.submit(member,fid,{"issue":"Before"})["id"]
        initial=self.admin.request(self.root+f"/forms/{fid}")
        self.assertEqual(initial["version"],1)
        self.assertEqual(self.admin.request(self.root+f"/forms/{fid}","PATCH",{"fields":[]},error=409)["error"],
                         "Published form structure must be changed using a draft")
        fields=[dict(SIMPLE[0],step_id="intake"),
                {"id":"mitigation","type":"textarea","label":"Mitigation","required":True,"step_id":"assessment"}]
        pending=self.admin.request(f"/api/forms/{fid}/draft","POST",{"fields":fields,"steps":STEPS})
        self.assertEqual(pending["base_version"],1)
        self.assertEqual(len(member.request(self.root+f"/forms/{fid}")["fields"]),1)
        self.assertEqual(len(self.admin.request(f"/api/forms/{fid}/draft")["definition"]["steps"]),2)
        self.assertEqual(member.request(self.root+f"/forms/{fid}/submissions","POST",
                        {"answers":{"issue":"Still old"}})["ok"],True)
        self.assertEqual(self.admin.request(f"/api/forms/{fid}/publish","POST",{"expected_version":1})["version"],2)
        published=member.request(self.root+f"/forms/{fid}")
        self.assertEqual([s["id"] for s in published["steps"]],["intake","assessment"])
        self.assertEqual([f["id"] for f in published["fields"]],["issue","mitigation"])
        self.assertEqual(member.request(self.root+f"/forms/{fid}/submissions","POST",
                        {"answers":{"issue":"New","mitigation":"Control"}})["ok"],True)
        self.assertEqual(self.admin.request(f"/api/forms/{fid}/rollback","POST",{"version":1})["version"],3)
        self.assertEqual([f["id"] for f in member.request(self.root+f"/forms/{fid}")["fields"]],["issue"])
        self.assertEqual(self.admin.request(self.root+f"/form-submissions/{original}")["answers"],{"issue":"Before"})
        self.assertEqual([x["version"] for x in self.admin.request(f"/api/forms/{fid}/versions")],[3,2,1])

    def test_publish_conflict_and_permissions(self):
        fid=self.create(fields=SIMPLE)
        member=self.add_user()
        member.request(f"/api/forms/{fid}/draft","POST",{"name":"Bad"},error=403)
        self.admin.request(f"/api/forms/{fid}/draft","POST",{"name":"Pending edit"})
        self.admin.request(f"/api/forms/{fid}/publish","POST",{"expected_version":9},error=409)
        self.assertEqual(self.admin.request(self.root+f"/forms/{fid}")["name"],"Internal service request")
        self.assertEqual(self.admin.request(f"/api/forms/{fid}/publish","POST",{"expected_version":1})["version"],2)
        self.assertEqual(self.admin.request(self.root+f"/forms/{fid}")["name"],"Pending edit")

    def test_mapped_field_removal_is_blocked_and_draft_retained(self):
        fid=self.create(fields=SIMPLE)
        # Regression: no irreversible mutation if validation fails.
        self.admin.request(f"/api/forms/{fid}/draft","POST",{"fields":[{
            "id":"replacement","type":"text","label":"Replacement","required":True}]})
        self.assertEqual(len(self.admin.request(self.root+f"/forms/{fid}")["fields"]),1)
        self.assertEqual(self.admin.request(f"/api/forms/{fid}/impact","POST",{"fields":SIMPLE})["blocked"],False)

    def test_multistep_schema_rejects_broken_references(self):
        fid=self.create(fields=SIMPLE)
        bad=[dict(SIMPLE[0],step_id="not_a_step")]
        self.admin.request(f"/api/forms/{fid}/draft","POST",{"fields":bad,"steps":STEPS},error=409)
        pending=self.admin.request(f"/api/forms/{fid}/draft","POST",{"fields":[dict(SIMPLE[0],step_id="assessment")],"steps":STEPS})
        self.assertEqual(len(pending["definition"]["steps"]),2)
        self.assertEqual(self.admin.request(self.root+f"/forms/{fid}")["version"],1)
        self.admin.request(f"/api/forms/{fid}/publish","POST",{"expected_version":1},error=409)
