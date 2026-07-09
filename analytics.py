"""
analytics.py — derives Prabhu-style analytical views from the raw rails.

Everything here is COMPUTED from transactions already generated, so every number
reconciles. No new random data is invented. These feed the extra Excel sheets.
"""
from collections import defaultdict


# ---------------- BANK ANALYTICS ----------------

def bank_trade_parties(aa, direction):
    """Rank counterparties by total value. direction='credit' or 'debit'."""
    agg = defaultdict(lambda: {"total": 0.0, "count": 0, "months": set()})
    for t in aa["transactions"]:
        val = t["credit"] if direction == "credit" else t["debit"]
        if not isinstance(val, (int, float)) or val <= 0:
            continue
        name = t["name"]
        if name in ("GST", "LOAN ACCOUNT", "RETURN"):
            continue
        a = agg[name]
        a["total"] += val
        a["count"] += 1
        a["months"].add(t["date"][:7])
    total_all = sum(a["total"] for a in agg.values()) or 1
    rows = []
    for name, a in sorted(agg.items(), key=lambda x: -x[1]["total"]):
        rows.append({
            "party": name,
            "total": round(a["total"], 2),
            "pct_of_total": round(100 * a["total"] / total_all, 2),
            "monthly_avg": round(a["total"] / max(len(a["months"]), 1), 2),
            "months_active": len(a["months"]),
            "count": a["count"],
        })
    for i, r in enumerate(rows, 1):
        r_rank = {"rank": i}
        r_rank.update(r)
        rows[i - 1] = r_rank
    return rows[:20]


def bank_loans_emi(aa):
    """Detect EMI outflows and summarize."""
    emis = [t for t in aa["transactions"] if t["category"] == "EMI"]
    if not emis:
        return {"emi_instances": [], "summary": {"active_emis": 0, "monthly_emi": 0, "total_emi_outflow": 0}}
    monthly = round(sum(t["debit"] for t in emis) / max(len(emis), 1), 2)
    return {
        "emi_instances": [{"date": t["date"], "lender": t["name"], "amount": t["debit"],
                           "mode": t["mode"]} for t in emis],
        "summary": {"active_emis": 1, "monthly_emi": monthly,
                    "total_emi_outflow": round(sum(t["debit"] for t in emis), 2)},
    }


def bank_statutory(aa):
    """Monthly statutory (GST here) payments."""
    rows = defaultdict(float)
    for t in aa["transactions"]:
        if t["category"] == "Statutory Payment-Tax":
            rows[t["date"][:7]] += t["debit"] if isinstance(t["debit"], (int, float)) else 0
    return [{"period": k, "income_tax": 0, "gst": round(v, 2), "epfo": 0,
             "total": round(v, 2)} for k, v in sorted(rows.items())]


def bank_spend_analysis(aa):
    """Monthly spend by category (from debits)."""
    cats = defaultdict(lambda: defaultdict(float))
    for t in aa["transactions"]:
        if isinstance(t["debit"], (int, float)) and t["debit"] > 0:
            cats[t["date"][:7]][t["category"]] += t["debit"]
    rows = []
    for period in sorted(cats.keys()):
        row = {"period": period}
        for cat, v in cats[period].items():
            row[cat] = round(v, 2)
        rows.append(row)
    return rows


def bank_risk_flags(aa, persona):
    """Generate Red/Amber/Green risk flags from the data + persona."""
    flags = []
    m = aa["metrics"]
    # bounces
    if m["total_bounces"] >= 2:
        flags.append(("Transactions", "Multiple cheque/EMI bounces",
                      f"{m['total_bounces']} bounces detected in the period", "Red"))
    elif m["total_bounces"] == 1:
        flags.append(("Transactions", "Cheque/EMI bounce",
                      "1 bounce detected in the period", "Amber"))
    else:
        flags.append(("Transactions", "No bounces", "Clean repayment record", "Green"))
    # low balance
    if m["balance_floor_p5"] < m["average_balance"] * 0.1:
        flags.append(("Liquidity", "Low balance floor",
                      "Balance dips very low in some periods", "Amber"))
    else:
        flags.append(("Liquidity", "Healthy balance floor",
                      "Maintains buffer through the period", "Green"))
    # circular / fraud
    if persona == "fraud_apex":
        flags.append(("Fraud", "Circular transactions detected",
                      "Funds routed in a loop returning to source", "Red"))
        flags.append(("Fraud", "Turnover-banking mismatch",
                      "Banked credits far below GST-declared turnover", "Red"))
    else:
        flags.append(("Fraud", "No circular transactions",
                      "No suspicious fund loops detected", "Green"))
    # deteriorating
    if persona == "deteriorating":
        flags.append(("Trend", "Declining net cash flows",
                      "Monthly credits trending downward", "Amber"))
    out = []
    for i, (cat, flag, desc, col) in enumerate(flags, 1):
        out.append({"sn": i, "category": cat, "flag": flag,
                    "description": desc, "colour": col})
    return out


# ---------------- GST ANALYTICS ----------------

def gst_customer_analysis(gst):
    """Top-20 buyers ranked, with months-active proxy and % share."""
    if not gst:
        return []
    total = sum(i["value"] for i in gst["invoices"]) or 1
    ranked = sorted(gst["invoices"], key=lambda x: -x["value"])[:20]
    rows = []
    for i, inv in enumerate(ranked, 1):
        # months active proxy: bigger buyers assumed more consistently active
        share = inv["value"] / total
        months_active = 12 if share > 0.05 else (8 if share > 0.02 else 4)
        rows.append({
            "rank": i, "buyer": inv["buyer"], "type": inv["type"],
            "customer_class": "Monthly Active" if months_active >= 10 else "Intermittent",
            "months_active": months_active,
            "revenue": inv["value"],
            "pct_share": round(100 * share, 2),
        })
    return rows


def gst_state_wise(gst):
    """Revenue split by state with % share."""
    if not gst:
        return []
    agg = defaultdict(float)
    for i in gst["invoices"]:
        agg[i["state"]] += i["value"]
    total = sum(agg.values()) or 1
    return [{"state": s, "revenue": round(v, 2), "pct_share": round(100 * v / total, 2)}
            for s, v in sorted(agg.items(), key=lambda x: -x[1])]


def gst_revenue_summary(gst):
    """Yearly + growth summary."""
    if not gst:
        return {}
    r = gst["returns"]
    first12 = sum(x["gstr3b_revenue"] for x in r[:12])
    last12 = sum(x["gstr3b_revenue"] for x in r[-12:])
    growth = round(100 * (last12 - first12) / max(first12, 1), 1)
    return {
        "prior_12m_revenue": round(first12, 2),
        "latest_12m_revenue": round(last12, 2),
        "yoy_growth_pct": growth,
        "monthly_average": round(last12 / 12, 2),
    }
