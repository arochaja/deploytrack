"""Build the single-page web demo (web/dist/deploytrack.html) from the app's UI + web/backend.js.

Run:  python3 web/build.py
      python3 web/build.py --real tracker.xlsx  # (or .csv) also builds web/dist/deploytrack-real.html from the tracker

The --real page holds staff names, NetIDs and serial numbers. Never commit it (web/dist/ is ignored).
"""
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "app" / "static"
OUT = ROOT / "web" / "dist" / "deploytrack.html"


def must_replace(src, old, new, count=1):
    assert old in src, f"pattern not found: {old[:70]!r}"
    return src.replace(old, new, count)


def slice_replace(src, start, end, new):
    i = src.index(start)
    j = src.index(end, i)
    return src[:i] + new + src[j:]


# ------------------------------------------------------------------ CSS
css = (STATIC / "style.css").read_text()
m = re.search(r"@media \(prefers-color-scheme: dark\) \{\n  :root \{(.*?)\n  \}\n\}", css, re.S)
dark = m.group(1)
css = css.replace(m.group(0),
                  "@media (prefers-color-scheme: dark) {\n  :root:not([data-theme=\"light\"]) {" + dark +
                  "\n    color-scheme: dark;\n  }\n}\n:root[data-theme=\"dark\"] {" + dark + "\n  color-scheme: dark;\n}")
css = must_replace(css, "  --hero-grad: linear-gradient(120deg, #32195f 0%, #4b2e83 55%, #6a49ad 100%);\n}",
                   "  --hero-grad: linear-gradient(120deg, #32195f 0%, #4b2e83 55%, #6a49ad 100%);\n  --note-soft: #f6efdc;\n}")
css = css.replace("--hero-grad: linear-gradient(120deg, #1d1236 0%, #2f1d58 55%, #432c7a 100%);",
                  "--hero-grad: linear-gradient(120deg, #1d1236 0%, #2f1d58 55%, #432c7a 100%); --note-soft: #3a3220;")
css = must_replace(css, ".feed .k-note .ic { background: #f6efdc; }", ".feed .k-note .ic { background: var(--note-soft); }")
css = must_replace(css, ".hero-bar { background: var(--hero-grad); color: #fff; position: sticky; top: 0;",
                   "body::before { content: \"\"; position: fixed; inset: 0 0 auto; height: env(safe-area-inset-top, 0px); z-index: 10; background: var(--uw-deep); }\n"
                   ".hero-bar { background: var(--hero-grad); color: #fff; position: sticky; top: env(safe-area-inset-top, 0px);")
css = must_replace(css, ".hero-inner { max-width: 1400px; margin: 0 auto; padding: 14px 24px 8px;",
                   ".hero-inner { max-width: 1400px; margin: 0 auto; padding-block: 14px 8px; padding-left: max(24px, env(safe-area-inset-left, 0px)); padding-right: max(24px, env(safe-area-inset-right, 0px));")
css = must_replace(css, "main { padding: 22px 24px 60px;",
                   "main { padding-block: 22px 60px; padding-left: max(24px, env(safe-area-inset-left, 0px)); padding-right: max(24px, env(safe-area-inset-right, 0px));")
css = must_replace(css, "  main { padding: 16px 16px 40px; }\n  .hero-inner { padding: 12px 16px 6px; }",
                   "  main { padding-block: 16px 40px; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }\n"
                   "  .hero-inner { padding-block: 12px 6px; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }")
css += """
/* artifact frame: keep fixed panels clear of phone system bars */
.drawer { padding-top: env(safe-area-inset-top, 0px); padding-bottom: env(safe-area-inset-bottom, 0px); padding-right: env(safe-area-inset-right, 0px); }
.toast { bottom: calc(20px + env(safe-area-inset-bottom, 0px)); }
.demo-note { display: inline-flex; gap: 6px; align-items: center; font-size: 12px; color: var(--muted); background: var(--surface-2); border: 1px solid var(--border); border-radius: 99px; padding: 3px 10px; margin-top: 8px; }
.about li { margin-bottom: 6px; }
"""

# ------------------------------------------------------------------ HTML body
html = (STATIC / "index.html").read_text()
body = html[html.index("<header"):html.index('<script src="/static/app.js"></script>')]
body = must_replace(body, '<p class="muted">Every device moves left to right. ⚡ marks the steps DeployTrack does for you.</p>',
                    '<p class="muted">Every device moves left to right. ⚡ marks the steps DeployTrack does for you.</p>\n'
                    '        <span class="demo-note">Demo with fictional people · your changes stay in your browser · nothing is emailed</span>')
settings = '''<section id="tab-data" class="tab">
    <div class="cards">
      <div class="card about">
        <h3>About this demo</h3>
        <p class="muted">A working preview of DeployTrack, the deployment tracker for the 2026 UWF Computer Devices Refresh.</p>
        <ul class="muted small">
          <li>All 235 people are fictional. Emails go to the Outbox tab and are never sent.</li>
          <li>Everything you change stays in your own browser. Reset any time from the header.</li>
          <li>The real app also imports the Excel tracker, sends email and runs reminders on its own.</li>
        </ul>
      </div>
      <div class="card">
        <h3>Reminders</h3>
        <p class="muted" id="reminderInfo"></p>
        <div class="row">
          <label for="daysAhead">Pretend</label><input type="number" id="daysAhead" value="4" min="0" step="1" style="width:4.5em"><span>days passed</span>
          <button id="runReminders" class="primary">Run reminders now</button>
        </div>
        <p id="reminderResult" class="muted"></p>
      </div>
      <div class="card">
        <h3>AI</h3>
        <p class="muted" id="aiInfo"></p>
      </div>
    </div>
  </section>'''
body = slice_replace(body, '<section id="tab-data" class="tab">', "</main>", settings + "\n")

# ------------------------------------------------------------------ JS
js = (STATIC / "app.js").read_text()
js = slice_replace(js, "function getKey()", "function toast(",
                   "async function api(path, opts = {}) {\n  const r = await Backend.request(path, opts);\n"
                   "  if (state.meta && state.meta.ai && state.meta.ai.live && Backend.isAiDeclined()) renderBadges();\n  return r;\n}\n\n")
js = must_replace(js, '    const r = await api("/api/ai/ask", { method: "POST", json: { question: q, history: askHistory } });',
                  '    const r = await Backend.ask(q, askHistory, (text) => { pending.className = "bubble bot"; pending.innerHTML = linkIds(text); });\n'
                  '    if (Backend.isAiDeclined()) renderBadges();')
js = slice_replace(js, "function manualBooking(d) {", "$(\"#noteForm\")", '''function manualBooking(d) {
  if ($("#mbWhen")) return $("#mbWhen").focus();
  const wrap = document.createElement("div"); wrap.className = "row"; wrap.style.width = "100%";
  wrap.innerHTML = `<input type="datetime-local" id="mbWhen" aria-label="Appointment time" value="${toLocalInput(nextWeekdayAt(10).toISOString())}"><button class="primary" id="mbSave">Save booking</button>`;
  $("#dActions").appendChild(wrap);
  $("#mbSave").onclick = () => {
    const when = new Date($("#mbWhen").value);
    if (isNaN(when)) return toast("Pick a date and time.", true);
    guard(async () => {
      await api("/api/bookings/webhook", { method: "POST", json: { event: "created", deployment_id: d.id, start: when.toISOString(), end: new Date(when.getTime() + 3600e3).toISOString() } });
      toast("Scheduled."); await refresh();
    });
  };
}
''')
js = must_replace(js, '  if (!confirm(`Set ${ids.length} deployment(s) to "${status}"?\\n\\n${HINTS[status] || ""}`)) return;\n', "")
js = must_replace(js, '  if (!confirm("Reset the demo? This wipes the fake demo data and generates a fresh set.")) return;\n',
                  '''  const btn = $("#resetDemo");
  if (!btn.dataset.armed) {
    btn.dataset.armed = "1"; btn.textContent = "Click again to reset";
    setTimeout(() => { delete btn.dataset.armed; btn.textContent = "↺ Reset demo"; }, 3500);
    return;
  }
  delete btn.dataset.armed; btn.textContent = "↺ Reset demo";
''')
js = slice_replace(js, '$("#importForm").addEventListener', '$("#runReminders")', "")
js = slice_replace(js, "    const m = state.meta, ai = m.ai, b = [];", '    $("#bulkStatus")', "    renderBadges();\n    const m = state.meta;\n")
js = slice_replace(js, "    // deep links:", "  });\n})();", '''    // links: #board  #todo  #play  #D257
    const route = () => {
      const h = location.hash.slice(1);
      if (!h) return;
      if (h === "play") startPlay();
      else if (/^D\\d+$/.test(h)) openDrawer(h);
      else if ($("#tab-" + h)) showTab(h);
    };
    route();
    addEventListener("hashchange", route);
''')
js = must_replace(js, "(async function boot() {", '''function renderBadges() {
  const m = state.meta; m.ai = Backend.aiStatus(); const ai = m.ai;
  $("#modeBadges").innerHTML = '<span class="badge">Demo data</span><span class="badge">Email: outbox only</span>' +
    (ai.live ? '<span class="badge live">AI: Claude</span>' : '<span class="badge warn" title="Claude isn\\'t available in this view, so AI features use built-in rules">AI: offline rules</span>');
  $$(".ai-name").forEach((el) => (el.textContent = ai.live ? ai.name : "AI"));
  $("#resetDemo").classList.remove("hidden");
  $("#askSub").textContent = ai.live ? "Answers come from Claude, using this demo's data and the MDP FAQ. The first question asks your permission." : "Claude isn't available here, so answers come from built-in rules and the MDP FAQ.";
  $("#aiInfo").textContent = ai.live
    ? "AI features use Claude on your own Claude account. The first AI action asks your permission. If you decline, they switch to built-in rules."
    : "Claude isn't available in this view (or permission was declined), so AI features use built-in rules. The real app connects to Purple or Claude.";
}

(async function boot() {
  Backend.init();''')
AI_HOOKUP = '''
// Light up real AI once the viewer's Claude app answers. Until then (or without it) the offline rules run.
if (window.claude && window.claude.use) {
  window.claude.use("sample").then((fn) => { if (fn) { Backend.setSample(fn); if (state.meta) renderBadges(); } }).catch(() => {});
}
'''
js_offline = js       # the real-data page stays on offline rules
js += AI_HOOKUP
for bad in ("prompt(", "confirm(", "/static/", "localStorage.getItem(\"dt-key"):
    assert bad not in js, f"leftover {bad} in js"

backend = (ROOT / "web" / "backend.js").read_text()
# The MDP FAQ for Ask, from app/faq.md, with the same word lists the server uses (app/faq.py).
sys.path.insert(0, str(ROOT))
from app import faq  # noqa: E402  (imports no settings, so --real can still point DB_PATH elsewhere)
faq_data = {"entries": [{k: e[k] for k in ("section", "question", "answer")} for e in faq.entries()],
            "stop": sorted(faq.STOP), "synonyms": faq.SYNONYMS, "contact": faq.CONTACT, "minScore": faq.MIN_SCORE}
backend = must_replace(backend, 'const FAQ = { entries: [], stop: [], synonyms: {}, contact: "", minScore: 0.8 };',
                       "const FAQ = " + json.dumps(faq_data, ensure_ascii=False).replace("</", "<\\/") + ";")
page = f'''<title>DeployTrack</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap">
<style>
{css}
</style>
{body}
<script>
{backend}
</script>
<script>
{js}
</script>
'''
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(page)
print(f"wrote {OUT} ({len(page) // 1024} KB)")


# ------------------------------------------------------------------ real tracker data (--real CSV)
def tracker_rows(csv_path: Path) -> list:
    """Run the tracker (.xlsx Master tab or CSV) through the app's own importer (into a throwaway DB) and return the rows."""
    tmp = Path(tempfile.mkdtemp()) / "build.db"
    os.environ["DB_PATH"] = str(tmp)   # config reads DB_PATH on import, so the real DBs are never touched
    sys.path.insert(0, str(ROOT))
    from app import db, importer
    db.init()
    if csv_path.suffix.lower() == ".xlsx":
        result = importer.import_xlsx(csv_path.read_bytes())
    else:
        result = importer.import_csv(csv_path.read_text(encoding="utf-8-sig"))
    with db.session() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM deployments ORDER BY id")]
    for f in tmp.parent.iterdir():
        f.unlink()
    tmp.parent.rmdir()
    print(f"tracker: {result['created']} rows imported, {result['skipped']} skipped (no ID)")
    return rows


def real_page(rows: list, source: str) -> str:
    imported_at = rows[0]["created_at"] if rows else ""
    data = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    # Key the saved browser copy to the data, so a rebuilt page loads the new tracker instead of an old copy.
    version = hashlib.sha256(data.encode()).hexdigest()[:10]
    rb = must_replace(backend, 'const KEY = "deploytrack-web-demo-v1";', f'const KEY = "deploytrack-web-real-{version}";')
    rb = slice_replace(rb, "  /* ------------------------------------------------------------ demo data */",
                       "  /* ------------------------------------------------------------ AI */", f"""  /* ------------------------------------------------------------ tracker data */
  const TRACKER = {data};
  function seed() {{
    S = {{ deps: {{}}, activity: [], outbox: [], seq: {{ a: 0, m: 0 }}, seededAt: nowIso() }};
    for (const r of TRACKER) {{ S.deps[r.id] = clone(r); log(r.id, "system", "Imported from the tracker", "system", {json.dumps(imported_at)}); }}
    save();
    return {{ deployments: TRACKER.length }};
  }}

""")
    rb = must_replace(rb, " All people in this data are fictional demo records.", "")
    rb = must_replace(rb, "demo_mode: true, demo_db: true,", "demo_mode: false, demo_db: false,")

    rbody = must_replace(body, "Demo with fictional people · your changes stay in your browser · nothing is emailed",
                         f"Real tracker data ({len(rows)} rows) · your changes stay in your browser · nothing is emailed")
    rbody = must_replace(rbody, "<h3>About this demo</h3>", "<h3>About this page</h3>")
    rbody = must_replace(rbody, "A working preview of DeployTrack, the deployment tracker for the 2026 UWF Computer Devices Refresh.",
                         f"DeployTrack loaded with the {len(rows)} rows of the 2026 UWF Computer Devices Refresh tracker ({source}).")
    rbody = must_replace(rbody, "<li>All 235 people are fictional. Emails go to the Outbox tab and are never sent.</li>",
                         "<li>These are real staff records. Emails go to the Outbox tab and are never sent.</li>")
    rbody = must_replace(rbody, "Reset any time from the header.", "Reset from the header to go back to the tracker as imported.")
    rbody = must_replace(rbody, 'title="Wipe and regenerate the fake demo data">↺ Reset demo',
                         'title="Discard your changes and reload the tracker as imported">↺ Reset to tracker')
    rbody = must_replace(rbody, '<button id="playBtn" class="btn-glass">', '<button id="playBtn" class="btn-glass hidden">')

    rjs = js_offline.replace("↺ Reset demo", "↺ Reset to tracker")
    rjs = must_replace(rjs, "toast(`Fresh demo data: ${r.deployments} deployments.`);", "toast(`Reloaded the tracker: ${r.deployments} deployments.`);")
    rjs = must_replace(rjs, '<span class="badge">Demo data</span>', '<span class="badge">Real tracker data</span>')
    rjs = must_replace(rjs, 'if (h === "play") startPlay();\n      else if', "if")
    rjs = must_replace(rjs, "\"Claude isn't available here, so answers come from built-in rules and the MDP FAQ.\"",
                       "\"Answers come from built-in rules and the MDP FAQ, not AI: real staff records aren't sent to an AI service from this page.\"")
    rjs = must_replace(rjs, "\"Claude isn't available in this view (or permission was declined), so AI features use built-in rules. The real app connects to Purple or Claude.\"",
                       "\"AI is off on this page, so real staff records stay out of AI services. AI features use built-in rules.\"")
    assert "window.claude" not in rjs and "example.edu" not in rb
    return (page.replace(backend, rb, 1).replace(body, rbody, 1).replace(js, rjs, 1)
            .replace("<title>DeployTrack</title>", "<title>DeployTrack · Phase 1 tracker</title>", 1))


if "--real" in sys.argv:
    csv_path = Path(sys.argv[sys.argv.index("--real") + 1]).expanduser().resolve()
    real = real_page(tracker_rows(csv_path), csv_path.stem)
    real_out = OUT.with_name("deploytrack-real.html")
    real_out.write_text(real)
    print(f"wrote {real_out} ({len(real) // 1024} KB): contains real staff data, keep it private")
