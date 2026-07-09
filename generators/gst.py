"""GST rail generator - v3, rich. Adds tax splits, suppliers, filing summary."""
import random
from datetime import date, timedelta
from calibration import BUYER_NAMES, SUPPLIER_NAMES

STATES = ["Maharashtra", "Gujarat", "Karnataka", "Tamil Nadu", "Delhi", "West Bengal"]


def generate_gst(profile, rng):
    months = 24
    base = profile["monthly_turnover"]
    growth = profile["turnover_growth"]
    seasonality = profile["seasonality"]
    on_time_rate = profile["gst_on_time_rate"]
    gap = profile.get("gstr1_3b_gap", 0.01)
    returns = []
    start = date(2024, 7, 1)
    sp = [1.0, 0.9, 0.95, 1.1, 1.15, 1.05, 0.9, 0.85, 1.0, 1.2, 1.25, 1.1]
    late = 0
    for m in range(months):
        trend = base * ((1 + growth) ** (m / 12.0))
        season = 1 + seasonality * (sp[m % 12] - 1.0)
        gstr1 = round(trend * season * rng.uniform(0.94, 1.06), 2)
        gstr3b = round(gstr1 * (1 - gap * rng.uniform(0.5, 1.5)), 2)
        taxable = round(gstr3b * 0.98, 2)
        igst = round(taxable * 0.09, 2); cgst = round(taxable * 0.045, 2); sgst = cgst
        due = _due(start, m)
        on_time = rng.random() < on_time_rate
        if not on_time:
            late += 1
        delay = rng.randint(5, 40) if not on_time else -rng.randint(0, 5)
        returns.append({
            "period": _period(start, m), "gstr1_revenue": gstr1, "gstr3b_revenue": gstr3b,
            "difference": round(gstr1 - gstr3b, 2), "taxable_value": taxable,
            "igst": igst, "cgst": cgst, "sgst": sgst,
            "due_date": due.isoformat(),
            "filed_date": (due + timedelta(days=delay)).isoformat(), "filed_on_time": on_time,
        })
    invoices = _invoices(profile, returns, rng)
    suppliers = _suppliers(profile, returns, rng)
    declared_annual = round(sum(r["gstr3b_revenue"] for r in returns[-12:]), 2)
    filing_summary = {
        "returns_filed": months, "filed_on_time": months - late, "filed_late": late,
        "on_time_pct": round(100 * (months - late) / months, 1), "nil_returns": 0,
    }
    return {"gstin": profile["gstin"], "pan": profile["gstin"][2:12],
            "returns": returns, "invoices": invoices, "suppliers": suppliers,
            "filing_summary": filing_summary, "declared_annual_turnover": declared_annual}


def _invoices(profile, returns, rng):
    ly = sum(r["gstr3b_revenue"] for r in returns[-12:])
    conc = profile["customer_concentration"]
    n = max(5, profile["counterparty_count"])
    buyers = [f"{rng.choice(BUYER_NAMES)} #{i}" for i in range(n)]
    inv = []; top5, rest = buyers[:5], buyers[5:]
    tv, rv = ly * conc, ly * (1 - conc)
    for b in top5:
        inv.append({"buyer": b, "value": round(tv / 5, 2), "type": "B2B", "state": rng.choice(STATES)})
    for b in rest:
        inv.append({"buyer": b, "value": round(rv / max(len(rest), 1), 2),
                    "type": "B2B" if rng.random() < profile["b2b_share"] else "B2C",
                    "state": rng.choice(STATES)})
    return inv


def _suppliers(profile, returns, rng):
    ly = sum(r["gstr3b_revenue"] for r in returns[-12:]) * 0.6
    n = max(3, min(len(SUPPLIER_NAMES), profile["counterparty_count"] // 3))
    sup = [SUPPLIER_NAMES[i] for i in range(n)]
    return [{"supplier": s, "value": round(ly / n, 2), "state": rng.choice(STATES)} for s in sup]


def _due(start, m):
    y = start.year + (start.month - 1 + m + 1) // 12
    mo = (start.month - 1 + m + 1) % 12 + 1
    return date(y, mo, 20)

def _period(start, m):
    y = start.year + (start.month - 1 + m) // 12
    mo = (start.month - 1 + m) % 12 + 1
    return f"{y}-{mo:02d}"
