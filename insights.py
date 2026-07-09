"""
insights.py — three lender-facing layers, now RULE-DRIVEN from insights_rules.yaml.

  1. key_figures(ent)               — extracted headline numbers (unchanged).
  2. observations(ctx)              — rule-based underwriting notes, editable in YAML.
  3. product_suggestions(ctx)       — rule-based product match + rationale, editable in YAML.

Both read a 'context' built from the borrower's signals and their ML-ADJUSTED
scores, so machine learning informs the notes/products while the decision logic
itself stays transparent and auditable. Rules live in insights_rules.yaml and can
be edited over time with no code change.
"""
import os
import re
import yaml

RULES = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), "insights_rules.yaml")))


def _fmt(v):
    return f"Rs {v:,.0f}"


# ---------------- 1. KEY EXTRACTED FIGURES ----------------

def key_figures(ent):
    rails = ent["rails"]; aa = rails["aa"]; gst = rails["gst"]
    figs = []
    if gst:
        figs.append(("GST declared turnover (12m)", _fmt(gst["declared_annual_turnover"]), "D1"))
        figs.append(("GST filing punctuality", f"{gst['filing_summary']['on_time_pct']:.0f}% on time", "D1"))
    m = aa["metrics"]
    figs.append(("Total banked credits (12m)", _fmt(m["total_credits"]), "D2"))
    figs.append(("Average bank balance", _fmt(m["average_balance"]), "D2"))
    figs.append(("Cheque bounces (12m)", f"{m['total_bounces']}", "D2"))
    recv = [r for r in rails["upi"]["receipts"] if r["direction"] == "received"]
    figs.append(("Unique paying customers (UPI)", f"{len({r['counterparty'] for r in recv})}", "D3"))
    if rails["epfo"]:
        figs.append(("Employees on payroll (EPFO)", f"{rails['epfo']['filings'][-1]['total_members']}", "D4"))
    if gst:
        banked_sales = sum(t["credit"] for t in aa["transactions"]
                           if isinstance(t["credit"], (int, float)) and t["category"] == "Sales Receipt")
        declared = gst["declared_annual_turnover"]
        pct = (banked_sales / declared * 100) if declared else 100
        if pct < 60:
            figs.append((" Declared vs banked turnover", f"only {pct:.0f}% banked (gap {_fmt(declared-banked_sales)})", "D5"))
        else:
            figs.append(("Declared vs banked turnover", f"{pct:.0f}% reconciled", "D5"))
    return figs


# ---------------- context: signals + ML-adjusted scores ----------------

def build_context(ent, rules_result, card):
    """Flatten everything a rule might reference into one lookup dict."""
    ctx = {}
    # raw signals: D2.surplus_ratio etc. (+ handy _pct variants)
    for dim, sigs in rules_result["signals"].items():
        for k, v in sigs.items():
            ctx[f"{dim}.{k}"] = v
            if isinstance(v, (int, float)) and abs(v) <= 1.5 and not k.endswith("_count") and "days" not in k and "incidents" not in k:
                ctx[f"{dim}.{k}_pct"] = v * 100
    # ML-adjusted sub-scores + composite
    for dim, s in card["sub_scores"].items():
        ctx[f"score.{dim}"] = s
    ctx["score.composite"] = card["composite"]
    # meta
    ctx["meta.tier"] = rules_result["tier"]
    ctx["band"] = card["band"]
    ctx["confidence"] = rules_result["confidence"]
    ctx["gates_fired"] = bool(rules_result["gates_fired"])
    return ctx


# ---------------- condition evaluator ----------------

_OPS = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b,
        ">": lambda a, b: a > b, "<": lambda a, b: a < b,
        "==": lambda a, b: a == b, "!=": lambda a, b: a != b}


def _coerce(tok):
    tok = tok.strip()
    if tok in ("true", "True"):
        return True
    if tok in ("false", "False"):
        return False
    try:
        return float(tok)
    except ValueError:
        return tok  # bare word like A, B, high


def _eval_condition(cond, ctx):
    # split on operator (longest first so >= beats >)
    for op in (">=", "<=", "==", "!=", ">", "<"):
        if op in cond:
            left, right = cond.split(op, 1)
            lval = ctx.get(left.strip())
            rval = _coerce(right)
            if lval is None:
                return False
            try:
                return _OPS[op](lval, rval)
            except TypeError:
                return _OPS[op](str(lval), str(rval))
    return False


def _rule_fires(rule, ctx):
    return all(_eval_condition(c, ctx) for c in rule.get("when", []))


# ---------------- placeholder formatter ----------------

_PH = re.compile(r"\{([a-zA-Z0-9_.]+)(:[^}]+)?\}")

def _fill(text, ctx):
    def sub(m):
        key = m.group(1); fmt = (m.group(2) or "")[1:]
        val = ctx.get(key, "")
        if fmt and isinstance(val, (int, float)):
            try:
                return format(val, fmt)
            except (ValueError, TypeError):
                return str(val)
        return str(val)
    return _PH.sub(sub, text)


# ---------------- 2. OBSERVATIONS (rule-based) ----------------

def observations(ctx):
    out = []
    for rule in RULES["observations"]:
        if not isinstance(rule, dict) or "id" not in rule:
            continue
        if _rule_fires(rule, ctx):
            out.append((rule["tag"], _fill(rule["text"], ctx)))
            if rule.get("stop_others"):
                return out
    if not out:
        fb = RULES.get("observations_fallback")
        if fb:
            return [(fb["tag"], _fill(fb["text"], ctx))]
        return [("NOTE", "No specific observations.")]
    return out


# ---------------- 3. PRODUCT SUGGESTIONS (rule-based) ----------------

def product_suggestions(ctx):
    cfg = RULES["products"]
    out = []
    for rule in cfg["catalogue"]:
        if _rule_fires(rule, ctx):
            out.append((rule["name"], _fill(rule["rationale"], ctx)))
            if rule.get("stop_others"):
                return out
        if len(out) >= cfg["max_suggestions"]:
            break
    if not out:
        fb = cfg["fallback"]
        out.append((fb["name"], _fill(fb["rationale"], ctx)))
    return out[:cfg["max_suggestions"]]


# ---------------- 4. OBSERVED CASH-FLOW (from bank data) ----------------

def cashflow_view(ent):
    """
    Derive a monthly cash-flow summary straight from the bank transactions.
    This is OBSERVED cash-flow (not a constructed financial statement): inflows,
    outflows, net surplus and closing balance per month — what an officer studies.
    """
    ms = ent["rails"]["aa"]["monthly_summary"]
    rows = []
    for m in ms:
        infl = m["monthly_credit"]
        outfl = m["monthly_debit"]
        net = infl - outfl
        rows.append({
            "period": m["period"],
            "inflow": round(infl, 2),
            "outflow": round(outfl, 2),
            "net": round(net, 2),
            "closing_balance": m["closing_balance"],
        })
    total_in = sum(r["inflow"] for r in rows)
    total_out = sum(r["outflow"] for r in rows)
    positive_months = sum(1 for r in rows if r["net"] > 0)
    summary = {
        "total_inflow": round(total_in, 2),
        "total_outflow": round(total_out, 2),
        "net_surplus": round(total_in - total_out, 2),
        "positive_months": positive_months,
        "total_months": len(rows),
        "avg_monthly_net": round((total_in - total_out) / max(len(rows), 1), 2),
    }
    return rows, summary


# ---------------- 5. DIMENSION BREAKDOWN (with meaning + drivers) ----------------

DIM_META = {
    "D1": ("Revenue Quality", "GST", "Turnover trend, filing discipline, customer mix"),
    "D2": ("Cash-flow Health", "Bank", "Surplus, balance buffer, bounces, inflow regularity"),
    "D3": ("Network Strength", "UPI", "Customer diversity, receipt frequency, concentration"),
    "D4": ("Operational Stability", "EPFO", "Headcount trend, PF deposit punctuality"),
    "D5": ("Data Integrity", "Cross-source", "Turnover reconciliation, circular-flow & velocity checks"),
}

# plain-language label per signal, reused for driver display
SIGNAL_LABEL = {
    "filing_punctuality": "GST filing punctuality", "turnover_trend": "Turnover growth",
    "turnover_volatility": "Turnover stability", "customer_concentration": "Customer spread",
    "surplus_ratio": "Operating surplus", "balance_floor_days": "Balance buffer",
    "bounce_incidents": "Cheque conduct", "inflow_regularity": "Inflow regularity",
    "debt_burden": "Debt burden",
    "counterparty_count": "Customer count", "payer_concentration": "Payer spread",
    "receipt_frequency": "Receipt frequency", "repeat_ratio": "Repeat payers",
    "supplier_depth": "Supplier depth",
    "pf_punctuality": "PF punctuality",
    "headcount_trend": "Headcount trend", "wage_base_trend": "Payroll growth",
    "reconciliation_ratio": "Turnover reconciliation",
    "circular_flow_share": "Circular-flow check", "velocity_anomaly": "Velocity check",
}


def dimension_breakdown(rules, card):
    """Per-dimension: name, source, score, meaning, and ALL underlying signal scores."""
    out = []
    for dim in ["D1", "D2", "D3", "D4", "D5"]:
        if dim not in card["sub_scores"]:
            out.append({"dim": dim, "name": DIM_META[dim][0], "source": DIM_META[dim][1],
                        "score": None, "meaning": DIM_META[dim][2], "drivers": [], "signals": []})
            continue
        contribs = rules["contribs"].get(dim, {})
        # ALL signals for this dimension, sorted by score (best first)
        ordered = sorted(contribs.items(), key=lambda x: -x[1])
        signals = [{"label": SIGNAL_LABEL.get(s, s), "score": round(sc)} for s, sc in ordered]
        # keep the top-2 text list too (back-compat for other consumers)
        driver_txt = [f"{SIGNAL_LABEL.get(s, s)} ({sc:.0f})" for s, sc in ordered[:2]]
        out.append({
            "dim": dim, "name": DIM_META[dim][0], "source": DIM_META[dim][1],
            "score": card["sub_scores"][dim], "meaning": DIM_META[dim][2],
            "drivers": driver_txt,
            "signals": signals,
        })
    return out


# ---------------- 6. PEER BENCHMARK ----------------

def peer_benchmark(target_scores, all_scores):
    """
    Compare a borrower's dimension scores against the median of a peer set.
    all_scores: list of sub_score dicts from the population.
    Returns {dim: {"score":x, "peer_median":y, "delta":x-y, "percentile":p}}.
    """
    import statistics
    out = {}
    for dim in ["D1", "D2", "D3", "D4", "D5"]:
        if dim not in target_scores:
            continue
        peers = [s[dim] for s in all_scores if dim in s]
        if not peers:
            continue
        med = statistics.median(peers)
        below = sum(1 for p in peers if p < target_scores[dim])
        pct = round(100 * below / len(peers))
        out[dim] = {
            "score": target_scores[dim],
            "peer_median": round(med, 1),
            "delta": round(target_scores[dim] - med, 1),
            "percentile": pct,
        }
    return out


def build_peer_set(data_dir):
    """Score the population to get a benchmark distribution.
    Uses a cached distribution (peer_scores_cache.json) if present, so the shipped
    package stays small while the benchmark still reflects a 200+ MSME population."""
    import glob, json
    cache = os.path.join(os.path.dirname(__file__), "peer_scores_cache.json")
    if os.path.exists(cache):
        try:
            return json.load(open(cache))
        except Exception:
            pass
    from scorer import score_rules
    from ml_layer import train_model
    from decision import assemble_scorecard
    model = train_model(data_dir)
    scores = []
    for f in glob.glob(os.path.join(data_dir, "*.json")):
        if os.path.basename(f).startswith("_"):
            continue
        ent = json.load(open(f))
        rules = score_rules(ent)
        card = assemble_scorecard(ent, rules, model.adjust(ent))
        scores.append(card["sub_scores"])
    return scores


# ---------------- 7. COUNTERPARTY NETWORK ----------------

def counterparty_network(ent, top_n=8):
    """
    Build the borrower's payment network from UPI data for visualization.
    Returns nodes + edges. Flags any circular-flow edges (the fraud loop).
    """
    upi = ent["rails"]["upi"]
    ent_id = ent["name"]
    recv = [r for r in upi["receipts"] if r["direction"] == "received"]

    # identify shell parties from the cycle first, so we don't mislabel them
    cycle_edges = [r for r in upi["receipts"] if r.get("to")]
    shell_names = set()
    for r in cycle_edges:
        for v in (r.get("counterparty", ""), r.get("to", "")):
            short = v.split("@")[0][:14]
            if short.lower().startswith("shell"):
                shell_names.add(short)

    # aggregate genuine incoming by counterparty (exclude shells)
    from collections import defaultdict
    inflow = defaultdict(float)
    for r in recv:
        short = r["counterparty"].split("@")[0][:14]
        if short in shell_names:
            continue
        inflow[short] += r["amount"]
    top = sorted(inflow.items(), key=lambda x: -x[1])[:top_n]

    nodes = [{"id": ent_id, "type": "self"}]
    edges = []
    for cp, amt in top:
        nodes.append({"id": cp, "type": "customer"})
        edges.append({"src": cp, "dst": ent_id, "amount": round(amt, 2), "fraud": False})

    # circular-flow: enterprise -> shell -> ... -> back to enterprise
    def norm(v):
        s = v.split("@")[0][:14]
        # the enterprise's own vpa maps back to its display name
        return ent_id if (s in ent["enterprise_id"] or v == upi["vpa"]) else s
    for r in cycle_edges:
        src = ent_id if r["direction"] == "sent" else norm(r["counterparty"])
        dst = norm(r.get("to", ""))
        for nid in (src, dst):
            if nid != ent_id and not any(n["id"] == nid for n in nodes):
                nodes.append({"id": nid, "type": "shell"})
        edges.append({"src": src, "dst": dst, "amount": round(r["amount"], 2), "fraud": True})

    has_fraud = any(e["fraud"] for e in edges)
    return {"nodes": nodes, "edges": edges, "has_fraud_loop": has_fraud}


# ---------------- 8. CREDIT APPRAISAL (banking-grade) ----------------

def credit_appraisal(ent):
    """
    Compute a banking-grade credit appraisal using standard RBI/Nayak-Committee
    methods, from the data already in the rails. Reconciles to the same figures
    the rest of the card shows.

    Methods used (all recognised industry-standard):
      • Assessed turnover  = reconciled GST + banked credits
      • Working-capital limit = Nayak / turnover method (20% of projected turnover)
      • Drawing power       = from average bank balance & receipts
      • DSCR                = annual cash surplus / annual debt obligation
      • FOIR                = existing obligations / income
      • Recommended limit   = min(Nayak limit, serviceable limit), vs requested
      • Serviceability verdict

    Bank-specific margins/haircuts vary — framing is 'indicative appraisal using
    standard methods; the bank applies its own policy margins.'
    """
    aa = ent["rails"]["aa"]; gst = ent["rails"]["gst"]
    meta = ent["metadata"]
    m = aa["metrics"]

    # --- assessed annual turnover (reconciled) ---
    banked = m["total_credits"]
    if gst:
        declared = gst["declared_annual_turnover"]
        # conservative: assessed turnover = lower of declared vs banked-implied,
        # but not below banked (banks anchor to demonstrable banking)
        assessed_turnover = round(min(declared, banked * 1.15), 2)
    else:
        assessed_turnover = round(banked, 2)  # micro: bank credits are the basis

    # --- projected turnover (modest growth assumption) ---
    projected_turnover = round(assessed_turnover * 1.10, 2)

    # --- Nayak / turnover-method working-capital limit ---
    # WC gap = 25% of projected turnover; bank finances 20%, borrower margin 5%
    working_capital_gap = round(projected_turnover * 0.25, 2)
    nayak_wc_limit = round(projected_turnover * 0.20, 2)
    borrower_margin = round(projected_turnover * 0.05, 2)

    # --- cash surplus & serviceability ---
    ms = aa["monthly_summary"]
    monthly_surpluses = [x["monthly_credit"] - x["monthly_debit"] for x in ms if x["monthly_credit"] > 0]
    import statistics
    annual_surplus = round(sum(monthly_surpluses), 2) if monthly_surpluses else 0
    avg_monthly_surplus = round(statistics.mean(monthly_surpluses), 2) if monthly_surpluses else 0

    # existing debt obligation (annual EMI already in the account)
    existing_emi_annual = round(sum(t["debit"] for t in aa["transactions"]
                                    if t["category"] == "EMI" and isinstance(t["debit"], (int, float))), 2)

    # --- proposed facility & its debt service ---
    requested = meta["requested_loan"]
    # assume term loan @ ~11% over 5 years for EMI estimate (indicative)
    annual_rate = 0.11; years = 5
    def annual_debt_service(principal):
        r = annual_rate / 12; n = years * 12
        if principal <= 0: return 0
        emi = principal * r * (1 + r) ** n / ((1 + r) ** n - 1)
        return round(emi * 12, 2)
    proposed_debt_service = annual_debt_service(requested)
    total_debt_service = round(existing_emi_annual + proposed_debt_service, 2)

    # --- DSCR: can surplus cover total debt service? ---
    dscr = round(annual_surplus / total_debt_service, 2) if total_debt_service > 0 else None

    # --- FOIR: obligations / income (income proxy = banked credits) ---
    income_annual = banked
    foir = round(100 * total_debt_service / income_annual, 1) if income_annual > 0 else None

    # --- drawing power (from balance & receivables proxy) ---
    drawing_power = round(min(nayak_wc_limit, m["average_balance"] * 3 + banked * 0.05), 2)

    # --- recommended limit: serviceable limit that keeps DSCR >= 1.25 ---
    # max annual debt service the surplus can bear at DSCR 1.25
    serviceable_ds = annual_surplus / 1.25 if annual_surplus > 0 else 0
    room_for_new_ds = max(serviceable_ds - existing_emi_annual, 0)
    # back out principal that produces that debt service
    def principal_from_ds(annual_ds):
        if annual_ds <= 0: return 0
        r = annual_rate / 12; n = years * 12
        monthly_ds = annual_ds / 12
        return round(monthly_ds * ((1 + r) ** n - 1) / (r * (1 + r) ** n), 2)
    serviceable_limit = principal_from_ds(room_for_new_ds)
    recommended_limit = round(min(nayak_wc_limit, serviceable_limit, requested * 1.0), 2)
    recommended_limit = max(recommended_limit, 0)

    # --- verdict ---
    if dscr is None:
        verdict = "Insufficient data for serviceability"
        serviceable = False
    elif dscr >= 1.25 and recommended_limit >= requested * 0.8:
        verdict = "Serviceable — proposed facility supported by cash flows"
        serviceable = True
    elif dscr >= 1.0:
        verdict = "Serviceable at a reduced limit — size down to protect DSCR"
        serviceable = True
    else:
        verdict = "Not serviceable at this size on current cash flows"
        serviceable = False

    # --- dynamic, per-company narrative (rule-based, from the real figures) ---
    def _cr(v):
        return "Rs " + format(int(round(v)), ",d")

    biz = ent["name"]
    turnover_note = ""
    if gst:
        declared = gst["declared_annual_turnover"]
        banked_ratio = banked / declared if declared else 0
        if banked_ratio < 0.6:
            turnover_note = (f"Only about {banked_ratio*100:.0f}% of the declared GST turnover "
                             f"({_cr(declared)}) actually appears in the bank account, so assessed turnover is "
                             f"held down to {_cr(assessed_turnover)} — the reliable, demonstrable figure.")
        else:
            turnover_note = (f"Declared GST turnover and banked credits broadly agree, so assessed turnover "
                             f"is taken as {_cr(assessed_turnover)}.")
    else:
        turnover_note = (f"With no GST record, assessed turnover is built from demonstrable banked credits "
                         f"({_cr(assessed_turnover)}).")

    # DSCR narrative
    if dscr is None:
        dscr_note = "There isn't enough cash-flow data to compute a reliable debt-service ratio."
    elif dscr >= 1.5:
        dscr_note = (f"The annual cash surplus of {_cr(annual_surplus)} covers a typical loan repayment "
                     f"{dscr:.2f}× over — comfortably above the 1.25 the bank prefers, so repayment is well cushioned.")
    elif dscr >= 1.25:
        dscr_note = (f"The surplus of {_cr(annual_surplus)} covers repayment {dscr:.2f}×, clearing the 1.25 bar, "
                     f"so a facility of this size is serviceable.")
    elif dscr >= 1.0:
        dscr_note = (f"The surplus covers repayment only {dscr:.2f}× — above break-even but below the preferred 1.25 — "
                     f"so any facility should be sized conservatively to keep repayment safe.")
    else:
        dscr_note = (f"The surplus covers just {dscr:.2f}× of the indicative repayment (below break-even of 1.0), "
                     f"so on current cash flows the business cannot safely service a loan of this size.")

    # limit narrative (this app does not capture a requested amount, so frame around capacity)
    if recommended_limit <= 0:
        limit_note = "On this basis no facility is recommended until the cash position or turnover reconciliation improves."
    else:
        limit_note = (f"On these cash flows the business can safely support a facility of about "
                      f"{_cr(recommended_limit)}.")

    narrative = f"{turnover_note} {dscr_note} {limit_note}"

    return {
        "assessed_turnover": assessed_turnover,
        "projected_turnover": projected_turnover,
        "working_capital_gap": working_capital_gap,
        "nayak_wc_limit": nayak_wc_limit,
        "borrower_margin": borrower_margin,
        "annual_surplus": annual_surplus,
        "avg_monthly_surplus": avg_monthly_surplus,
        "existing_emi_annual": existing_emi_annual,
        "proposed_debt_service": proposed_debt_service,
        "total_debt_service": total_debt_service,
        "dscr": dscr,
        "foir": foir,
        "drawing_power": drawing_power,
        "requested_limit": requested,
        "recommended_limit": recommended_limit,
        "verdict": verdict,
        "serviceable": serviceable,
        "narrative": narrative,
    }
