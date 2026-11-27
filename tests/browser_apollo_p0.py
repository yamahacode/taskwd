#!/usr/bin/env python3
"""P0 Apollo acceptance: isolated SQLite, real Python/Vite/Chromium, no external services."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from browser_apollo_frontend_m1 import ROOT, WEB, OUT, ready, stop

def run():
    from playwright.sync_api import sync_playwright, expect
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="taskafdy-apollo-p0-") as directory:
        env={**os.environ,"TASKAFDY_DB":str(Path(directory)/"p0.sqlite3"),"PYTHONDONTWRITEBYTECODE":"1",
             "TASKAFDY_INTEGRATION_ALLOWED_HOSTS":"example.com"}
        backend=subprocess.Popen([sys.executable,"server.py","--port","8000"],cwd=ROOT,env=env,
                                 stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        vite=None
        try:
            ready("http://127.0.0.1:8000/api/health",backend)
            vite=subprocess.Popen(["npm","run","dev","--","--host","127.0.0.1","--port","5173"],
                                  cwd=WEB,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            ready("http://127.0.0.1:5173/",vite)
            with sync_playwright() as play:
                browser=play.chromium.launch(headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
                try:
                    page=browser.new_page(viewport={"width":1280,"height":900})
                    errors=[]
                    page.on("pageerror",lambda error:errors.append(str(error)))
                    base="http://127.0.0.1:5173"
                    page.goto(base,wait_until="networkidle")
                    page.get_by_role("button",name="New here? Create an account").click()
                    page.get_by_label("Full name").fill("P0 Owner")
                    page.get_by_label("Email").fill("p0-owner@example.test")
                    page.get_by_label("Password").fill("P0IsolatedPassword123")
                    page.get_by_role("button",name="Create account").click()
                    expect(page.get_by_role("heading",name="Overview")).to_be_visible(timeout=12000)
                    session=page.request.get(base+"/api/me").json()
                    wid=session["workspaces"][0]["id"]
                    headers={"X-CSRF-Token":session["csrf"]}
                    assert "clients" not in page.locator('[aria-label="Main navigation"]').inner_text().lower()
                    assert "invoices" not in page.locator('[aria-label="Main navigation"]').inner_text().lower()

                    page.get_by_role("button",name="New task").click()
                    page.get_by_label("Task title").fill("P0 operational event")
                    page.get_by_role("button",name="Create task",exact=True).click()
                    expect(page.get_by_text("Task created and assigned to you.")).to_be_visible(timeout=12000)
                    # Cross-frontend smoke: a task created in Apollo must be readable in
                    # the retained legacy frontend using the same isolated test backend.
                    legacy_ctx=browser.new_context(viewport={"width":1280,"height":900})
                    try:
                        legacy_ctx.add_cookies(page.context.cookies())
                        legacy=legacy_ctx.new_page()
                        legacy.goto("http://127.0.0.1:8000/",wait_until="networkidle")
                        legacy.locator('[data-nav="tasks"]').first.click()
                        expect(legacy.get_by_text("P0 operational event",exact=False).first).to_be_visible()
                    finally:
                        legacy_ctx.close()

                    page.get_by_role("button",name="Insights").click()
                    surface=page.locator('[data-surface="insights"]')
                    expect(surface).to_be_visible()
                    expect(surface.get_by_text("Total tasks")).to_be_visible()
                    expect(surface.get_by_text("Task distribution")).to_be_visible()
                    page.screenshot(path=str(OUT/"p0_insights.png"),full_page=True)
                    page.get_by_role("button",name="Activity",exact=True).click()
                    activity=page.locator('[data-surface="activity"]')
                    expect(activity).to_be_visible()
                    expect(activity.get_by_text("created task",exact=False).first).to_be_visible(timeout=12000)
                    activity.get_by_label("Search activity").fill("unlikely-no-match-000")
                    expect(activity.get_by_text("No matching activity events.")).to_be_visible()
                    activity.get_by_label("Search activity").fill("P0 operational event")
                    expect(activity.get_by_text("P0 operational event")).to_be_visible()
                    page.screenshot(path=str(OUT/"p0_activity.png"),full_page=True)

                    # M5 scoped responsive coverage for the newly migrated operator surfaces.
                    for view_name,surface in (
                        ("Custom Pages","custom-pages"),
                        ("Settings","workspace-settings"),
                        ("Help & Documentation","help-documentation"),
                    ):
                        for width in (320,390,768,1280):
                            page.set_viewport_size({"width":width,"height":850})
                            if width<768:
                                page.get_by_role("button",name="Open navigation").click()
                                page.locator(".wind-sidebar.open").get_by_role(
                                    "button",name=view_name,exact=True).click()
                            else:
                                page.get_by_role("button",name=view_name,exact=True).click()
                            expect(page.locator(f'[data-surface="{surface}"]')).to_be_visible()
                            measured=page.evaluate("""() => ({
                                viewport:window.innerWidth,
                                scroll:document.documentElement.scrollWidth
                            })""")
                            assert measured["scroll"]<=width+4,(view_name,width,measured)
                    page.set_viewport_size({"width":1280,"height":900})
                    page.get_by_role("button",name="Administration").click()
                    page.get_by_role("tab",name="Data Setup").click()
                    dataset=page.locator('[data-surface="admin-data-setup"]')
                    expect(dataset).to_be_visible()
                    dataset.get_by_role("button",name="New collection").click()
                    dataset.get_by_label("Name",exact=True).fill("P0 Checks")
                    dataset.get_by_label("Slug",exact=True).fill("p0_checks")
                    dataset.get_by_label("Field key").fill("title")
                    dataset.get_by_label("Field label").fill("Title")
                    dataset.get_by_role("button",name="Save collection").click()
                    expect(page.get_by_text("Collection saved.")).to_be_visible(timeout=12000)
                    expect(dataset.get_by_text("P0 Checks",exact=True)).to_be_visible()
                    dataset.get_by_role("button",name="View").first.click()
                    dataset.get_by_role("button",name="New record").click()
                    dataset.get_by_label("Title",exact=True).fill("Checked")
                    dataset.get_by_role("button",name="Save record").click()
                    expect(page.get_by_text("Collection record saved.")).to_be_visible()
                    expect(dataset.get_by_text("Record #",exact=False).first).to_be_visible()
                    dataset.get_by_role("button",name="Edit schema").click()
                    expect(dataset.get_by_role("heading",name="Edit collection")).to_be_visible()
                    dataset.get_by_role("button",name="Cancel").click()
                    dataset.get_by_role("button",name="Save settings (owner only)").click()
                    expect(page.get_by_text("Data governance settings saved.")).to_be_visible()
                    typed_response=page.request.post(base+f"/api/w/{wid}/data-setup",
                        headers={**headers,"Content-Type":"application/json"},data=json.dumps({"name":"P0 Typed","slug":"p0_typed","fields":[
                         {"key":"approved","label":"Approved","type":"boolean","required":True},
                         {"key":"cost","label":"Cost","type":"number","required":True}]}))
                    assert typed_response.status==201,typed_response.text()
                    typed_id=typed_response.json()["id"]
                    dataset.get_by_role("button",name="Refresh").click()
                    typed_row=dataset.locator(".wind-register-row").filter(has_text="P0 Typed")
                    expect(typed_row).to_be_visible()
                    typed_row.get_by_role("button",name="View").click()
                    dataset.get_by_role("button",name="New record").click()
                    dataset.get_by_label("Cost").fill("12.5")
                    dataset.get_by_role("button",name="Save record").click()
                    expect(page.get_by_text("Collection record saved.")).to_be_visible()
                    typed_records=page.request.get(base+f"/api/w/{wid}/data-setup/{typed_id}/records").json()
                    assert typed_records[0]["values"]=={"approved":False,"cost":12.5},typed_records
                    dataset.get_by_role("button",name="New custom page").click()
                    expect(dataset.locator('[data-surface="admin-page-builder"]')).to_be_visible()
                    dataset.get_by_label("Page name").fill("P0 Page")
                    dataset.get_by_label("Page slug").fill("p0_page")
                    dataset.get_by_label("Field key").fill("title")
                    dataset.get_by_label("Field label").fill("Title")
                    dataset.get_by_role("button",name="Create page").click()
                    expect(page.get_by_text("Dynamic page created.")).to_be_visible(timeout=12000)
                    expect(dataset.locator('[data-surface="admin-dynamic-pages"]').get_by_text("P0 Page")).to_be_visible()
                    created_pages=page.request.get(base+f"/api/w/{wid}/data-builder").json()["pages"]
                    created_page=next(item for item in created_pages if item["name"]=="P0 Page")
                    assert set(created_page["read_roles"])=={"owner","admin"},created_page
                    assert set(created_page["write_roles"])=={"owner","admin"},created_page
                    dataset.get_by_role("button",name="Configure access").click()
                    expect(dataset.get_by_role("heading",name="Page access")).to_be_visible()
                    dataset.get_by_role("button",name="Save page access").click()
                    expect(page.get_by_text("Page access updated.")).to_be_visible()
                    # Apollo operator parity: custom page records plus Settings and Help.
                    page.get_by_role("button",name="Custom Pages").click()
                    pages_view=page.locator('[data-surface="custom-pages"]')
                    expect(pages_view.get_by_role("heading",name="Custom Pages")).to_be_visible()
                    page_choice=pages_view.get_by_role("button",name="P0 Page")
                    expect(page_choice).to_have_attribute("aria-pressed","false")
                    page_choice.focus()
                    page.keyboard.press("Enter")
                    expect(page_choice).to_have_attribute("aria-pressed","true")
                    expect(page_choice).to_be_focused()
                    pages_view.get_by_role("button",name="New record").click()
                    pages_view.get_by_label("Title").fill("Operator entry")
                    pages_view.get_by_role("button",name="Save record").click()
                    expect(page.get_by_text("Page record saved.")).to_be_visible()
                    saved_rows=page.request.get(base+f"/api/w/{wid}/pages/{created_page['id']}/records").json()
                    assert saved_rows[0]["values"]["title"]=="Operator entry",saved_rows
                    expect(pages_view.get_by_role(
                        "button",name=f"Edit record #{saved_rows[0]['id']}")).to_be_visible()
                    # P2 relation parity: custom-page field targets an ordinary Data Setup collection.
                    parent=page.request.post(base+f"/api/w/{wid}/data-builder",
                        headers=headers,data={"kind":"page","name":"P2 Linked Entries","slug":"p2_linked_entries",
                            "fields":[{"key":"label","label":"Label","type":"text","required":True},
                                      {"key":"source","label":"Source collection record","type":"relation",
                                       "required":True,"target_collection_id":next(
                                           item["id"] for item in page.request.get(
                                               base+f"/api/w/{wid}/data-setup").json()["collections"]
                                           if item["name"]=="P0 Checks")}]})
                    assert parent.status==201,parent.text()
                    linked_page=parent.json()
                    pages_view.get_by_role("button",name="Refresh pages").click()
                    pages_view.get_by_role("button",name="P2 Linked Entries").click()
                    pages_view.get_by_role("button",name="New record").click()
                    pages_view.get_by_label("Label",exact=True).fill("Linked operator entry")
                    relation=pages_view.get_by_label("Source collection record")
                    expect(relation.locator("option")).to_have_count(2)
                    relation.select_option(index=1,timeout=12000)
                    with page.expect_response(lambda response:
                        response.url.endswith(f"/api/w/{wid}/pages/{linked_page['id']}/records")
                        and response.request.method=="POST") as saved_response:
                        pages_view.get_by_role("button",name="Save record").click()
                    assert saved_response.value.status==201,saved_response.value.text()
                    expect(pages_view.get_by_text("Linked operator entry",exact=False)).to_be_visible()
                    linked_rows=page.request.get(base+f"/api/w/{wid}/pages/{linked_page['id']}/records").json()
                    assert linked_rows[0]["values"]["label"]=="Linked operator entry",linked_rows
                    assert isinstance(linked_rows[0]["values"]["source"],int),linked_rows
                    # P2 role journey: private by default, member write, viewer read-only.
                    member_ctx=browser.new_context(viewport={"width":1280,"height":900})
                    try:
                        member_page=member_ctx.new_page()
                        member_page.goto(base,wait_until="networkidle")
                        member_page.get_by_role("button",name="New here? Create an account").click()
                        member_page.get_by_label("Full name").fill("P2 Page Member")
                        member_page.get_by_label("Email").fill("p2-page-member@example.test")
                        member_page.get_by_label("Password").fill("P2PageMemberPassword123")
                        member_page.get_by_role("button",name="Create account").click()
                        expect(member_page.get_by_role("heading",name="Overview")).to_be_visible(timeout=12000)
                        member_session=member_page.request.get(base+"/api/me").json()
                        member_id=member_session["user"]["id"]
                        # A signed-in user must not read another workspace's tasks
                        # or Custom Pages before membership is explicitly granted.
                        outsider_tasks=member_page.request.get(base+f"/api/w/{wid}/tasks")
                        outsider_pages=member_page.request.get(base+f"/api/w/{wid}/pages")
                        assert outsider_tasks.status==404,outsider_tasks.text()
                        assert outsider_pages.status==404,outsider_pages.text()
                        outsider_write=member_page.request.post(
                            base+f"/api/w/{wid}/pages/{created_page['id']}/records",
                            headers={"X-CSRF-Token":member_session["csrf"]},
                            data={"values":{"title":"Cross-workspace write must fail"}})
                        assert outsider_write.status==404,outsider_write.text()
                        added=page.request.post(base+f"/api/w/{wid}/members",headers=headers,
                            data={"email":"p2-page-member@example.test","role":"member"})
                        assert added.status==201,added.text()
                        member_page.reload(wait_until="networkidle")
                        member_page.locator(".workspace-switch select").select_option(label="P0 Owner's Workspace")
                        member_page.get_by_role("button",name="Custom Pages").click()
                        member_view=member_page.locator('[data-surface="custom-pages"]')
                        expect(member_view.get_by_text("No custom pages are available to your role.")).to_be_visible()
                        private=member_page.request.get(base+f"/api/w/{wid}/pages/{created_page['id']}/records")
                        assert private.status==404,private.text()

                        published=page.request.patch(base+f"/api/w/{wid}/pages/{created_page['id']}",
                            headers=headers,data={"read_roles":["member","viewer"],"write_roles":["member"]})
                        assert published.ok,published.text()
                        member_view.get_by_role("button",name="Refresh pages").click()
                        member_view.get_by_role("button",name="P0 Page").click()
                        expect(member_view.get_by_text("Operator entry",exact=False)).to_be_visible()
                        member_view.get_by_role("button",name="New record").click()
                        member_view.get_by_label("Title").fill("Created by member")
                        member_view.get_by_role("button",name="Save record").click()
                        expect(member_page.get_by_text("Page record saved.")).to_be_visible()
                        member_record=member_page.request.get(
                            base+f"/api/w/{wid}/pages/{created_page['id']}/records").json()
                        assert any(r["values"]["title"]=="Created by member" for r in member_record)

                        # Four-role acceptance: administrator can enter governance and edit scoped records.
                        promoted=page.request.patch(base+f"/api/w/{wid}/members/{member_id}",
                            headers=headers,data={"role":"admin"})
                        assert promoted.ok,promoted.text()
                        member_page.reload(wait_until="networkidle")
                        member_page.locator(".workspace-switch select").select_option(label="P0 Owner's Workspace")
                        member_page.get_by_role("button",name="Administration").click()
                        expect(member_page.locator('[data-surface="admin-configure"]')).to_be_visible()
                        member_page.get_by_role("button",name="Custom Pages").click()
                        admin_view=member_page.locator('[data-surface="custom-pages"]')
                        admin_view.get_by_role("button",name="P0 Page").click()
                        expect(admin_view.get_by_role("button",name="New record")).to_be_visible()
                        expect(admin_view.get_by_text("Created by member",exact=False)).to_be_visible()
                        role_changed=page.request.patch(base+f"/api/w/{wid}/members/{member_id}",
                            headers=headers,data={"role":"viewer"})
                        assert role_changed.ok,role_changed.text()
                        member_page.reload(wait_until="networkidle")
                        member_page.locator(".workspace-switch select").select_option(label="P0 Owner's Workspace")
                        member_page.get_by_role("button",name="Custom Pages").click()
                        viewer_view=member_page.locator('[data-surface="custom-pages"]')
                        viewer_view.get_by_role("button",name="P0 Page").click()
                        expect(viewer_view.get_by_text("Created by member",exact=False)).to_be_visible()
                        assert viewer_view.get_by_role("button",name="New record").count()==0
                        assert viewer_view.get_by_role("button",name="Edit",exact=True).count()==0
                        viewer_csrf=member_page.request.get(base+"/api/me").json()["csrf"]
                        denied=member_page.request.post(base+f"/api/w/{wid}/pages/{created_page['id']}/records",
                            headers={"X-CSRF-Token":viewer_csrf},
                            data={"values":{"title":"Viewer must not write"}})
                        assert denied.status==403,denied.text()
                    finally:
                        member_ctx.close()
                    page.get_by_role("button",name="Settings",exact=True).click()
                    expect(page.locator('[data-surface="workspace-settings"]')).to_be_visible()
                    export_link=page.locator('[data-surface="workspace-settings"]').get_by_role(
                        "link",name="Export workspace (JSON)")
                    expect(export_link).to_have_attribute("href",f"/api/w/{wid}/export")
                    expect(export_link).to_have_attribute("download","")
                    settings=page.locator('[data-surface="workspace-settings"]')
                    settings.get_by_label("Workspace name").fill("P2 Secondary")
                    settings.get_by_role("button",name="Create workspace").click()
                    expect(page.locator(".workspace-switch select").locator("option").filter(
                        has_text="P2 Secondary")).to_have_count(1)
                    # SEC-03: the second workspace must not display the first workspace's
                    # member register or retain an old administrator data surface.
                    page.get_by_role("button",name="Administration").click()
                    page.get_by_role("tab",name="Team and access").click()
                    expect(page.get_by_text("P2 Page Member",exact=True)).to_have_count(0)
                    page.locator(".workspace-switch select").select_option(label="P0 Owner's Workspace")
                    expect(page.get_by_role("heading",name="Overview")).to_be_visible()
                    page.get_by_role("button",name="Administration").click()
                    page.get_by_role("tab",name="Team and access").click()
                    expect(page.get_by_text("P2 Page Member",exact=True)).to_be_visible()
                    page.get_by_role("button",name="Help & Documentation").click()
                    expect(page.locator('[data-surface="help-documentation"]')).to_be_visible()
                    help_view=page.locator('[data-surface="help-documentation"]')
                    expect(help_view.get_by_text("python manage.py backup --output",exact=False)).to_be_visible()
                    expect(help_view.get_by_text("python manage.py restore --input",exact=False)).to_be_visible()
                    expect(help_view.get_by_text("Microsoft 365",exact=False)).to_be_visible()
                    page.get_by_role("button",name="Administration").click()
                    page.get_by_role("tab",name="Data Setup").click()
                    dataset=page.locator('[data-surface="admin-data-setup"]')
                    page.screenshot(path=str(OUT/"p0_data_setup.png"),full_page=True)
                    page.once("dialog",lambda dialog:dialog.accept())
                    dataset.locator(".wind-register-row").filter(has_text="P0 Checks").get_by_role("button",name="Archive").click()
                    expect(page.get_by_text("Collection archived.")).to_be_visible(timeout=12000)
                    expect(dataset.get_by_text("Archived",exact=False).first).to_be_visible()

                    page.get_by_role("tab",name="Integrations").click()
                    integration=page.locator('[data-surface="admin-integrations"]')
                    expect(integration).to_be_visible()
                    expect(integration.get_by_role("heading",name="Incoming webhooks",exact=True)).to_be_visible()
                    expect(integration.get_by_role("heading",name="SharePoint and Excel connections",exact=True)).to_be_visible()
                    expect(integration.get_by_role("heading",name="Governance events",exact=True)).to_be_visible()
                    controls=page.locator('[data-surface="integration-controls"]')
                    expect(controls).to_be_visible()
                    controls.get_by_label("Destination name").fill("P0 Safe Sink")
                    controls.get_by_label("HTTPS endpoint").fill("https://example.com/ingest")
                    controls.get_by_role("group",name="Outgoing payload fields").get_by_label("title").check()
                    controls.get_by_role("button",name="Create outgoing destination").click()
                    expect(controls.get_by_text("Outgoing destination created.",exact=False)).to_be_visible(timeout=12000)
                    outgoing_hooks=page.request.get(base+f"/api/w/{wid}/outgoing-hooks").json()
                    assert len(outgoing_hooks)==1
                    assert "title" in json.loads(outgoing_hooks[0]["fields_json"])
                    controls.get_by_label("Source name").fill("P0 JSON Source")
                    controls.get_by_label("Public HTTPS URL").fill("https://example.com/data")
                    controls.get_by_label("Destination collection").select_option(label="P0 Page")
                    controls.get_by_label("Source unique key").fill("source_id")
                    controls.get_by_label("JSON list path (optional)").fill("data.items")
                    controls.get_by_label("Field mapping JSON").fill('{"title":"external_title"}')
                    controls.get_by_role("button",name="Create import source").click()
                    expect(controls.get_by_text("Import source configured.",exact=False)).to_be_visible()
                    assert page.request.get(base+f"/api/w/{wid}/integration-sources").json()[0]["json_path"]=="data.items"
                    m365=page.locator('[data-surface="m365-controls"]')
                    expect(m365).to_be_visible()
                    m365.get_by_label("Mapping type").select_option("mirrors")
                    m365.get_by_role("combobox",name="Destination resource",exact=True).select_option(label="P0 Page")
                    m365.get_by_label("SharePoint site ID").fill("p0-site")
                    m365.get_by_label("SharePoint list ID").fill("p0-list")
                    m365.get_by_label("Column mappings JSON").fill('[{"source":"title","target":"Title"}]')
                    m365.get_by_role("button",name="Create Microsoft 365 mapping").click()
                    expect(m365.get_by_text("Microsoft 365 mapping created.",exact=False)).to_be_visible(timeout=12000)
                    assert len(page.request.get(base+f"/api/w/{wid}/sharepoint/mirrors").json()["mirrors"])==1
                    page.screenshot(path=str(OUT/"p0_integrations.png"),full_page=True)
                    for width in (320,390,768,1280):
                        page.set_viewport_size({"width":width,"height":850})
                        overflow=page.evaluate("""() => ({
                          viewport:innerWidth,scroll:document.documentElement.scrollWidth,
                          offenders:[...document.querySelectorAll('body *')].filter(el=>{
                           const b=el.getBoundingClientRect();
                           return b.right>innerWidth+4 && b.width>1 && getComputedStyle(el).position!=='fixed';
                          }).slice(0,20).map(el=>({tag:el.tagName,cls:String(el.className).slice(0,100),
                           width:Math.round(el.getBoundingClientRect().width),right:Math.round(el.getBoundingClientRect().right),
                           text:(el.textContent||'').slice(0,45)}))
                         })""")
                        if overflow["scroll"]>width+4:
                            print(json.dumps({"responsive_overflow":overflow},indent=2),flush=True)
                            page.screenshot(path=str(OUT/f"p0_overflow_{width}.png"),full_page=True)
                        assert overflow["scroll"]<=width+4,(width,overflow)
                    # Reproducible baseline only: Vite dev-browser timings are not production SLAs.
                    import gzip
                    assets=[]
                    dist=WEB/"dist"
                    if dist.is_dir():
                        for asset in sorted(dist.rglob("*")):
                            if asset.is_file() and asset.suffix in (".js",".css",".html"):
                                body=asset.read_bytes()
                                assets.append({"path":str(asset.relative_to(dist)),
                                    "raw_bytes":len(body),"gzip_bytes":len(gzip.compress(body,mtime=0))})
                    browser_timing=page.evaluate("""() => {
                        const nav=performance.getEntriesByType('navigation')[0];
                        return {
                            navigation_duration_ms: nav ? Math.round(nav.duration) : null,
                            dom_content_loaded_ms: nav ? Math.round(nav.domContentLoadedEventEnd) : null,
                            viewport_width:window.innerWidth
                        };
                    }""")
                    (OUT/"m5_performance_baseline.json").write_text(json.dumps({
                        "source":"isolated synthetic CI browser + Vite built assets",
                        "production_performance_certified":False,
                        "browser_timing":browser_timing,
                        "assets":assets,
                        "total_bundle_raw_bytes":sum(a["raw_bytes"] for a in assets),
                        "total_bundle_gzip_bytes":sum(a["gzip_bytes"] for a in assets),
                        "note":"Resource budgets and real device timing need an independently approved baseline."
                    },indent=2))
                    assert not errors,errors
                    (OUT/"result_p0.json").write_text(json.dumps({"status":"PASS","scope":"M2 reporting, M3 data, M4 admin overview",
                        "viewports":[320,390,768,1280],"isolated_sqlite":True},indent=2))
                finally: browser.close()
        finally:
            if vite is not None:stop(vite)
            stop(backend)

if __name__=="__main__":run()
