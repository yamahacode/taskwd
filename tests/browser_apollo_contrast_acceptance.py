#!/usr/bin/env python3
"""Apollo computed-contrast, reflow, zoom and forced-colours acceptance (automated assertions only).

Isolated synthetic SQLite, real Python backend, real Vite UI, Chromium.

Measures *rendered* colours (getComputedStyle, composited over the real ancestor
backgrounds), not token declarations, in Future Light and Future Dark:

  * normal / muted / large text                        (WCAG 1.4.3, 4.5:1 / 3:1)
  * primary, secondary, hover and disabled buttons     (1.4.3; disabled is exempt but reported)
  * input labels, entered values, placeholders         (1.4.3)
  * status badges, error and success messages          (1.4.3)
  * input borders and focus indicators                 (1.4.11, 3:1)
  * 320 CSS px reflow at 100% and at 400 % zoom        (1.4.10)
  * WCAG 1.4.12 text-spacing override                  (no clipped/overflowing text)
  * forced-colors: active emulation                    (controls stay visible)

Human screen-reader, real browser zoom and Windows High Contrast assessment are NOT replaced.
Evidence: qa/ci_apollo/contrast_acceptance.json
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from browser_apollo_frontend_m1 import ROOT, WEB, OUT, ready, stop

MEASURE_JS = r"""() => {
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', {willReadFrequently: true});
  const rgba = c => { cx.clearRect(0,0,1,1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0,0,1,1);
    const d = cx.getImageData(0,0,1,1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const over = (top, bot) => { const a = top[3];
    return [0,1,2].map(i => top[i]*a + bot[i]*(1-a)).concat([1]); };
  const lin = v => { v /= 255; return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); };
  const lum = c => 0.2126*lin(c[0]) + 0.7152*lin(c[1]) + 0.0722*lin(c[2]);
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x,y)+0.05)/(Math.min(x,y)+0.05); };
  const canvasBg = () => { const b = rgba(getComputedStyle(document.body).backgroundColor);
    return b[3] > 0.99 ? b : over(b, [255,255,255,1]); };
  // effective opaque background of el: composite the chain of translucent backgrounds
  const bgOf = el => { const chain = []; let n = el, image = false;
    while (n && n.nodeType === 1) { const s = getComputedStyle(n);
      if (s.backgroundImage && s.backgroundImage !== 'none') image = true;
      const c = rgba(s.backgroundColor); if (c[3] > 0) chain.push(c); if (c[3] >= 0.99) break; n = n.parentElement; }
    let base = canvasBg(); for (let i = chain.length - 1; i >= 0; i--) base = over(chain[i], base);
    return {color: base, image}; };
  const visible = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity) > 0; };
  const sel = el => el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).slice(0,2).join('.') : '');
  const classify = el => {
    if (el.closest('button:disabled, [aria-disabled="true"], fieldset:disabled') || el.matches(':disabled')) return 'disabled';
    if (el.closest('[role=alert], .wind-error')) return 'error';
    if (el.closest('[role=status], .wind-notice, .wind-note')) return 'status-message';
    if (el.closest('.wind-priority, [class*=badge], [class*=chip], [class*=pill], .wind-board-meta')) return 'badge';
    if (el.closest('button, [role=button], [role=tab], a[href]')) return 'control-text';
    if (el.closest('label, .wind-preview-label')) return 'label';
    if (el.closest('.quiet, .wind-desc, .overline, .wind-foot, .wind-last, small')) return 'muted';
    return 'text';
  };
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  while (walker.nextNode()) {
    const t = walker.currentNode; const txt = (t.nodeValue || '').trim(); if (!txt) continue;
    const el = t.parentElement; if (!el || seen.has(el)) continue;
    if (el.closest('script,style,noscript,.sr-only,[aria-hidden=true]') || !visible(el)) continue;
    seen.add(el);
    const s = getComputedStyle(el); const bg = bgOf(el);
    const fg = over(rgba(s.color), bg.color);
    const px = parseFloat(s.fontSize), bold = parseInt(s.fontWeight, 10) >= 700;
    const large = px >= 24 || (px >= 18.66 && bold);
    out.push({kind: classify(el), ratio: Math.round(ratio(fg, bg.color)*100)/100, required: large ? 3 : 4.5,
      text: txt.slice(0, 40), el: sel(el), px, bgImage: bg.image, bg: bg.color.slice(0,3).map(Math.round).join(',')});
  }
  // placeholders + entered values
  document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=file]), textarea, select').forEach(el => {
    if (!visible(el)) return; const bg = bgOf(el);
    const ph = getComputedStyle(el, '::placeholder');
    if (el.getAttribute('placeholder') && el.tagName !== 'SELECT') out.push({kind: 'placeholder', ratio: Math.round(ratio(over(rgba(ph.color), bg.color), bg.color)*100)/100,
      required: 4.5, text: el.getAttribute('placeholder').slice(0,40), el: sel(el), px: parseFloat(getComputedStyle(el).fontSize), bgImage: bg.image});
    out.push({kind: 'input-value', ratio: Math.round(ratio(over(rgba(getComputedStyle(el).color), bg.color), bg.color)*100)/100,
      required: 4.5, text: '(value of ' + sel(el) + ')', el: sel(el), px: parseFloat(getComputedStyle(el).fontSize), bgImage: bg.image});
    // 1.4.11 input boundary against what is behind it
    const s = getComputedStyle(el); const bc = rgba(s.borderTopColor);
    const hasBorder = parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none' && bc[3] > 0;
    const outer = bgOf(el.parentElement || el);
    const boundary = hasBorder ? over(bc, outer.color) : bg.color;
    out.push({kind: 'input-boundary', ratio: Math.round(ratio(boundary, outer.color)*100)/100, required: 3,
      text: '(border of ' + sel(el) + ')', el: sel(el), px: 0, bgImage: bg.image});
  });
  // button surface vs its label is already covered via control-text; add button boundary-free fill vs page for primary buttons
  return out;
}"""

BUTTON_STATE_JS = r"""(el) => {
  const cv = document.createElement('canvas'); cv.width = cv.height = 1; const cx = cv.getContext('2d', {willReadFrequently: true});
  const rgba = c => { cx.clearRect(0,0,1,1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0,0,1,1); const d = cx.getImageData(0,0,1,1).data; return [d[0],d[1],d[2],d[3]/255]; };
  const over = (t,b) => [0,1,2].map(i => t[i]*t[3] + b[i]*(1-t[3])).concat([1]);
  const lin = v => { v/=255; return v<=0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055,2.4); };
  const lum = c => 0.2126*lin(c[0])+0.7152*lin(c[1])+0.0722*lin(c[2]);
  const ratio = (a,b) => { const x=lum(a), y=lum(b); return (Math.max(x,y)+0.05)/(Math.min(x,y)+0.05); };
  const page = (() => { const b = rgba(getComputedStyle(document.body).backgroundColor); return b[3] > .99 ? b : over(b,[255,255,255,1]); })();
  const s = getComputedStyle(el);
  const bgc = rgba(s.backgroundColor); let bg = over(bgc, page);
  if (bgc[3] === 0) { let n = el.parentElement; while (n) { const c = rgba(getComputedStyle(n).backgroundColor); if (c[3] > .99) { bg = c; break; } n = n.parentElement; } }
  const fg = over(rgba(s.color), bg);
  return {text: ratio(fg, bg), fill: bgc[3] > 0 ? ratio(bg, page) : null, bg: bg.slice(0,3).map(Math.round).join(','), fg: fg.slice(0,3).map(Math.round).join(','), opacity: s.opacity};
}"""

FOCUS_RING_JS = r"""() => {
  const el = document.activeElement; if (!el || el === document.body) return null;
  const s = getComputedStyle(el), p = getComputedStyle(el.parentElement || document.body);
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', {willReadFrequently: true});
  const rgb = color => { cx.clearRect(0, 0, 1, 1); cx.fillStyle = color; cx.fillRect(0, 0, 1, 1);
    return [...cx.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const lin = v => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; };
  const lum = c => .2126 * lin(c[0]) + .7152 * lin(c[1]) + .0722 * lin(c[2]);
  const contrast = (a,b) => { const x = lum(a), y = lum(b); return (Math.max(x,y)+.05)/(Math.min(x,y)+.05); };
  let n = el.parentElement, bg = null;
  while (n) { const st = getComputedStyle(n); if (st.backgroundColor !== 'rgba(0, 0, 0, 0)' && st.backgroundColor !== 'transparent') {
    bg = rgb(st.backgroundColor); break; } n = n.parentElement; }
  bg ??= rgb(getComputedStyle(document.body).backgroundColor);
  const width = parseFloat(s.outlineWidth), solid = s.outlineStyle !== 'none' && width > 0;
  // Wind's first 2px outline is an offset ring matching the control surface;
  // its *visible* 4px outer box-shadow is the actual high-contrast focus indicator.
  const shadows = [...s.boxShadow.matchAll(/(rgba?\([^)]*\)) 0px 0px 0px (\d+(?:\.\d+)?)px/g)]
    .map(m => ({color: m[1], spread: Number(m[2])})).filter(x => x.spread >= 3);
  const outer = shadows.at(-1), effectiveWidth = outer ? outer.spread : (solid ? width : 0);
  const ratio = outer ? contrast(rgb(outer.color), bg) : solid ? contrast(rgb(s.outlineColor), bg) : 0;
  return {outline: s.outlineStyle + ' ' + s.outlineWidth + ' ' + s.outlineColor,
    shadow: s.boxShadow, tag: el.tagName, width: effectiveWidth, contrast: Math.round(ratio * 100) / 100};
}"""

REFLOW_JS = r"""() => ({vw: innerWidth, sw: document.documentElement.scrollWidth,
  off: [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.right > innerWidth + 4 && r.width > 1 && s.position !== 'fixed' && !e.closest('.wind-table-scroller, .wind-canvas, .react-flow, [data-scroll]'); })
    .slice(0, 6).map(e => e.tagName.toLowerCase() + '.' + String(e.className).slice(0, 40))})"""

CLIPPED_JS = r"""() => [...document.querySelectorAll('.wind-main *, .wind-sidebar *')].filter(e => {
  const s = getComputedStyle(e); if (!(e.textContent||'').trim() || e.children.length) return false;
  return (s.overflow === 'hidden' || s.textOverflow === 'ellipsis') && e.scrollWidth > e.clientWidth + 1 && e.clientWidth > 0; })
  .map(e => e.tagName + '.' + String(e.className).slice(0,30) + ':' + (e.textContent||'').trim().slice(0,30))"""

SPACING_CSS = """* { line-height: 1.5 !important; letter-spacing: 0.12em !important; word-spacing: 0.16em !important; }
p { margin-bottom: 2em !important; }"""

ADMIN_TABS = ["Process Studio", "Form governance", "Workflow configuration", "Team and access", "Data Setup", "Integrations"]

SEMANTICS_JS = r"""() => {
  const issues = [];
  if (!document.documentElement.lang) issues.push('html lang missing');
  if (!document.title.trim()) issues.push('document title empty');
  const mains = document.querySelectorAll('main, [role=main]'); if (mains.length !== 1) issues.push('main landmarks: ' + mains.length);
  if (!document.querySelector('nav, [role=navigation]')) issues.push('no navigation landmark');
  const h1 = document.querySelectorAll('h1'); if (h1.length !== 1) issues.push('h1 count: ' + h1.length);
  let prev = 0; document.querySelectorAll('main h1, main h2, main h3, main h4, h1, h2, h3, h4').forEach(h => {
    const l = +h.tagName[1]; if (prev && l > prev + 1) issues.push('heading level jump h' + prev + ' -> h' + l + ' "' + h.textContent.trim().slice(0, 30) + '"'); prev = l; });
  const ids = {}; document.querySelectorAll('[id]').forEach(e => { ids[e.id] = (ids[e.id] || 0) + 1; });
  Object.entries(ids).filter(([, n]) => n > 1).slice(0, 3).forEach(([id]) => issues.push('duplicate id ' + id));
  document.querySelectorAll('img:not([alt]):not([aria-hidden=true]):not([role=presentation])').forEach(() => issues.push('img without alt'));
  document.querySelectorAll('[aria-labelledby]').forEach(e => { e.getAttribute('aria-labelledby').split(/\s+/).forEach(i => { if (!document.getElementById(i)) issues.push('aria-labelledby target missing: ' + i); }); });
  document.querySelectorAll('button[aria-pressed], [role=tab]').forEach(() => {});
  return issues;
}"""

SCREENS = []  # discovered from the rendered navigation after sign-in


def SAMPLE():
    task = next(s for s in SCREENS if "task" in s.lower())
    return [SCREENS[0], task, next(s for s in SCREENS if s.startswith("Settings"))]


def run():
    from playwright.sync_api import sync_playwright, expect
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"themes": {}, "buttons": {}, "reflow": [], "text_spacing": [], "forced_colors": [], "focus_rings": {},
              "note": "automated assertions only; human assessment pending", "database": "isolated synthetic SQLite only"}
    failures = []
    with tempfile.TemporaryDirectory(prefix="taskafdy-apollo-contrast-") as directory:
        env = {**os.environ, "TASKAFDY_DB": str(Path(directory) / "contrast.sqlite3"), "PYTHONDONTWRITEBYTECODE": "1"}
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
                    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                    page = ctx.new_page()
                    base = "http://127.0.0.1:5173"
                    page.goto(base, wait_until="networkidle")
                    # A real failed sign-in must expose a readable error in both appearance modes.
                    report["auth_error_contrast"] = {}
                    for login_theme in ("light", "dark"):
                        page.evaluate("(theme) => localStorage.setItem('taskafdy_theme', theme)", login_theme)
                        page.reload(wait_until="networkidle")
                        page.get_by_label("Email").fill("nobody@example.test")
                        page.get_by_label("Password").fill("WrongPassword12345")
                        page.get_by_role("button", name="Sign in").click()
                        expect(page.locator("[role=alert]")).to_be_visible(timeout=12000)
                        rows = [row for row in page.evaluate(MEASURE_JS) if row["kind"] == "error"]
                        report["auth_error_contrast"][login_theme] = [row["ratio"] for row in rows]
                        if not rows or any(row["ratio"] < row["required"] for row in rows):
                            failures.append(("authentication", login_theme, rows))
                    page.evaluate("localStorage.setItem('taskafdy_theme','light')")
                    page.reload(wait_until="networkidle")
                    page.get_by_role("button", name="New here? Create an account").click()
                    page.get_by_label("Full name").fill("Contrast Owner")
                    page.get_by_label("Email").fill("contrast-owner@example.test")
                    page.get_by_label("Password").fill("ContrastIsolatedPassword123")
                    page.get_by_role("button", name="Create account").click()
                    expect(page.get_by_role("heading", name="Overview")).to_be_visible(timeout=12000)
                    SCREENS.extend(page.locator(".wind-nav-item").all_inner_texts())
                    assert len(SCREENS) >= 14, SCREENS
                    report["screens"] = list(SCREENS)
                    # synthetic data so cards, badges and lists render real content
                    page.get_by_role("button", name="New task").click()
                    page.get_by_label("Title").fill("Contrast sample task")
                    page.get_by_role("dialog").get_by_role("button", name="Create task").click()
                    page.wait_for_timeout(800)

                    def ready_view(label, admin_tab=None):
                        expect(page.get_by_role("heading", name=label, exact=True, level=1)).to_be_visible(timeout=15000)
                        if admin_tab:
                            expect(page.get_by_role("tab", name=admin_tab)).to_have_attribute("aria-selected", "true")
                        page.wait_for_load_state("networkidle", timeout=15000)
                        expect(page.locator('[data-surface="view-load-error"]')).to_have_count(0)

                    def go(label):
                        page.set_viewport_size({"width": 1280, "height": 900})
                        page.get_by_role("button", name=label, exact=True).click()
                        ready_view(label)

                    for theme in ("light", "dark"):
                        page.evaluate(f"localStorage.setItem('taskafdy_theme','{theme}')")
                        page.reload(wait_until="networkidle")
                        expect(page.get_by_role("heading", name="Overview", level=1)).to_be_visible(timeout=15000)
                        is_dark = page.evaluate("document.documentElement.classList.contains('dark')")
                        assert is_dark == (theme == "dark"), f"theme {theme} not applied"
                        per = {}
                        for label in SCREENS:
                            go(label)
                            for row in page.evaluate(MEASURE_JS):
                                row["screen"] = label
                                per.setdefault(row["kind"], []).append(row)
                        # Administration tabs (studios, governance, integrations) and the New task dialog
                        go("Administration")
                        for tab in ADMIN_TABS:
                            page.get_by_role("tab", name=tab).click()
                            ready_view("Administration", tab)
                            # Wind animates tab colours; contrast is measured after the settled state.
                            page.wait_for_timeout(350)
                            for row in page.evaluate(MEASURE_JS):
                                row["screen"] = f"Administration/{tab}"
                                per.setdefault(row["kind"], []).append(row)
                        go(SCREENS[0])
                        page.get_by_role("button", name="New task").first.click()
                        expect(page.get_by_role("dialog")).to_be_visible()
                        for row in page.evaluate(MEASURE_JS):
                            row["screen"] = "Dialog: New task"
                            per.setdefault(row["kind"], []).append(row)
                        page.keyboard.press("Escape")
                        summary = {}
                        for kind, rows in per.items():
                            bad = [r for r in rows if r["ratio"] + 1e-9 < r["required"]]
                            worst = min(rows, key=lambda r: r["ratio"] - r["required"])
                            summary[kind] = {"count": len(rows), "failures": len(bad),
                                             "lowest_ratio": worst["ratio"], "lowest_required": worst["required"],
                                             "lowest_where": f'{worst["screen"]}: {worst["el"]} "{worst["text"]}"',
                                             "examples": [f'{r["screen"]}: {r["el"]} "{r["text"]}" {r["ratio"]}:{r["required"]} bg={r.get("bg")}' for r in bad[:6]]}
                            # disabled controls are exempt from 1.4.3; everything else gates
                            if kind != "disabled" and bad:
                                failures.append((theme, kind, summary[kind]["examples"]))
                        report["themes"][theme] = summary

                        # Error and success banners: provoke a real API rejection (unknown member) and a real success (task create).
                        go(next(x for x in SCREENS if x.startswith("Team")))
                        page.get_by_label("Email", exact=False).last.fill("not-registered@example.test")
                        page.get_by_role("button", name="Add member").click()
                        page.wait_for_timeout(900)
                        banner_rows = [r for r in page.evaluate(MEASURE_JS) if r["kind"] in ("error", "status-message")]
                        error_rows = [r for r in banner_rows if r["kind"] == "error"]
                        report.setdefault("error_banners", {})[theme] = {"error_elements": len(error_rows),
                            "ratios": [r["ratio"] for r in error_rows], "status_ratios": [r["ratio"] for r in banner_rows if r["kind"] == "status-message"]}
                        if not error_rows:
                            failures.append((theme, "error-banner", "no error banner could be provoked; contrast unverified"))
                        for r in error_rows:
                            if r["ratio"] < 4.5:
                                failures.append((theme, "error-banner", f'{r["text"]} {r["ratio"]}'))
                        # Button states (rest / hover / disabled) on Overview
                        go("Overview")
                        states = {}
                        primary = page.get_by_role("button", name="New task").first
                        states["primary-rest"] = primary.evaluate(BUTTON_STATE_JS)
                        primary.hover(); page.wait_for_timeout(300)
                        states["primary-hover"] = primary.evaluate(BUTTON_STATE_JS)
                        page.mouse.move(2, 2)
                        sec = page.locator("button:not(:disabled)").filter(has_text="Refresh").first
                        if sec.count():
                            states["secondary-rest"] = sec.evaluate(BUTTON_STATE_JS)
                            sec.hover(); page.wait_for_timeout(300)
                            states["secondary-hover"] = sec.evaluate(BUTTON_STATE_JS)
                            page.mouse.move(2, 2)
                        go("Team")
                        dis = page.locator("button:disabled")
                        if dis.count():
                            states["disabled"] = dis.first.evaluate(BUTTON_STATE_JS)
                        report["buttons"][theme] = states
                        for name, v in states.items():
                            if name != "disabled" and v["text"] < 4.5:
                                failures.append((theme, f"button {name}", round(v["text"], 2)))

                        # focus ring visibility + contrast metadata
                        go("Overview")
                        page.get_by_role("button", name="New task").first.focus()
                        page.keyboard.press("Tab"); page.keyboard.press("Shift+Tab")
                        ring = page.evaluate(FOCUS_RING_JS)
                        report["focus_rings"][theme] = ring
                        if not ring or ring["width"] <= 0 or ring["contrast"] < 3:
                            failures.append((theme, "focus-ring", ring))

                    # --- Screen-reader semantics (structural, automatable subset of 1.3.1 / 2.4.x / 4.1.2) ---
                    page.set_viewport_size({"width": 1280, "height": 900})
                    report["semantics"] = {}
                    for label in SCREENS:
                        page.get_by_role("button", name=label, exact=True).click()
                        ready_view(label)
                        issues = page.evaluate(SEMANTICS_JS)
                        report["semantics"][label] = issues
                        if issues:
                            failures.append(("semantics", label, issues))

                    # --- Reflow (1.4.10): 320 CSS px at 100 %, and 1280 px at 400 % zoom == 320 CSS px ---
                    page.evaluate("localStorage.setItem('taskafdy_theme','light')")
                    page.reload(wait_until="networkidle")
                    for width in (320, 390, 768, 1280):
                        page.set_viewport_size({"width": width, "height": 800})
                        for label in SCREENS:
                            if width < 768:
                                page.get_by_role("button", name="Open navigation").click()
                                page.locator(".wind-sidebar.open").get_by_role("button", name=label, exact=True).click()
                            else:
                                page.get_by_role("button", name=label, exact=True).click()
                            ready_view(label)
                            r = page.evaluate(REFLOW_JS)
                            if r["sw"] > width + 4:
                                report["reflow"].append({"width": width, "screen": label, **r})
                                failures.append(("reflow", f"{label}@{width}", r))
                    # CSS zoom emulation of browser zoom 400 %: 1280 px window => 320 CSS px
                    zoom_ctx = browser.new_context(viewport={"width": 320, "height": 800}, device_scale_factor=4)
                    zp = zoom_ctx.new_page()
                    zp.goto(base, wait_until="networkidle")
                    r = zp.evaluate(REFLOW_JS)
                    report["zoom_400_equivalent_auth_screen"] = r
                    if r["sw"] > 324:
                        failures.append(("zoom-400", "auth", r))
                    zoom_ctx.close()

                    # --- Text spacing 1.4.12: only text clipped *because of* the override counts ---
                    page.set_viewport_size({"width": 390, "height": 800})
                    for label in SAMPLE():
                        page.get_by_role("button", name="Open navigation").click()
                        page.locator(".wind-sidebar.open").get_by_role("button", name=label, exact=True).click()
                        page.wait_for_timeout(300)
                        base_clip = set(page.evaluate(CLIPPED_JS))
                        handle = page.add_style_tag(content=SPACING_CSS)
                        page.wait_for_timeout(150)
                        clipped = sorted(set(page.evaluate(CLIPPED_JS)) - base_clip)
                        ov = page.evaluate(REFLOW_JS)
                        page.evaluate("el => el.remove()", handle)
                        report["text_spacing"].append({"screen": label, "newly_clipped": clipped, "scrollWidth": ov["sw"]})
                        if clipped or ov["sw"] > 394:
                            failures.append(("text-spacing", label, {"newly_clipped": clipped, "sw": ov["sw"]}))

                    # --- forced-colors emulation ---
                    fp = browser.new_context(viewport={"width": 1280, "height": 900}, forced_colors="active")
                    fpage = fp.new_page()
                    fpage.goto(base, wait_until="networkidle")
                    fpage.get_by_label("Email").fill("contrast-owner@example.test")
                    fpage.get_by_label("Password").fill("ContrastIsolatedPassword123")
                    fpage.get_by_role("button", name="Sign in").click()
                    expect(fpage.get_by_role("heading", name="Overview", level=1)).to_be_visible(timeout=15000)
                    for label in SAMPLE():
                        fpage.get_by_role("button", name=label, exact=True).click()
                        fpage.wait_for_timeout(300)
                        res = fpage.evaluate("""() => {
                          const out = {matches: matchMedia('(forced-colors: active)').matches, invisible: []};
                          document.querySelectorAll('button, a[href], input, select, textarea').forEach(e => {
                            const r = e.getBoundingClientRect(); if (!r.width || !r.height) return;
                            const s = getComputedStyle(e);
                            const hasBorder = parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none';
                            const hasOutline = s.outlineStyle !== 'none';
                            const text = (e.textContent || e.getAttribute('aria-label') || e.value || '').trim();
                            if (!text && !hasBorder && !e.getAttribute('aria-label')) out.invisible.push(e.tagName + '.' + String(e.className).slice(0,30));
                            if (['INPUT','SELECT','TEXTAREA'].includes(e.tagName) && !hasBorder && !hasOutline) out.invisible.push('no-boundary ' + e.tagName + '.' + String(e.className).slice(0,30) + ' type=' + e.type + ' border=' + s.borderTopWidth + '/' + s.borderTopStyle + ' outline=' + s.outlineStyle + ' id=' + e.id + ' aria=' + (e.getAttribute('aria-label')||''));
                          });
                          out.invisible = out.invisible.slice(0, 8); return out; }""")
                        report["forced_colors"].append({"screen": label, **res})
                        if not res["matches"]:
                            failures.append(("forced-colors", label, "emulation not active"))
                        if res["invisible"]:
                            failures.append(("forced-colors", label, res["invisible"]))
                    fp.close()
                finally:
                    browser.close()
        finally:
            if vite:
                stop(vite)
            stop(backend)
    report["failures"] = [list(map(str, f)) for f in failures]
    OUT.joinpath("contrast_acceptance.json").write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps({"failures": report["failures"], "summary": {t: {k: (v["count"], v["failures"], v["lowest_ratio"])
          for k, v in s.items()} for t, s in report["themes"].items()}, "buttons": report["buttons"]}, indent=2, default=str))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run())
