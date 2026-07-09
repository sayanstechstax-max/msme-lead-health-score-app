"""
features.py — compute the scoring signals from an enterprise's data room.

Each function returns a raw signal value (or None if the rail/data is missing).
None signals are dropped and their dimension's weights re-normalize (graceful
degradation). All values reconcile to the same transactions the Excel files show.
"""
from collections import defaultdict
import statistics


# ---------------- D1 · Revenue quality (GST) ----------------

def d1_signals(ent):
    gst = ent["rails"]["gst"]
    if not gst:
        return {}
    returns = gst["returns"]
    n = len(returns)
    on_time = sum(1 for r in returns if r["filed_on_time"])
    filing_punctuality = 100 * on_time / n

    # turnover trend: (last 12m avg vs prior 12m avg)
    if n >= 24:
        prev = statistics.mean(r["gstr3b_revenue"] for r in returns[:12])
        last = statistics.mean(r["gstr3b_revenue"] for r in returns[-12:])
        turnover_trend = (last - prev) / prev if prev else 0
    else:
        turnover_trend = 0

    # volatility: CoV of monthly turnover
    vals = [r["gstr3b_revenue"] for r in returns]
    mean = statistics.mean(vals)
    turnover_volatility = (statistics.pstdev(vals) / mean) if mean else 0

    # customer concentration: top-5 buyers' share
    inv = sorted(gst["invoices"], key=lambda x: -x["value"])
    total = sum(i["value"] for i in inv) or 1
    customer_concentration = sum(i["value"] for i in inv[:5]) / total

    return {
        "filing_punctuality": filing_punctuality,
        "turnover_trend": turnover_trend,
        "turnover_volatility": turnover_volatility,
        "customer_concentration": customer_concentration,
    }


# ---------------- D2 · Cash-flow health (AA bank) ----------------

def d2_signals(ent):
    aa = ent["rails"]["aa"]
    txns = aa["transactions"]
    ms = aa["monthly_summary"]

    # surplus ratio: median monthly (credit - debit)/credit
    ratios = []
    for m in ms:
        c = m["monthly_credit"]
        if c > 0:
            ratios.append((c - m["monthly_debit"]) / c)
    surplus_ratio = statistics.median(ratios) if ratios else 0

    # balance floor days: P5 balance / avg daily outflow
    bals = [t["balance"] for t in txns]
    bals_sorted = sorted(bals)
    p5 = bals_sorted[max(0, len(bals_sorted) // 20)]
    total_debit = sum(t["debit"] for t in txns if isinstance(t["debit"], (int, float)))
    avg_daily_out = total_debit / 365 if total_debit else 1
    balance_floor_days = p5 / avg_daily_out if avg_daily_out else 0

    # bounce incidents
    bounce_incidents = aa["metrics"]["total_bounces"]

    # inflow regularity: avg active credit days per month
    days_by_month = defaultdict(set)
    for t in txns:
        if isinstance(t["credit"], (int, float)) and t["credit"] > 0:
            days_by_month[t["date"][:7]].add(t["date"])
    inflow_regularity = statistics.mean(len(v) for v in days_by_month.values()) if days_by_month else 0

    # emi ratio (for the cap AND as a scored debt-burden signal)
    emi = sum(t["debit"] for t in txns if t["category"] == "EMI" and isinstance(t["debit"], (int, float)))
    total_credit = sum(t["credit"] for t in txns if isinstance(t["credit"], (int, float)))
    emi_ratio = (emi / total_credit) if total_credit else 0

    return {
        "surplus_ratio": surplus_ratio,
        "balance_floor_days": balance_floor_days,
        "bounce_incidents": bounce_incidents,
        "inflow_regularity": inflow_regularity,
        "debt_burden": emi_ratio,   # scored: lower is better (EMI load vs inflows)
        "_emi_ratio": emi_ratio,    # helper for the downward cap
    }


# ---------------- D3 · Network strength (UPI) ----------------

def d3_signals(ent):
    upi = ent["rails"]["upi"]
    recv = [r for r in upi["receipts"] if r["direction"] == "received"]
    if not recv:
        return {}
    parties = defaultdict(float)
    party_counts = defaultdict(int)
    for r in recv:
        parties[r["counterparty"]] += r["amount"]
        party_counts[r["counterparty"]] += 1
    counterparty_count = len(parties)
    total = sum(parties.values()) or 1
    top5 = sorted(parties.values(), reverse=True)[:5]
    payer_concentration = sum(top5) / total
    # receipt frequency: active days per month
    days = defaultdict(set)
    for r in recv:
        days[r["date"][:7]].add(r["date"])
    receipt_frequency = statistics.mean(len(v) for v in days.values()) if days else 0

    # repeat ratio: share of receipts from payers seen more than once (recurring)
    recurring_payers = {cp for cp, c in party_counts.items() if c >= 2}
    recurring_value = sum(parties[cp] for cp in recurring_payers)
    repeat_ratio = recurring_value / total

    # supplier depth: distinct GSTIN suppliers (from GST rail, if present)
    gst = ent["rails"]["gst"]
    supplier_depth = len(gst["suppliers"]) if (gst and gst.get("suppliers")) else 0

    return {
        "counterparty_count": counterparty_count,
        "payer_concentration": payer_concentration,
        "receipt_frequency": receipt_frequency,
        "repeat_ratio": repeat_ratio,
        "supplier_depth": supplier_depth,
    }


# ---------------- D4 · Operational stability (EPFO) ----------------

def d4_signals(ent):
    epfo = ent["rails"]["epfo"]
    if not epfo:
        return {}
    filings = epfo["filings"]
    on_time = sum(1 for f in filings if f["filed_on_time"])
    pf_punctuality = 100 * on_time / len(filings)
    counts = [f["total_members"] for f in filings]
    if len(counts) >= 2 and counts[0]:
        headcount_trend = (counts[-1] - counts[0]) / counts[0]
    else:
        headcount_trend = 0
    # wage-base slope: trend in total contribution base (payroll size) over the period
    wages = [f.get("contribution_base", 0) for f in filings]
    if len(wages) >= 2 and wages[0]:
        wage_base_trend = (wages[-1] - wages[0]) / wages[0]
    else:
        wage_base_trend = 0
    return {
        "pf_punctuality": pf_punctuality,
        "headcount_trend": headcount_trend,
        "wage_base_trend": wage_base_trend,
    }


# ---------------- D5 · Data integrity (cross-source) ----------------

def d5_signals(ent):
    aa = ent["rails"]["aa"]
    gst = ent["rails"]["gst"]
    upi = ent["rails"]["upi"]

    # reconciliation: banked business credits / GST declared turnover
    if gst:
        declared = gst["declared_annual_turnover"]
        banked = sum(t["credit"] for t in aa["transactions"]
                     if isinstance(t["credit"], (int, float)) and t["category"] == "Sales Receipt")
        reconciliation_ratio = min(banked / declared, 1.2) if declared else 1.0
    else:
        reconciliation_ratio = None   # no GST to reconcile against (Tier 3)

    # circular flow share: value in detected loops / total receipts
    recv_total = sum(r["amount"] for r in upi["receipts"] if r["direction"] == "received") or 1
    cycle_value = 0
    ent_vpa = upi["vpa"]
    # simple cycle detection: money sent from enterprise that returns via 'to' chain
    sent = [r for r in upi["receipts"] if r.get("to")]
    if sent:
        # if any chain returns to the enterprise, count the initial sent value
        returns_to_ent = any(r.get("to") == ent_vpa for r in sent)
        if returns_to_ent:
            cycle_value = max((r["amount"] for r in sent if r["direction"] == "sent"), default=0)
    circular_flow_share = cycle_value / recv_total

    # velocity anomaly: last-month receipts vs prior average
    by_month = defaultdict(float)
    for r in upi["receipts"]:
        if r["direction"] == "received":
            by_month[r["date"][:7]] += r["amount"]
    months = sorted(by_month)
    if len(months) >= 2:
        last = by_month[months[-1]]
        prior_avg = statistics.mean(by_month[m] for m in months[:-1])
        velocity_anomaly = (last / prior_avg) if prior_avg else 1.0
    else:
        velocity_anomaly = 1.0

    sig = {
        "circular_flow_share": circular_flow_share,
        "velocity_anomaly": velocity_anomaly,
    }
    if reconciliation_ratio is not None:
        sig["reconciliation_ratio"] = reconciliation_ratio
    return sig


def all_signals(ent):
    """Compute every dimension's signals. Returns {D1:{...},...}."""
    return {
        "D1": d1_signals(ent),
        "D2": d2_signals(ent),
        "D3": d3_signals(ent),
        "D4": d4_signals(ent),
        "D5": d5_signals(ent),
    }
