"""
build_card_html.py — richer, zero-install Financial Health Card (HTML per business).
    python build_card_html.py  ->  data_room/cards/<Name>.html + index.html

Sections: headline score + radar (full dimension names) · dimension breakdown ·
observed cash-flow chart · key figures · observations · product suggestion ·
expandable "How this score is built" explainer. Generic branding.
"""
import os, json, math
from scorer import score_rules, PARAMS
from ml_layer import train_model
from decision import assemble_scorecard
from insights import (key_figures, build_context, observations, product_suggestions,
                      cashflow_view, dimension_breakdown, DIM_META,
                      peer_benchmark, build_peer_set, counterparty_network,
                      credit_appraisal)

DATA = os.path.join(os.path.dirname(__file__), "data")
OUT = os.path.join(os.path.dirname(__file__), "data_room", "cards")

# TechStaX logo embedded as base64 so it travels with the standalone card HTML
import base64 as _b64
_logo_path = os.path.join(os.path.dirname(__file__), "assets", "techstax_logo.png")
try:
    LOGO_B64 = "data:image/png;base64," + _b64.b64encode(open(_logo_path, "rb").read()).decode()
except Exception:
    LOGO_B64 = ""

BRAND_NAME = "MSME Lead &amp; Health Score"

DIM_ORDER = ["D1","D2","D3","D4","D5"]
DIM_SHORT = {"D1":"Revenue","D2":"Cash-flow","D3":"Network","D4":"Operations","D5":"Integrity"}
BAND_COLOR = {"A":"#0F6E56","B":"#2A78D6","C":"#B4690E","D":"#A32D2D"}
BAND_TEXT = {"A":"Approve at requested limit","B":"Approve — CGTMSE guarantee structure",
             "C":"Starter limit — review at 6 months","D":"Decline — refer to fraud review"}
TAG_COLOR = {"STRENGTH":"#0F6E56","WATCH":"#B4690E","RISK":"#A32D2D","ACTION":"#A32D2D","NOTE":"#5C6B67"}


def radar_svg(sub):
    dims = DIM_ORDER; cx, cy, R = 160, 150, 105; n = len(dims)
    def pt(i, r):
        a = -math.pi/2 + i*2*math.pi/n
        return (cx + r*math.cos(a), cy + r*math.sin(a))
    grid = "".join(f'<polygon points="{" ".join(f"{pt(i,R*ring)[0]:.1f},{pt(i,R*ring)[1]:.1f}" for i in range(n))}" fill="none" stroke="#E1E8E5"/>' for ring in [.25,.5,.75,1])
    axes = "".join(f'<line x1="{cx}" y1="{cy}" x2="{pt(i,R)[0]:.1f}" y2="{pt(i,R)[1]:.1f}" stroke="#E1E8E5"/>' for i in range(n))
    labels = ""
    for i,d in enumerate(dims):
        lx,ly = pt(i,R+20); present = d in sub
        col = "#1F2A28" if present else "#AEB9B5"
        val = f'{sub[d]:.0f}' if present else '—'
        labels += f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="10.5" text-anchor="middle" fill="{col}">{DIM_SHORT[d]}<tspan x="{lx:.1f}" dy="13" font-weight="700">{val}</tspan></text>'
    poly = [pt(i, R*(sub.get(d,0)/100)) for i,d in enumerate(dims)]
    pp = " ".join(f"{x:.1f},{y:.1f}" for x,y in poly)
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="#0F6E56"/>' for (x,y),d in zip(poly,dims) if d in sub)
    return f'<svg viewBox="0 0 320 300" width="300" height="290">{grid}{axes}<polygon points="{pp}" fill="#0F6E56" fill-opacity="0.15" stroke="#0F6E56" stroke-width="2"/>{dots}{labels}</svg>'


def cashflow_svg(rows):
    """Simple inflow/outflow bars + balance line."""
    W, H, pad = 620, 200, 30
    n = len(rows)
    maxv = max(max(r["inflow"], r["outflow"]) for r in rows) or 1
    bw = (W - 2*pad) / n / 2.4
    bars = ""
    for i, r in enumerate(rows):
        x = pad + i*(W-2*pad)/n
        ih = (r["inflow"]/maxv)*(H-2*pad)
        oh = (r["outflow"]/maxv)*(H-2*pad)
        bars += f'<rect x="{x:.1f}" y="{H-pad-ih:.1f}" width="{bw:.1f}" height="{ih:.1f}" fill="#0F6E56" opacity="0.85"/>'
        bars += f'<rect x="{x+bw:.1f}" y="{H-pad-oh:.1f}" width="{bw:.1f}" height="{oh:.1f}" fill="#B4690E" opacity="0.7"/>'
        mth = r["period"][5:]
        bars += f'<text x="{x+bw:.1f}" y="{H-pad+12:.1f}" font-size="8" text-anchor="middle" fill="#8A9591">{mth}</text>'
    # balance line
    bmax = max(r["closing_balance"] for r in rows) or 1
    pts = " ".join(f'{pad + i*(W-2*pad)/n + bw:.1f},{H-pad-(r["closing_balance"]/bmax)*(H-2*pad):.1f}' for i,r in enumerate(rows))
    line = f'<polyline points="{pts}" fill="none" stroke="#2A78D6" stroke-width="2"/>'
    return f'<svg viewBox="0 0 {W} {H}" width="100%" height="{H}">{bars}{line}</svg>'


def scoring_explainer():
    dims = "".join(f'<li><b>{DIM_META[d][0]}</b> (from {DIM_META[d][1]}) — {DIM_META[d][2]}.</li>' for d in DIM_ORDER)
    return f'''<details class="explain"><summary>How this score is built ▾</summary>
      <div class="explainbody">
        <p><b>Step 1 — Signals.</b> ~30 signals are extracted from the four data rails (GST, Bank, UPI, EPFO).</p>
        <p><b>Step 2 — Normalise.</b> Each signal is mapped to a 0–100 score using published anchor points, so every score is reproducible by hand.</p>
        <p><b>Step 3 — Five dimensions.</b> Signals combine into five dimension scores:</p>
        <ul>{dims}</ul>
        <p><b>Step 4 — Composite.</b> Dimensions are weighted by data tier into one composite score. A bounded ML layer (±5) refines it using early-warning proxies.</p>
        <p><b>Step 5 — Gates & decision.</b> Fraud gates (turnover reconciliation, circular-flow, velocity) can cap the score and force a decline. The final band (A–D) drives the decision and product suggestion.</p>
        <p class="editnote">All weights, anchors, gates and rules live in editable config files — the bank's risk team can re-tune the model without code changes.</p>
      </div></details>'''


def benchmark_html(bm):
    """Horizontal comparison: this borrower vs peer median per dimension."""
    rows = ""
    for dim in ["D1","D2","D3","D4","D5"]:
        if dim not in bm:
            continue
        b = bm[dim]; name = DIM_META[dim][0]
        up = b["delta"] >= 0
        col = "#0F6E56" if up else "#A32D2D"
        arrow = "▲" if up else "▼"
        rows += f'''<div class="bmrow">
          <span class="bmname">{name}</span>
          <div class="bmtrack">
            <div class="bmpeer" style="left:{b['peer_median']}%"></div>
            <div class="bmdot" style="left:{b['score']}%;background:{col}"></div>
          </div>
          <span class="bmval">{b['score']:.0f}<span class="bmpct" style="color:{col}"> {arrow}{abs(b['delta']):.0f} · {b['percentile']}th</span></span>
        </div>'''
    return f'''<div class="bmwrap">{rows}
      <div class="bmlegend"><span class="bmpeer-legend"></span>peer median &nbsp;·&nbsp; <span class="bmdot-legend"></span>this business &nbsp;·&nbsp; percentile vs 200+ MSMEs</div></div>'''


def network_svg(net):
    """Radial network: self in centre, customers around, fraud loop highlighted."""
    W, H = 620, 300; cx, cy = W/2, H/2
    self_node = next(n for n in net["nodes"] if n["type"] == "self")
    others = [n for n in net["nodes"] if n["type"] != "self"]
    import math
    positions = {self_node["id"]: (cx, cy)}
    n = len(others)
    for i, node in enumerate(others):
        ang = -math.pi/2 + i*2*math.pi/max(n,1)
        r = 115 if node["type"] == "shell" else 100
        positions[node["id"]] = (cx + r*math.cos(ang), cy + r*math.sin(ang))
    # edges
    edge_svg = ""
    for e in net["edges"]:
        if e["src"] not in positions or e["dst"] not in positions:
            continue
        x1,y1 = positions[e["src"]]; x2,y2 = positions[e["dst"]]
        if e["fraud"]:
            edge_svg += f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="#A32D2D" stroke-width="2.5" stroke-dasharray="5,3" marker-end="url(#arrowred)"/>'
        else:
            edge_svg += f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="#B8CFC7" stroke-width="1.5" marker-end="url(#arrow)"/>'
    # nodes
    node_svg = ""
    for node in net["nodes"]:
        x,y = positions[node["id"]]
        if node["type"] == "self":
            node_svg += f'<circle cx="{x:.0f}" cy="{y:.0f}" r="30" fill="#0B3B36"/><text x="{x:.0f}" y="{y:.0f}" font-size="9" fill="#fff" text-anchor="middle" dy="3" font-weight="700">BUSINESS</text>'
        elif node["type"] == "shell":
            node_svg += f'<circle cx="{x:.0f}" cy="{y:.0f}" r="22" fill="#FCEBEB" stroke="#A32D2D" stroke-width="2"/><text x="{x:.0f}" y="{y:.0f}" font-size="8" fill="#A32D2D" text-anchor="middle" dy="3">{node["id"][:8]}</text>'
        else:
            node_svg += f'<circle cx="{x:.0f}" cy="{y:.0f}" r="20" fill="#E6F2ED" stroke="#0F6E56"/><text x="{x:.0f}" y="{y:.0f}" font-size="7.5" fill="#1F2A28" text-anchor="middle" dy="3">{node["id"][:9]}</text>'
    defs = '''<defs>
      <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L7,3 L0,6" fill="#B8CFC7"/></marker>
      <marker id="arrowred" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L7,3 L0,6" fill="#A32D2D"/></marker>
    </defs>'''
    warn = '<text x="10" y="20" font-size="12" fill="#A32D2D" font-weight="700">⚠ Circular fund loop detected</text>' if net["has_fraud_loop"] else ''
    return f'<svg viewBox="0 0 {W} {H}" width="100%" height="{H}">{defs}{edge_svg}{node_svg}{warn}</svg>'


def appraisal_panel(ent):
    """Banking-grade credit appraisal panel — Nayak WC limit, DSCR, FOIR, verdict."""
    a = credit_appraisal(ent)
    serv_col = "#0F6E56" if a["serviceable"] else "#A32D2D"
    dscr_col = "#0F6E56" if (a["dscr"] and a["dscr"] >= 1.25) else ("#B4690E" if (a["dscr"] and a["dscr"] >= 1.0) else "#A32D2D")
    dscr_txt = f'{a["dscr"]:.2f}' if a["dscr"] is not None else "n/a"
    foir_txt = f'{a["foir"]:.1f}%' if a["foir"] is not None else "n/a"

    def money(v): return f"Rs {v:,.0f}"

    rec_vs_req = ""
    if a["recommended_limit"] < a["requested_limit"]:
        rec_vs_req = f' <span style="color:#B4690E;font-size:11px">(below requested {money(a["requested_limit"])})</span>'

    return f'''<div style="padding:8px 28px 16px">
      <div class="sec">Credit Appraisal (indicative · standard RBI / Nayak methods)</div>
      <div class="apgrid">
        <div class="apbox"><div class="aplab">Assessed turnover</div><div class="apval">{money(a["assessed_turnover"])}</div></div>
        <div class="apbox"><div class="aplab">Working-capital limit (Nayak 20%)</div><div class="apval">{money(a["nayak_wc_limit"])}</div></div>
        <div class="apbox"><div class="aplab">Drawing power</div><div class="apval">{money(a["drawing_power"])}</div></div>
        <div class="apbox"><div class="aplab">Annual cash surplus</div><div class="apval">{money(a["annual_surplus"])}</div></div>
        <div class="apbox"><div class="aplab">DSCR</div><div class="apval" style="color:{dscr_col}">{dscr_txt}</div><div class="apsub">≥1.25 preferred</div></div>
        <div class="apbox"><div class="aplab">FOIR (obligations/income)</div><div class="apval">{foir_txt}</div></div>
      </div>
      <div class="aprec">
        <div><span class="aplab">Recommended limit</span>
          <span class="apbig" style="color:{serv_col}">{money(a["recommended_limit"])}</span>{rec_vs_req}</div>
        <div class="apverdict" style="background:{serv_col}">{a["verdict"]}</div>
      </div>
      <details class="apref">
        <summary>How these figures are calculated ▾</summary>
        <div class="aprefbody">
          <div class="apr"><b>Assessed turnover</b> = lower of GST-declared turnover and (banked credits × 1.15) — anchored to demonstrable banking. <span class="apnum">= {money(a["assessed_turnover"])}</span></div>
          <div class="apr"><b>Projected turnover</b> = assessed turnover × 1.10 (modest growth). <span class="apnum">= {money(a["projected_turnover"])}</span></div>
          <div class="apr"><b>Working-capital limit (Nayak / turnover method)</b> = 20% of projected turnover; borrower brings 5% margin, working-capital gap is 25%. <span class="apnum">= {money(a["nayak_wc_limit"])}</span></div>
          <div class="apr"><b>Drawing power</b> = min(Nayak limit, avg bank balance × 3 + 5% of banked credits). <span class="apnum">= {money(a["drawing_power"])}</span></div>
          <div class="apr"><b>Annual cash surplus</b> = sum of monthly (credits − debits) from the bank statement. <span class="apnum">= {money(a["annual_surplus"])}</span></div>
          <div class="apr"><b>Total debt service</b> = existing EMI ({money(a["existing_emi_annual"])}/yr) + proposed facility EMI ({money(a["proposed_debt_service"])}/yr, @11% × 5yr). <span class="apnum">= {money(a["total_debt_service"])}</span></div>
          <div class="apr"><b>DSCR</b> = annual cash surplus ÷ total debt service. Bank prefers ≥ 1.25. <span class="apnum">= {dscr_txt}</span></div>
          <div class="apr"><b>FOIR</b> = total debt service ÷ income (banked credits) × 100. <span class="apnum">= {foir_txt}</span></div>
          <div class="apr"><b>Recommended limit</b> = min(Nayak limit, limit serviceable at DSCR 1.25, requested amount). <span class="apnum">= {money(a["recommended_limit"])}</span></div>
          <div class="apr"><b>Verdict</b> = serviceable if DSCR ≥ 1.25 and recommended ≥ 80% of requested; reduced-limit if DSCR ≥ 1.0; else not serviceable.</div>
          <p class="editnote" style="margin-top:8px">Indicative appraisal using standard RBI / Nayak-Committee methods. The bank applies its own policy margins, haircuts and interest assumptions.</p>
        </div>
      </details>
    </div>'''


def model_panel(ent, model):
    """Professional model-risk panel: calibrated PD, SHAP-style drivers, validation."""
    ex = model.explain(ent)
    v = model.validation
    pd_pct = ex["pd"] * 100
    base_pct = ex["base_rate"] * 100
    pd_col = "#A32D2D" if pd_pct > base_pct else "#0F6E56"
    drivers = ""
    for label, contrib in ex["drivers"]:
        up = contrib > 0
        col = "#A32D2D" if up else "#0F6E56"
        arrow = "▲ raises" if up else "▼ lowers"
        drivers += f'<div class="drv"><span>{label}</span><span style="color:{col}">{arrow} risk</span></div>'
    iv_rows = ""
    for label, iv, strength in model.iv_table()[:6]:
        iv_rows += f'<div class="ivrow"><span>{label}</span><span>{iv:.3f}</span><span class="ivs">{strength}</span></div>'
    return f'''<details class="explain">
      <summary>Model risk &amp; Validation ▾</summary>
      <div class="explainbody">
        <div class="mrgrid">
          <div class="mrbox"><div class="mrlab">Calibrated Probability of Default</div>
            <div class="mrpd" style="color:{pd_col}">{pd_pct:.1f}%</div>
            <div class="mrsub">population base rate {base_pct:.0f}% · bounded nudge applied {ex["nudge"]:+.1f}</div>
          </div>
          <div class="mrbox"><div class="mrlab">Model validation pack</div>
            <div class="mrmetrics">
              <span><b>AUC</b> {v["auc"]}</span><span><b>Gini</b> {v["gini"]}</span>
              <span><b>KS</b> {v["ks"]}</span>
            </div>
            <div class="mrsub">trained {v["n_train"]} · tested {v["n_test"]} synthetic borrowers</div>
          </div>
        </div>
        <div class="mrcols">
          <div><div class="mrlab">Why this PD (SHAP-style attribution)</div>{drivers}</div>
          <div><div class="mrlab">Feature power (Information Value)</div>{iv_rows}</div>
        </div>
        <p class="editnote">Pipeline: Weight-of-Evidence features → gradient-boosted PD model → isotonic calibration → SHAP-style reason codes → validation (AUC/Gini/KS/PSI). Trained on synthetic data with proxy default labels — the machinery is production-grade; real calibration on the bank's default history is the POC step. The model only nudges the rules-based score within ±5.</p>
      </div></details>'''


def card_html(ent, card, ctx, rules, peers, model=None):
    band = card["band"]; bc = BAND_COLOR[band]
    figs = key_figures(ent); obs = observations(ctx); prods = product_suggestions(ctx)
    breakdown = dimension_breakdown(rules, card)
    cf_rows, cf_sum = cashflow_view(ent)
    bm = peer_benchmark(card["sub_scores"], peers)
    net = counterparty_network(ent)

    figs_html = ""
    for label,val,tag in figs:
        fraud = label.strip().startswith("Declared") and "only" in str(val)
        vcol = "#A32D2D" if fraud else "#1F2A28"
        figs_html += f'<div class="fig"><span class="figlab">{label.strip()}</span><span class="figval" style="color:{vcol}">{val}</span></div>'

    bd_html = ""
    for b in breakdown:
        sc = f'{b["score"]:.0f}' if b["score"] is not None else "—"
        scol = bc if b["score"] is not None else "#AEB9B5"
        drivers = " · ".join(b["drivers"]) if b["drivers"] else ("not available for this tier")
        pct = b["score"] if b["score"] is not None else 0
        bd_html += f'''<div class="bdrow">
          <div class="bdhead"><span class="bdname">{b["name"]}</span><span class="bdsrc">{b["source"]}</span><span class="bdscore" style="color:{scol}">{sc}</span></div>
          <div class="bdbar"><div class="bdfill" style="width:{pct}%;background:{bc}"></div></div>
          <div class="bddrv">{drivers}</div>
        </div>'''

    obs_html = "".join(f'<div class="obs"><span class="tag" style="background:{TAG_COLOR[t]}">{t}</span><span>{note}</span></div>' for t,note in obs)
    prod_html = "".join(f'<div class="prod"><div class="prodname">{p}</div><div class="prodrat">{rat}</div></div>' for p,rat in prods)

    ml = card.get("ml_adjustment")
    ml_html = f'<div class="ml">ML refinement: Cash-flow {ml["before"]:.0f} → {ml["after"]:.0f} <span>({ml["adjustment"]:+.1f}, bounded ±5)</span></div>' if ml else ""
    gates_html = f'<div class="gates">⚠ FRAUD GATES: {", ".join(card["gates_fired"])}</div>' if card["gates_fired"] else ""
    reasons = "".join(f"<li>{r}</li>" for r in card["reason_codes"][:5])

    cf_class = "pos" if cf_sum["net_surplus"] >= 0 else "neg"

    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><title>{ent["name"]} — Health Card</title>
<style>
 *{{box-sizing:border-box;margin:0;padding:0}}
 body{{font-family:'Segoe UI',Arial,sans-serif;background:#F2F6F4;color:#1F2A28;padding:24px}}
 .card{{max-width:1080px;margin:0 auto;background:#fff;border-radius:16px;overflow:hidden;box-shadow:0 4px 24px rgba(0,0,0,.08)}}
 .head{{background:#0B3B36;color:#fff;padding:20px 28px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px}}
 .head h1{{font-size:22px}} .head .sub{{color:#9FD4BE;font-size:13px;margin-top:4px}}
 .bandbadge{{padding:8px 18px;border-radius:999px;color:#fff;font-weight:700;font-size:15px;background:{bc}}}
 .body{{display:grid;grid-template-columns:330px 1fr}}
 .left{{padding:24px;border-right:1px solid #EEF3F1;text-align:center}}
 .composite{{font-size:52px;font-weight:800;color:{bc};line-height:1}}
 .compsub{{color:#5C6B67;font-size:13px;margin:6px 0 12px}}
 .conf{{display:inline-block;background:#E6F2ED;color:#0F6E56;font-size:12px;padding:3px 12px;border-radius:999px;margin-bottom:10px}}
 .right{{padding:24px}}
 .sec{{font-size:12px;font-weight:700;color:#5C6B67;text-transform:uppercase;letter-spacing:.5px;margin:0 0 10px}}
 .block{{margin-bottom:22px}}
 .fig{{display:flex;gap:8px;padding:6px 0;border-bottom:1px solid #F2F6F4;font-size:13px}}
 .figlab{{flex:1;color:#5C6B67}} .figval{{font-weight:700}}
 .obs{{display:flex;gap:8px;align-items:flex-start;margin-bottom:8px;font-size:13px}}
 .tag{{color:#fff;font-size:10px;font-weight:700;padding:2px 8px;border-radius:6px;white-space:nowrap;margin-top:1px}}
 .prod{{background:#F7FAF9;border:1px solid #E1E8E5;border-radius:10px;padding:12px 14px;margin-bottom:10px}}
 .prodname{{font-weight:700;color:#0F6E56;font-size:14px}} .prodrat{{font-size:12px;color:#5C6B67;margin-top:4px}}
 .ml{{font-size:12px;color:#2A78D6;margin-top:8px}} .ml span{{color:#5C6B67}}
 .gates{{background:#FCEBEB;color:#A32D2D;font-weight:700;font-size:13px;padding:10px 14px;border-radius:8px;margin-bottom:14px}}
 .reasons{{font-size:13px;color:#3A4744;margin:4px 0 0 18px}} .reasons li{{margin-bottom:4px}}
 .bdrow{{margin-bottom:12px}}
 .bdhead{{display:flex;align-items:baseline;gap:8px}}
 .bdname{{font-weight:600;font-size:13px}} .bdsrc{{font-size:10px;color:#8A9591;background:#EEF3F1;padding:1px 6px;border-radius:5px}}
 .bdscore{{margin-left:auto;font-weight:800;font-size:15px}}
 .bdbar{{height:6px;background:#EEF3F1;border-radius:3px;margin:5px 0 3px;overflow:hidden}}
 .bdfill{{height:100%;border-radius:3px}}
 .bddrv{{font-size:11px;color:#8A9591}}
 .cfsum{{display:flex;gap:16px;font-size:13px;margin-bottom:10px;flex-wrap:wrap}}
 .cfsum b{{font-size:16px}} .pos{{color:#0F6E56}} .neg{{color:#A32D2D}}
 .cflegend{{font-size:11px;color:#8A9591;margin-top:4px}}
 .cflegend span{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:middle}}
 .bmwrap{{margin-bottom:6px}}
 .bmrow{{display:flex;align-items:center;gap:10px;margin-bottom:9px;font-size:12px}}
 .bmname{{width:130px;color:#3A4744;font-weight:600}}
 .bmtrack{{flex:1;height:8px;background:#EEF3F1;border-radius:4px;position:relative}}
 .bmpeer{{position:absolute;top:-3px;width:2px;height:14px;background:#8A9591;transform:translateX(-1px)}}
 .bmdot{{position:absolute;top:-2px;width:12px;height:12px;border-radius:50%;transform:translateX(-6px)}}
 .bmval{{width:120px;text-align:right;font-weight:700}}
 .bmpct{{font-size:10px;font-weight:600}}
 .bmlegend{{font-size:10px;color:#8A9591;margin-top:8px}}
 .bmpeer-legend{{display:inline-block;width:2px;height:11px;background:#8A9591;vertical-align:middle;margin-right:3px}}
 .bmdot-legend{{display:inline-block;width:9px;height:9px;border-radius:50%;background:#0F6E56;vertical-align:middle;margin-right:3px}}
 details.explain{{margin:0 28px 20px;border:1px solid #E1E8E5;border-radius:10px;padding:4px 0}}
 details.explain summary{{cursor:pointer;font-weight:700;color:#0F6E56;padding:10px 16px;font-size:14px}}
 .explainbody{{padding:4px 20px 16px;font-size:13px;color:#3A4744;line-height:1.5}}
 .explainbody p{{margin-bottom:8px}} .explainbody ul{{margin:6px 0 10px 20px}} .explainbody li{{margin-bottom:4px}}
 .editnote{{background:#E6F2ED;color:#064236;padding:8px 12px;border-radius:8px;font-style:italic}}
 .mrgrid{{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:14px}}
 .mrbox{{background:#F7FAF9;border:1px solid #E1E8E5;border-radius:10px;padding:12px 14px}}
 .mrlab{{font-size:11px;font-weight:700;color:#5C6B67;text-transform:uppercase;letter-spacing:.4px;margin-bottom:6px}}
 .mrpd{{font-size:30px;font-weight:800}}
 .mrsub{{font-size:11px;color:#8A9591;margin-top:4px}}
 .mrmetrics{{display:flex;gap:16px;font-size:15px}} .mrmetrics b{{color:#0F6E56}}
 .mrcols{{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin:6px 0 12px}}
 .drv,.ivrow{{display:flex;justify-content:space-between;font-size:12px;padding:4px 0;border-bottom:1px solid #F2F6F4}}
 .ivs{{color:#8A9591;width:70px;text-align:right}}
 .foot{{padding:18px 28px;background:#F7FAF9;color:#8A9591;font-size:11px;text-align:center;border-top:1px solid #EEF3F1}}
 .footbrand{{font-weight:700;color:#0B3B36;font-size:12px}}
 .footsub{{margin-top:3px}}
 .footby{{display:flex;align-items:center;justify-content:center;gap:7px;margin-top:10px;font-size:12px;color:#8A9591}}
 .footlogo{{height:20px;width:auto;vertical-align:middle;opacity:.92}}
 .apgrid{{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:12px}}
 .apbox{{background:#F7FAF9;border:1px solid #E1E8E5;border-radius:9px;padding:10px 12px}}
 .aplab{{font-size:10px;font-weight:700;color:#5C6B67;text-transform:uppercase;letter-spacing:.3px}}
 .apval{{font-size:17px;font-weight:800;margin-top:3px}}
 .apsub{{font-size:9px;color:#8A9591}}
 .aprec{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;background:#EDF5F2;border-radius:10px;padding:12px 16px}}
 .apbig{{font-size:22px;font-weight:800;margin-left:8px}}
 .apverdict{{color:#fff;font-weight:700;font-size:12px;padding:8px 14px;border-radius:8px}}
 details.apref{{margin-top:10px;border:1px solid #E1E8E5;border-radius:9px}}
 details.apref summary{{cursor:pointer;font-weight:700;color:#0F6E56;padding:9px 14px;font-size:13px}}
 .aprefbody{{padding:4px 16px 12px;font-size:12px;color:#3A4744;line-height:1.5}}
 .apr{{padding:5px 0;border-bottom:1px solid #F2F6F4}}
 .apnum{{color:#0F6E56;font-weight:700;white-space:nowrap}}
</style></head><body>
<div class="card">
  <div class="head">
    <div><h1>{ent["name"]}</h1><div class="sub">{ent["metadata"]["nature_of_business"]} · Tier {ent["metadata"]["tier"]} · {ent["enterprise_id"]}</div></div>
    <div style="display:flex;align-items:center;gap:14px">
      <a href="docs_{ent['name'].replace(' ','_').replace('.','')}.html" style="color:#9FD4BE;text-decoration:none;font-size:13px">← Documents</a>
      <div class="bandbadge">BAND {band}</div>
    </div>
  </div>
  <div class="body">
    <div class="left">
      <div class="composite">{card["composite"]:.0f}</div>
      <div class="compsub">Composite Health Score / 100</div>
      <div class="conf">{card["confidence"]} confidence</div>
      {radar_svg(card["sub_scores"])}
      {ml_html}
    </div>
    <div class="right">
      {gates_html}
      <div class="block"><div class="sec">Decision</div>
        <div style="font-size:15px;font-weight:600;color:{bc}">{BAND_TEXT[band]}</div>
        <ul class="reasons">{reasons}</ul>
      </div>
      <div class="block"><div class="sec">Dimension Breakdown</div>{bd_html}</div>
    </div>
  </div>

  <div style="padding:0 28px 8px"><div class="sec">Observed Cash-flow (12 months, from bank data)</div>
    <div class="cfsum">
      <div>Total inflow <b class="pos">Rs {cf_sum["total_inflow"]:,.0f}</b></div>
      <div>Total outflow <b>Rs {cf_sum["total_outflow"]:,.0f}</b></div>
      <div>Net surplus <b class="{cf_class}">Rs {cf_sum["net_surplus"]:,.0f}</b></div>
      <div>Positive months <b>{cf_sum["positive_months"]}/{cf_sum["total_months"]}</b></div>
    </div>
    {cashflow_svg(cf_rows)}
    <div class="cflegend"><span style="background:#0F6E56"></span>Inflow&nbsp;&nbsp;<span style="background:#B4690E"></span>Outflow&nbsp;&nbsp;<span style="background:#2A78D6"></span>Closing balance</div>
  </div>

  <div style="padding:8px 28px"><div class="sec">How this business compares to peers</div>
    {benchmark_html(bm)}
  </div>

  <div style="padding:8px 28px 4px"><div class="sec">Payment Network {'· fraud loop highlighted' if net['has_fraud_loop'] else ''}</div>
    <div style="background:#FAFCFB;border:1px solid #EEF3F1;border-radius:10px;padding:8px">{network_svg(net)}</div>
  </div>

  <div class="body" style="grid-template-columns:1fr 1fr;border-top:1px solid #EEF3F1;margin-top:14px">
    <div style="padding:24px;border-right:1px solid #EEF3F1">
      <div class="sec">Key Extracted Figures</div>{figs_html}
    </div>
    <div style="padding:24px">
      <div class="block"><div class="sec">Observations</div>{obs_html}</div>
      <div><div class="sec">Product Suggestion</div>{prod_html}</div>
    </div>
  </div>

  {appraisal_panel(ent)}

  {scoring_explainer()}
  {model_panel(ent, model) if model else ""}
  <div class="foot">
    <div class="footbrand">{BRAND_NAME} · Soft Appraisal Portal</div>
    <div class="footsub">Alternate-Data Credit Assessment · GST · Bank · UPI · EPFO · synthetic data</div>
    <div class="footby">Created by <img src="{LOGO_B64}" alt="TechStaX" class="footlogo"/></div>
  </div>
</div></body></html>'''


def main():
    os.makedirs(OUT, exist_ok=True)
    model = train_model(DATA)
    peers = build_peer_set(DATA)
    flagships = ["27AASUN1234A1Z5","19AAXPM4521F1ZQ","07AAPRA3344T1ZL","29AALAK7788K1ZP","24AAAPX9900Q1ZR"]
    links = []
    for fid in flagships:
        ent = json.load(open(os.path.join(DATA, f"{fid}.json")))
        rules = score_rules(ent); card = assemble_scorecard(ent, rules, model.adjust(ent))
        ctx = build_context(ent, rules, card)
        html = card_html(ent, card, ctx, rules, peers, model)
        fname = ent["name"].replace(" ","_").replace(".","") + ".html"
        open(os.path.join(OUT, fname), "w").write(html)
        links.append((ent["name"], f"Band {card['band']} · {card['composite']:.0f}", fname))
    linkhtml = "".join(f'<a href="{f}"><b>{n}</b><span>{s}</span></a>' for n,s,f in links)
    idx = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><title>Health Cards</title>
    <style>body{{font-family:'Segoe UI',Arial;background:#F2F6F4;padding:40px}}h1{{color:#0B3B36}}
    a{{display:flex;justify-content:space-between;background:#fff;padding:16px 20px;margin:10px 0;border-radius:10px;
    text-decoration:none;color:#1F2A28;box-shadow:0 2px 8px rgba(0,0,0,.05);max-width:520px}}a span{{color:#5C6B67}}</style>
    </head><body><h1>MSME Financial Health Cards</h1><p style="color:#5C6B67;margin-bottom:20px">Click a business to open its card.</p>{linkhtml}</body></html>'''
    open(os.path.join(OUT, "index.html"), "w").write(idx)
    print(f"Rich cards written to {OUT}/ (open index.html)")


if __name__ == "__main__":
    main()
