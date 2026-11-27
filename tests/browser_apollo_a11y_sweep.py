#!/usr/bin/env python3
"""Apollo cross-screen responsive + automated accessibility sweep.

Isolated synthetic SQLite, real Python backend, real Vite UI, Chromium.
Automated checks only: this does NOT replace human accessibility assessment.
Checks every navigable screen and every Administration tab at 320/390/768/1280:
  * no horizontal page overflow
  * every visible button/link/input/select/textarea has an accessible name
  * keyboard Tab reaches an element with a visible focus indicator
  * New task dialog: aria-modal, autofocus inside, Escape closes, focus returns
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from browser_apollo_frontend_m1 import ROOT, WEB, OUT, ready, stop

WIDTHS = (320, 390, 768, 1280)

NAME_JS = """() => {
  const bad = [];
  const visible = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const nameOf = el => {
    const aria = (el.getAttribute('aria-label') || '').trim(); if (aria) return aria;
    const lb = el.getAttribute('aria-labelledby');
    if (lb) { const t = lb.split(/\\s+/).map(i => (document.getElementById(i)||{}).textContent||'').join(' ').trim(); if (t) return t; }
    if (el.labels && el.labels.length) { const t = [...el.labels].map(l => l.textContent).join(' ').trim(); if (t) return t; }
    if ((el.getAttribute('title') || '').trim()) return el.getAttribute('title').trim();
    if (el.tagName === 'INPUT' && ['button','submit'].includes(el.type) && el.value) return el.value;
    if (el.matches('button, a[href], [role=button], [role=tab]')) return (el.textContent || '').trim();
    return '';
  };
  document.querySelectorAll('button, a[href], input:not([type=hidden]), select, textarea, [role=tab], [role=button]').forEach(el => {
    if (!visible(el)) return;
    if (!nameOf(el)) bad.push(el.tagName.toLowerCase() + '.' + String(el.className).slice(0, 60) + '[' + (el.getAttribute('type') || '') + ']');
  });
  return bad.slice(0, 15);
}"""

OVERFLOW_JS = """() => ({
  viewport: innerWidth, scroll: document.documentElement.scrollWidth,
  offenders: [...document.querySelectorAll('body *')].filter(el => {
    const b = el.getBoundingClientRect();
    return b.right > innerWidth + 4 && b.width > 1 && getComputedStyle(el).position !== 'fixed';
  }).slice(0, 8).map(el => el.tagName + '.' + String(el.className).slice(0, 60))
})"""

FOCUS_JS = """() => {
  const el = document.activeElement;
  if (!el || el === document.body) return {ok: false, reason: 'no focus'};
  const s = getComputedStyle(el);
  const outline = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0;
  const shadow = s.boxShadow && s.boxShadow !== 'none';
  return {ok: outline || shadow, tag: el.tagName, cls: String(el.className).slice(0, 50), outline: s.outlineStyle + ' ' + s.outlineWidth, shadow: !!shadow};
}"""


CONTRAST_JS = """() => {
  const parse = c => c.match(/[\\d.]+/g).map(Number);
  const lum = ([r,g,b]) => { const f = v => { v/=255; return v<=0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055,2.4); }; return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b); };
  const bgOf = el => { while (el) { const c = parse(getComputedStyle(el).backgroundColor); if (c.length<4 || c[3] > 0.9) { if (c.length<4||c[3]>0) return c.slice(0,3); } el = el.parentElement; } return [255,255,255]; };
  let worst = 21;
  document.querySelectorAll('.wind-main h1,.wind-main h2,.wind-main p,.wind-main dd,.wind-main dt').forEach(el => {
    const r = el.getBoundingClientRect(); if (!r.width || !(el.textContent||'').trim()) return;
    const a = lum(parse(getComputedStyle(el).color).slice(0,3)), b = lum(bgOf(el));
    const ratio = (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05); if (ratio < worst) worst = ratio;
  });
  return Math.round(worst*100)/100;
}"""


def run():
    from playwright.sync_api import sync_playwright, expect
    OUT.mkdir(parents=True, exist_ok=True)
    findings = []
    with tempfile.TemporaryDirectory(prefix="taskafdy-apollo-a11y-") as directory:
        env = {**os.environ, "TASKAFDY_DB": str(Path(directory) / "a11y.sqlite3"), "PYTHONDONTWRITEBYTECODE": "1"}
        backend = subprocess.Popen([sys.executable, "server.py", "--port", "8000"], cwd=ROOT, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        vite = None
        try:
            ready("http://127.0.0.1:8000/api/health", backend)
            vite = subprocess.Popen(["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"],
                                    cwd=WEB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            ready("http://127.0.0.1:5173/", vite)
            with sync_playwright() as play:
                browser = play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
                try:
                    page = browser.new_page(viewport={"width": 1280, "height": 900})
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    base = "http://127.0.0.1:5173"
                    page.goto(base, wait_until="networkidle")
                    page.get_by_role("button", name="New here? Create an account").click()
                    page.get_by_label("Full name").fill("A11y Owner")
                    page.get_by_label("Email").fill("a11y-owner@example.test")
                    page.get_by_label("Password").fill("A11yIsolatedPassword123")
                    page.get_by_role("button", name="Create account").click()
                    expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=12000)

                    screens = [n for n in page.locator(".wind-nav-item").all_inner_texts()]
                    assert len(screens) >= 14, screens
                    tabs = ["Process Studio", "Form governance", "Workflow configuration",
                            "Team and access", "Data Setup", "Integrations"]

                    def visit(width, label, admin_tab=None):
                        page.set_viewport_size({"width": width, "height": 850})
                        if width < 768:
                            page.get_by_role("button", name="Open navigation").click()
                            page.locator(".wind-sidebar.open").get_by_role("button", name=label, exact=True).click()
                        else:
                            page.get_by_role("button", name=label, exact=True).click()
                        if admin_tab:
                            page.get_by_role("tab", name=admin_tab).click()
                        # The heading is inside Suspense, so its appearance confirms the lazy module rendered.
                        expect(page.get_by_role("heading", name=label, exact=True, level=1)).to_be_visible(timeout=15000)
                        if admin_tab:
                            expect(page.get_by_role("tab", name=admin_tab)).to_have_attribute("aria-selected", "true")
                        page.wait_for_load_state("networkidle", timeout=15000)
                        expect(page.locator('[data-surface="view-load-error"]')).to_have_count(0)
                        where = f"{label}{'/' + admin_tab if admin_tab else ''}@{width}"
                        ov = page.evaluate(OVERFLOW_JS)
                        if ov["scroll"] > width + 4:
                            findings.append(("overflow", where, ov))
                        bad = page.evaluate(NAME_JS)
                        if bad:
                            findings.append(("unnamed-control", where, bad))

                    for width in WIDTHS:
                        for label in screens:
                            visit(width, label)
                        for tab in tabs:
                            visit(width, "Administration", tab)

                    # keyboard + focus visibility (desktop)
                    page.set_viewport_size({"width": 1280, "height": 900})
                    page.get_by_role("button", name="Overview", exact=True).click()
                    seen = 0
                    for _ in range(12):
                        page.keyboard.press("Tab")
                        f = page.evaluate(FOCUS_JS)
                        seen += 1
                        if not f["ok"]:
                            findings.append(("focus-not-visible", "Overview", f))
                    # dialog behaviour
                    opener = page.get_by_role("button", name="New task")
                    opener.focus()
                    page.keyboard.press("Enter")
                    dlg = page.get_by_role("dialog")
                    expect(dlg).to_be_visible()
                    if page.get_attribute('[role=dialog]', 'aria-modal') != "true":
                        findings.append(("dialog", "New task", "aria-modal missing"))
                    inside = page.evaluate("() => !!document.activeElement.closest('[role=dialog]')")
                    if not inside:
                        findings.append(("dialog", "New task", "focus not moved into dialog"))
                    # focus trap: tab many times, focus must stay inside
                    escaped = False
                    for _ in range(14):
                        page.keyboard.press("Tab")
                        if not page.evaluate("() => !!document.activeElement.closest('[role=dialog]')"):
                            escaped = True
                            break
                    if escaped:
                        findings.append(("dialog", "New task", "keyboard focus escapes modal dialog"))
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(250)
                    if page.get_by_role("dialog").count():
                        findings.append(("dialog", "New task", "Escape does not close dialog"))
                    else:
                        back = page.evaluate("() => document.activeElement && (document.activeElement.textContent||'').trim()")
                        if "New task" not in (back or ""):
                            findings.append(("dialog", "New task", f"focus not restored to opener (on: {back!r})"))
                    # Settings appearance preference: persists across reload; dark screens keep legible text.
                    page.get_by_role("button", name="Settings", exact=True).click()
                    page.get_by_role("button", name="Dark", exact=True).click()
                    assert page.evaluate("document.documentElement.classList.contains('dark')")
                    assert page.evaluate("localStorage.getItem('taskafdy_theme')") == "dark"
                    for label in ("Overview", "Settings", "Help & Documentation"):
                        page.get_by_role("button", name=label, exact=True).click()
                        page.wait_for_timeout(200)
                        ratio = page.evaluate(CONTRAST_JS)
                        if ratio < 4.5:
                            findings.append(("dark-contrast", label, ratio))
                    page.screenshot(path=str(OUT / "a11y_dark_settings.png"))
                    page.reload(wait_until="networkidle")
                    if not page.evaluate("document.documentElement.classList.contains('dark')"):
                        findings.append(("theme", "Settings", "dark preference lost on reload"))
                    page.get_by_role("button", name="Settings", exact=True).click()
                    page.get_by_role("button", name="Light", exact=True).click()
                    if page.evaluate("document.documentElement.classList.contains('dark')"):
                        findings.append(("theme", "Settings", "Light does not clear dark class"))
                    # Approved Future Light token aliases must resolve to official Apollo Core values.
                    page.get_by_role("button", name="Overview", exact=True).click()
                    token_check = page.evaluate("""() => {
                      const body = getComputedStyle(document.body);
                      const metric = document.querySelector('.wind-metric');
                      const card = metric && getComputedStyle(metric);
                      return {
                        button: body.getPropertyValue('--primary').trim(),
                        officialButton: body.getPropertyValue('--color-primary-darker').trim(),
                        muted: card?.getPropertyValue('--foreground-muted').trim(),
                        officialMuted: card?.getPropertyValue('--color-foreground-secondary').trim()
                      };
                    }""")
                    if token_check["button"] != token_check["officialButton"] or not token_check["button"]:
                        findings.append(("light-contrast", "Primary buttons", token_check))
                    if token_check["muted"] != token_check["officialMuted"] or not token_check["muted"]:
                        findings.append(("light-contrast", "Card helper text", token_check))
                    if errors:
                        findings.append(("page-errors", "all", errors[:5]))
                finally:
                    browser.close()
        finally:
            if vite:
                stop(vite)
            stop(backend)
    OUT.joinpath("a11y_sweep.json").write_text(json.dumps({"findings": findings, "widths": WIDTHS,
        "note": "automated only; human accessibility assessment pending", "database": "isolated synthetic SQLite only"},
        indent=2, default=str))
    print(json.dumps({"findings": findings}, indent=2, default=str))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(run())
