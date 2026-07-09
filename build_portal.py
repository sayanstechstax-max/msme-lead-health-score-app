"""
build_portal.py — builds the front-of-product pages so you can FEEL the full
user journey: Login -> Dashboard (loan applications) -> click a business -> its
Health Card. Pure static HTML; open login.html in a browser, no install.

The health cards themselves are produced by build_card_html.py; this wraps them
in a realistic product shell.
"""
import os, json
from scorer import score_rules
from ml_layer import train_model
from decision import assemble_scorecard

DATA = os.path.join(os.path.dirname(__file__), "data")
OUT = os.path.join(os.path.dirname(__file__), "data_room", "cards")

BAND_COLOR = {"A": "#0F6E56", "B": "#2A78D6", "C": "#B4690E", "D": "#A32D2D"}
FLAGSHIPS = ["27AASUN1234A1Z5", "19AAXPM4521F1ZQ", "07AAPRA3344T1ZL", "29AALAK7788K1ZP", "24AAAPX9900Q1ZR"]

# Product branding — change here to rebrand everywhere
BRAND_NAME = "MSME Lead &amp; Health Score"
BRAND_TAGLINE = "Lead, Health Score &amp; Soft Appraisal Portal"
CONSOLE_ROLE = "Relationship Manager Console"

# TechStaX logo embedded as base64 so it travels with the standalone HTML files
import base64 as _b64
_logo_path = os.path.join(os.path.dirname(__file__), "assets", "techstax_logo.png")
try:
    LOGO_B64 = "data:image/png;base64," + _b64.b64encode(open(_logo_path, "rb").read()).decode()
except Exception:
    LOGO_B64 = ""

def _footer_html():
    """Shared 'created by TechStaX' footer with the logo."""
    if not LOGO_B64:
        return '<div class="createdby">Created by TechStaX</div>'
    return (f'<div class="createdby">Created by '
            f'<img src="{LOGO_B64}" alt="TechStaX" class="tslogo"/></div>')

SHELL_CSS = """
 *{box-sizing:border-box;margin:0;padding:0}
 body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
   background:#F4F7F6;color:#1A2420;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
 .topbar{background:#0B3B36;color:#fff;padding:0 32px;height:60px;display:flex;align-items:center;
   justify-content:space-between;box-shadow:0 1px 0 rgba(255,255,255,.06)}
 .topbar .brand{display:flex;align-items:center;gap:11px;font-weight:700;font-size:16px;letter-spacing:.2px}
 .topbar .logomark{width:30px;height:30px;border-radius:8px;background:linear-gradient(135deg,#0F6E56,#12A67D);
   display:flex;align-items:center;justify-content:center;font-size:16px;font-weight:800;color:#fff}
 .topbar .brand span{color:#9FD4BE;font-weight:400;font-size:14px}
 .topbar .user{display:flex;align-items:center;gap:9px;font-size:13px;color:#CFE3DB}
 .topbar .avatar{width:30px;height:30px;border-radius:50%;background:#12A67D;color:#fff;display:flex;
   align-items:center;justify-content:center;font-size:12px;font-weight:700}
 .wrap{max-width:1120px;margin:0 auto;padding:32px}
 .createdby{display:flex;align-items:center;justify-content:center;gap:8px;padding:26px 0 10px;
   color:#8A9591;font-size:12px;font-weight:500}
 .createdby .tslogo{height:22px;width:auto;vertical-align:middle;opacity:.92}
"""


def _initials(name):
    parts = [p for p in name.replace(".", "").split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return name[:2].upper()


def login_page():
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Sign in — {BRAND_NAME}</title>
<style>{SHELL_CSS}
 .login{{min-height:100vh;display:flex;align-items:center;justify-content:center;
   background:radial-gradient(circle at 30% 20%,#0F6E56 0%,#0B3B36 55%,#072B27 100%)}}
 .card{{background:#fff;border-radius:20px;box-shadow:0 24px 70px rgba(0,0,0,.35);width:412px;padding:40px 40px 34px}}
 .logo{{width:58px;height:58px;border-radius:15px;background:linear-gradient(135deg,#0F6E56,#12A67D);color:#fff;
   display:flex;align-items:center;justify-content:center;font-size:26px;font-weight:800;margin:0 auto 18px;
   box-shadow:0 6px 16px rgba(15,110,86,.35)}}
 h1{{font-size:21px;color:#0B3B36;text-align:center;font-weight:700;letter-spacing:-.2px}}
 .subtag{{color:#0F6E56;font-size:12px;font-weight:600;text-align:center;margin-top:5px;letter-spacing:.2px}}
 .sub{{color:#6B7A75;font-size:13px;margin:3px 0 26px;text-align:center}}
 label{{display:block;text-align:left;font-size:12px;color:#5C6B67;font-weight:600;margin:14px 0 5px}}
 input{{width:100%;padding:12px 13px;border:1px solid #DCE5E1;border-radius:10px;font-size:14px;
   background:#FafBfa;transition:border-color .15s,box-shadow .15s;outline:none}}
 input:focus{{border-color:#0F6E56;box-shadow:0 0 0 3px rgba(15,110,86,.12);background:#fff}}
 .btn{{display:block;width:100%;margin-top:24px;background:#0F6E56;color:#fff;border:none;padding:13px;
   border-radius:10px;font-size:15px;font-weight:700;cursor:pointer;text-decoration:none;text-align:center;
   box-shadow:0 4px 12px rgba(15,110,86,.28);transition:background .15s}}
 .btn:hover{{background:#0B3B36}}
 .hint{{font-size:11px;color:#A9B5B0;margin-top:18px;text-align:center}}
</style></head><body>
<div class="login"><div class="card">
  <div class="logo">₹</div>
  <h1>{BRAND_NAME}</h1>
  <div class="subtag">{BRAND_TAGLINE}</div>
  <div class="sub">Alternate-Data Credit Assessment for Relationship Managers</div>
  <label>Officer ID</label><input value="officer.demo" />
  <label>Password</label><input type="password" value="••••••••" />
  <a class="btn" href="dashboard.html">Sign in</a>
  <div class="hint">Demo portal · click Sign in to continue</div>
</div>
<div style="position:fixed;bottom:16px;left:0;right:0">
  <div class="createdby" style="color:#CFE3DB">Created by <img src="{LOGO_B64}" alt="TechStaX" class="tslogo" style="opacity:1"/></div>
</div>
</div></body></html>"""


def dashboard_page(rows):
    cards = ""
    for r in rows:
        bc = BAND_COLOR[r["band"]]
        sc = r["composite"]
        scol = "#0F6E56" if sc >= 70 else ("#B4690E" if sc >= 55 else "#A32D2D")
        cards += f"""<a class="approw" href="{r['file']}">
          <div class="apidenti">
            <div class="apavatar" style="background:{bc}1A;color:{bc}">{_initials(r['name'])}</div>
            <div>
              <div class="apname">{r['name']}</div>
              <div class="apmeta">{r['sector']} <span class="apdot">·</span> Tier {r['tier']}</div>
            </div>
          </div>
          <div class="apright">
            <div class="apscorewrap">
              <div class="apscore" style="color:{scol}">{sc:.0f}<span>/100</span></div>
              <div class="apscorelbl">Health score</div>
            </div>
            <div class="apband" style="background:{bc}">BAND {r['band']}</div>
            <div class="apstatus">{r['status']}</div>
            <div class="apchev">›</div>
          </div>
        </a>"""
    n = len(rows)
    approve = sum(1 for r in rows if r["band"] in ("A", "B"))
    review = sum(1 for r in rows if r["band"] == "C")
    decline = sum(1 for r in rows if r["band"] == "D")
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Applications — {BRAND_NAME}</title>
<style>{SHELL_CSS}
 .pagehead{{display:flex;justify-content:space-between;align-items:flex-end;margin-bottom:24px}}
 h2{{font-size:24px;font-weight:700;color:#0B3B36;letter-spacing:-.3px}}
 .subh{{color:#5C6B67;font-size:13.5px;margin-top:4px}}
 .newbtn{{background:#0F6E56;color:#fff;text-decoration:none;font-weight:600;font-size:14px;
   padding:11px 20px;border-radius:10px;box-shadow:0 2px 6px rgba(15,110,86,.25);white-space:nowrap}}
 .newbtn:hover{{background:#0B3B36}}
 .tiles{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-bottom:26px}}
 .tile{{background:#fff;border-radius:14px;padding:18px 20px;box-shadow:0 1px 3px rgba(16,40,34,.06),0 1px 2px rgba(16,40,34,.04)}}
 .tile .n{{font-size:30px;font-weight:800;color:#0B3B36;letter-spacing:-.5px}}
 .tile .l{{font-size:12px;color:#5C6B67;margin-top:3px;font-weight:500}}
 .apnl{{font-size:11px;font-weight:700;color:#8A9591;text-transform:uppercase;letter-spacing:.6px;margin-bottom:12px}}
 .approw{{display:flex;justify-content:space-between;align-items:center;background:#fff;border-radius:14px;
   padding:16px 20px;margin-bottom:11px;text-decoration:none;color:#1A2420;
   box-shadow:0 1px 3px rgba(16,40,34,.06),0 1px 2px rgba(16,40,34,.04);
   transition:transform .1s ease,box-shadow .1s ease;border:1px solid #EDF2F0}}
 .approw:hover{{transform:translateY(-2px);box-shadow:0 8px 22px rgba(16,40,34,.10);border-color:#D9E7E1}}
 .apidenti{{display:flex;align-items:center;gap:14px}}
 .apavatar{{width:44px;height:44px;border-radius:11px;display:flex;align-items:center;justify-content:center;
   font-size:15px;font-weight:800;flex:none}}
 .apname{{font-weight:700;font-size:15.5px;color:#12211C}}
 .apmeta{{font-size:12.5px;color:#6B7A75;margin-top:3px}}
 .apdot{{color:#C4D0CB;margin:0 3px}}
 .apright{{display:flex;align-items:center;gap:22px}}
 .apscorewrap{{text-align:right}}
 .apscore{{font-size:23px;font-weight:800;line-height:1;letter-spacing:-.5px}}
 .apscore span{{font-size:11px;color:#A9B5B0;font-weight:500}}
 .apscorelbl{{font-size:10px;color:#A9B5B0;text-transform:uppercase;letter-spacing:.4px;margin-top:3px}}
 .apband{{color:#fff;font-weight:700;font-size:11.5px;padding:6px 13px;border-radius:999px;letter-spacing:.2px}}
 .apstatus{{font-size:12.5px;color:#5C6B67;width:135px;text-align:right;font-weight:500}}
 .apchev{{color:#C4D0CB;font-size:22px;font-weight:400;margin-left:-6px}}
 .hintbar{{background:#EAF4EF;color:#0B4A3A;font-size:12.5px;padding:11px 16px;border-radius:10px;
   margin-bottom:20px;border:1px solid #D4E9E0}}
</style></head><body>
<div class="topbar">
  <div class="brand"><div class="logomark">₹</div>{BRAND_NAME} <span>· {CONSOLE_ROLE}</span></div>
  <div class="user">officer.demo<div class="avatar">OD</div></div>
</div>
<div class="wrap">
  <div class="pagehead">
    <div>
      <h2>Loan Applications</h2>
      <div class="subh">MSME applications scored from alternate data — click any application to open its Health Card.</div>
    </div>
    <a href="new_application.html" class="newbtn">+ New Application</a>
  </div>
  <div class="tiles">
    <div class="tile"><div class="n">{n}</div><div class="l">Applications</div></div>
    <div class="tile"><div class="n" style="color:#0F6E56">{approve}</div><div class="l">Approvable (A / B)</div></div>
    <div class="tile"><div class="n" style="color:#B4690E">{review}</div><div class="l">Refer / review (C)</div></div>
    <div class="tile"><div class="n" style="color:#A32D2D">{decline}</div><div class="l">Declined / fraud (D)</div></div>
  </div>
  <div class="hintbar">Tip — open <b>Meera Fabrication Works</b> (the inclusion win) and <b>Apex Trading Co.</b> (fraud caught) to see the range.</div>
  <div class="apnl">Applications queue</div>
  {cards}
{_footer_html()}
</div></body></html>"""


def docroom_page(ent):
    """Document room: shows raw documents available BEFORE extraction, then an
    'Extract & Analyse' action that opens the health card."""
    rails = ent["rails"]
    name = ent["name"]
    card_file = name.replace(" ", "_").replace(".", "") + ".html"

    docs = []
    if rails["gst"]:
        docs.append(("GST Returns", "GSTR-1 &amp; GSTR-3B", f"{len(rails['gst']['returns'])} monthly filings", True))
    else:
        docs.append(("GST Returns", "Not registered / below threshold", "not available", False))
    if rails["aa"]:
        docs.append(("Bank Statement", "Account Aggregator feed", f"{len(rails['aa']['transactions'])} transactions · 12 months", True))
    if rails["upi"]:
        docs.append(("UPI Transactions", "Payment history", f"{len(rails['upi']['receipts'])} entries", True))
    if rails["epfo"]:
        docs.append(("EPFO ECR", "Provident-fund filings", f"{len(rails['epfo']['filings'])} monthly ECRs", True))
    else:
        docs.append(("EPFO ECR", "No registered employees", "not available", False))

    doc_cards = ""
    for title, subtitle, meta, present in docs:
        if present:
            doc_cards += f"""<div class="doc present"><div class="docicon">📄</div>
              <div class="docbody"><div class="doctitle">{title}</div>
                <div class="docsub">{subtitle}</div><div class="docmeta">{meta}</div></div>
              <div class="docstat ok">Available</div></div>"""
        else:
            doc_cards += f"""<div class="doc absent"><div class="docicon">—</div>
              <div class="docbody"><div class="doctitle">{title}</div>
                <div class="docsub">{subtitle}</div><div class="docmeta">{meta}</div></div>
              <div class="docstat none">Not on file</div></div>"""

    present_count = sum(1 for d in docs if d[3])
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{name} — Documents</title>
<style>{SHELL_CSS}
 h2{{font-size:20px;color:#0B3B36;margin-bottom:2px}}
 .subh{{color:#5C6B67;font-size:13px;margin-bottom:18px}}
 .crumb{{font-size:12px;color:#5C6B67;margin-bottom:14px}} .crumb a{{color:#0F6E56;text-decoration:none}}
 .stepbar{{display:flex;gap:8px;margin-bottom:20px}}
 .step{{flex:1;padding:10px;border-radius:9px;font-size:12px;text-align:center;font-weight:600}}
 .step.active{{background:#0B3B36;color:#fff}} .step.next{{background:#E1E8E5;color:#8A9591}}
 .doc{{display:flex;align-items:center;gap:14px;background:#fff;border-radius:11px;padding:14px 18px;margin-bottom:10px;
   box-shadow:0 2px 8px rgba(0,0,0,.05)}}
 .doc.absent{{opacity:.6;background:#F7F9F8}}
 .docicon{{font-size:22px;width:30px;text-align:center}}
 .docbody{{flex:1}} .doctitle{{font-weight:700;font-size:14px}} .docsub{{font-size:12px;color:#5C6B67}}
 .docmeta{{font-size:11px;color:#8A9591;margin-top:2px}}
 .docstat{{font-size:12px;font-weight:700;padding:5px 12px;border-radius:999px}}
 .docstat.ok{{background:#E6F2ED;color:#0F6E56}} .docstat.none{{background:#F0E6E6;color:#A32D2D}}
 .extractbar{{margin-top:22px;background:#fff;border-radius:12px;padding:20px;text-align:center;box-shadow:0 2px 8px rgba(0,0,0,.05)}}
 .extractbar p{{color:#5C6B67;font-size:13px;margin-bottom:14px}}
 .extractbtn{{display:inline-block;background:#0F6E56;color:#fff;text-decoration:none;font-weight:700;font-size:15px;
   padding:13px 30px;border-radius:10px}} .extractbtn:hover{{background:#0B3B36}}
</style></head><body>
<div class="topbar">
  <div class="brand"><div class="logomark">₹</div>{BRAND_NAME} <span>· {CONSOLE_ROLE}</span></div>
  <div class="user">officer.demo<div class="avatar">OD</div></div>
</div>
<div class="wrap">
  <div class="crumb"><a href="dashboard.html">Applications</a> › {name}</div>
  <h2>{name}</h2>
  <div class="subh">{ent['metadata']['nature_of_business']} · Tier {ent['metadata']['tier']} · {ent['enterprise_id']}</div>
  <div class="stepbar">
    <div class="step active">1 · Documents on file</div>
    <div class="step next">2 · Extract &amp; analyse</div>
    <div class="step next">3 · Financial Health Card</div>
  </div>
  <div class="subh"><b>{present_count} data source(s) available.</b> These are the raw records the applicant already leaves — no audited financials required.</div>
  {doc_cards}
  <div class="extractbar">
    <p>The engine will read these documents, extract ~30 signals across GST, Bank, UPI and EPFO, and compute the Financial Health Card.</p>
    <a class="extractbtn" href="extract_{name.replace(' ','_').replace('.','')}.html">⚙ Extract &amp; Analyse →</a>
  </div>
{_footer_html()}
</div></body></html>"""


def extract_page(ent):
    """Animated 'extracting…' screen: steps through each rail, then auto-opens the card."""
    rails = ent["rails"]
    name = ent["name"]
    card_file = name.replace(" ", "_").replace(".", "") + ".html"

    # build the step list from documents actually present
    steps = []
    if rails["gst"]:
        steps.append(("Reading GST returns", f"{len(rails['gst']['returns'])} GSTR-1 &amp; GSTR-3B filings"))
    if rails["aa"]:
        steps.append(("Parsing bank statement", f"{len(rails['aa']['transactions'])} transactions across 12 months"))
    if rails["upi"]:
        steps.append(("Analysing UPI network", f"{len(rails['upi']['receipts'])} payment entries"))
    if rails["epfo"]:
        steps.append(("Checking EPFO filings", f"{len(rails['epfo']['filings'])} monthly ECRs"))
    steps.append(("Cross-verifying sources", "reconciling turnover, detecting anomalies"))
    steps.append(("Scoring &amp; calibrating", "5 dimensions · bounded ML refinement · fraud gates"))

    steps_html = ""
    for i, (title, sub) in enumerate(steps):
        steps_html += f"""<div class="estep" id="step{i}">
          <div class="espin" id="spin{i}"></div>
          <div class="etick" id="tick{i}">✓</div>
          <div class="ebody"><div class="etitle">{title}</div><div class="esub">{sub}</div></div>
        </div>"""

    n = len(steps)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Extracting — {name}</title>
<style>{SHELL_CSS}
 .ewrap{{max-width:640px;margin:0 auto;padding:60px 28px}}
 .ehead{{text-align:center;margin-bottom:8px}}
 .ehead h2{{color:#0B3B36;font-size:22px}} .ehead p{{color:#5C6B67;font-size:13px;margin-top:4px}}
 .ebar{{height:8px;background:#E1E8E5;border-radius:4px;margin:24px 0 30px;overflow:hidden}}
 .efill{{height:100%;width:0;background:linear-gradient(90deg,#0F6E56,#2A78D6);border-radius:4px;transition:width .5s ease}}
 .estep{{display:flex;align-items:center;gap:14px;background:#fff;border-radius:11px;padding:14px 18px;margin-bottom:10px;
   box-shadow:0 2px 8px rgba(0,0,0,.05);opacity:.4;transition:opacity .3s}}
 .estep.active{{opacity:1}} .estep.done{{opacity:1}}
 .espin{{width:22px;height:22px;border:3px solid #E1E8E5;border-top-color:#0F6E56;border-radius:50%;display:none}}
 .estep.active .espin{{display:block;animation:spin .7s linear infinite}}
 @keyframes spin{{to{{transform:rotate(360deg)}}}}
 .etick{{width:22px;height:22px;border-radius:50%;background:#0F6E56;color:#fff;display:none;align-items:center;
   justify-content:center;font-size:13px;font-weight:700}}
 .estep.done .etick{{display:flex}}
 .estep .espin,.estep .etick{{flex:none}}
 .ewait{{width:22px;height:22px;border:3px solid #E1E8E5;border-radius:50%;flex:none}}
 .estep.active .ewait,.estep.done .ewait{{display:none}}
 .ebody{{flex:1}} .etitle{{font-weight:700;font-size:14px}} .esub{{font-size:12px;color:#8A9591;margin-top:2px}}
 .edone{{text-align:center;margin-top:24px;opacity:0;transition:opacity .4s}}
 .edone.show{{opacity:1}}
 .edone a{{display:inline-block;background:#0F6E56;color:#fff;text-decoration:none;font-weight:700;padding:12px 28px;border-radius:10px}}
</style></head><body>
<div class="topbar">
  <div class="brand"><div class="logomark">₹</div>{BRAND_NAME} <span>· {CONSOLE_ROLE}</span></div>
  <div class="user">officer.demo<div class="avatar">OD</div></div>
</div>
<div class="ewrap">
  <div class="ehead"><h2>Extracting &amp; Analysing</h2><p>{name} · reading documents and computing the Financial Health Card</p></div>
  <div class="ebar"><div class="efill" id="efill"></div></div>
  {steps_html}
  <div class="edone" id="edone"><a href="{card_file}">View Financial Health Card →</a></div>
  {_footer_html()}
</div>
<script>
  var n = {n};
  var i = 0;
  function tick() {{
    if (i > 0) {{
      var prev = document.getElementById('step'+(i-1));
      prev.classList.remove('active'); prev.classList.add('done');
    }}
    if (i < n) {{
      var cur = document.getElementById('step'+i);
      cur.classList.add('active');
      document.getElementById('efill').style.width = Math.round((i+1)/n*100) + '%';
      i++;
      setTimeout(tick, 750);
    }} else {{
      document.getElementById('edone').classList.add('show');
      // auto-advance to the card after a short pause
      setTimeout(function(){{ window.location.href = '{card_file}'; }}, 900);
    }}
  }}
  // add a 'waiting' dot to each step initially
  for (var k=0;k<n;k++) {{
    var s=document.getElementById('step'+k);
    var w=document.createElement('div'); w.className='ewait';
    s.insertBefore(w, s.firstChild);
  }}
  setTimeout(tick, 400);
</script>
</body></html>"""


def new_application_page():
    """New Application: instructions + download samples + simulated upload -> extraction."""
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>New Application — {BRAND_NAME}</title>
<style>{SHELL_CSS}
 h2{{font-size:20px;color:#0B3B36;margin-bottom:2px}}
 .subh{{color:#5C6B67;font-size:13px;margin-bottom:18px}}
 .crumb{{font-size:12px;color:#5C6B67;margin-bottom:14px}} .crumb a{{color:#0F6E56;text-decoration:none}}
 .instr{{background:#E6F2ED;color:#064236;border-radius:11px;padding:16px 20px;margin-bottom:20px;font-size:13px;line-height:1.6}}
 .instr b{{color:#0B3B36}}
 .instr ol{{margin:8px 0 0 20px}} .instr li{{margin-bottom:4px}}
 .panel{{background:#fff;border-radius:12px;padding:20px;box-shadow:0 2px 8px rgba(0,0,0,.05);margin-bottom:16px}}
 .pnl-title{{font-size:12px;font-weight:700;color:#5C6B67;text-transform:uppercase;letter-spacing:.4px;margin-bottom:12px}}
 .dlrow{{display:flex;gap:12px;flex-wrap:wrap}}
 .dlcard{{flex:1;min-width:230px;border:1px solid #D8E4DF;border-radius:10px;padding:14px}}
 .dlcard .nm{{font-weight:700;font-size:13px}} .dlcard .ds{{font-size:11px;color:#5C6B67;margin:3px 0 10px}}
 .dlbtn{{display:block;background:#EDF5F2;color:#0B3B36;border:1px solid #CFE3DB;border-radius:8px;padding:9px;
   font-size:12px;font-weight:600;text-align:center;text-decoration:none}}
 .dlbtn:hover{{background:#DCEDE6}}
 .uploadbox{{border:2px dashed #C4D3CD;border-radius:11px;padding:30px;text-align:center;color:#8A9591;font-size:13px;cursor:pointer}}
 .uploadbox:hover{{border-color:#0F6E56;color:#0F6E56}}
 .simnote{{font-size:11px;color:#8A9591;margin-top:10px;text-align:center}}
 .pickrow{{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px;justify-content:center}}
 .pick{{background:#0B3B36;color:#fff;text-decoration:none;font-size:12px;font-weight:600;padding:9px 16px;border-radius:8px}}
 .pick:hover{{background:#0F6E56}}
</style></head><body>
<div class="topbar">
  <div class="brand"><div class="logomark">₹</div>{BRAND_NAME} <span>· {CONSOLE_ROLE}</span></div>
  <div class="user">officer.demo<div class="avatar">OD</div></div>
</div>
<div class="wrap">
  <div class="crumb"><a href="dashboard.html">Applications</a> › New Application</div>
  <h2>New Application</h2>
  <div class="subh">Assess a new MSME by submitting its alternate-data documents.</div>

  <div class="instr">
    <b>How it works</b> — In production, the borrower consents via the Account Aggregator and their GST, bank, UPI and EPFO records flow in automatically. To try it here:
    <ol>
      <li>Download one of the sample application documents below.</li>
      <li>Upload it in the box below (or click a sample to load it directly).</li>
      <li>The engine reads the documents, extracts the signals, and produces the Financial Health Card.</li>
    </ol>
  </div>

  <div class="panel">
    <div class="pnl-title">Step 1 · Download a sample application document</div>
    <div class="dlrow">
      <div class="dlcard"><div class="nm">Meera Fabrication Works</div>
        <div class="ds">Genuine thin-file borrower · GST + Bank + UPI</div>
        <a class="dlbtn" href="sample_application_Meera.json" download>⬇ Download sample_application_Meera.json</a></div>
      <div class="dlcard"><div class="nm">Apex Trading Co.</div>
        <div class="ds">Contains fraud signals — see them get caught</div>
        <a class="dlbtn" href="sample_application_Apex.json" download>⬇ Download sample_application_Apex.json</a></div>
    </div>
  </div>

  <div class="panel">
    <div class="pnl-title">Step 2 · Upload the document to assess</div>
    <label class="uploadbox" for="fileup">📎 Drag &amp; drop or click to browse<br>Upload application document (.json)</label>
    <input type="file" id="fileup" accept=".json" style="display:none" onchange="if(this.files.length){{window.location.href='extract_Meera_Fabrication_Works.html'}}">
    <div class="simnote">Demo: uploading routes to the extraction step. Or load a sample directly:</div>
    <div class="pickrow">
      <a class="pick" href="extract_Meera_Fabrication_Works.html">▶ Assess Meera (genuine)</a>
      <a class="pick" href="extract_Apex_Trading_Co.html">▶ Assess Apex (fraud)</a>
    </div>
  </div>
{_footer_html()}
</div></body></html>"""


def main():
    model = train_model(DATA)
    rows = []
    ents = {}
    for fid in FLAGSHIPS:
        ent = json.load(open(os.path.join(DATA, f"{fid}.json")))
        ents[fid] = ent
        rules = score_rules(ent); card = assemble_scorecard(ent, rules, model.adjust(ent))
        status = {"A": "Approve", "B": "Approve w/ guarantee", "C": "Refer to review", "D": "Decline — fraud"}[card["band"]]
        base = ent["name"].replace(" ", "_").replace(".", "")
        rows.append({
            "name": ent["name"], "sector": ent["metadata"]["nature_of_business"],
            "tier": ent["metadata"]["tier"], "requested": ent["metadata"]["requested_loan"],
            "composite": card["composite"], "band": card["band"], "status": status,
            "file": "docs_" + base + ".html",   # dashboard now opens the DOCUMENT ROOM first
        })
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "login.html"), "w").write(login_page())
    open(os.path.join(OUT, "dashboard.html"), "w").write(dashboard_page(rows))
    open(os.path.join(OUT, "new_application.html"), "w").write(new_application_page())
    for fid, ent in ents.items():
        base = ent["name"].replace(" ", "_").replace(".", "")
        open(os.path.join(OUT, "docs_" + base + ".html"), "w").write(docroom_page(ent))
        open(os.path.join(OUT, "extract_" + base + ".html"), "w").write(extract_page(ent))
    # copy demo docs alongside the pages so download links work in the packaged folder
    demo_src = os.path.join(os.path.dirname(__file__), "demo_docs")
    if os.path.isdir(demo_src):
        import shutil
        for fn in os.listdir(demo_src):
            shutil.copy(os.path.join(demo_src, fn), os.path.join(OUT, fn))
    print("Portal built: login -> dashboard (+New Application) -> docs -> extract -> card")


if __name__ == "__main__":
    main()
