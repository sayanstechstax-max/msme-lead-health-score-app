"""Bank generator - v3, rich. Adds account metadata + derived monthly summary
+ headline metrics, mirroring the BSA Exec Summary and CAM Analysis sheets."""
import random
from datetime import date
from calibration import BUYER_NAMES, SUPPLIER_NAMES

BANKS = [("HDFC Bank Ltd", "HDFC0000123"), ("ICICI Bank Ltd", "ICIC0000456"),
         ("Axis Bank Ltd", "UTIB0001164"), ("Yes Bank Ltd", "YESB0000017"),
         ("State Bank of India", "SBIN0001234")]


def generate_aa(profile, rng):
    months = 12
    bf = profile["banked_fraction"]; mt = profile["monthly_turnover"]
    surplus = profile["surplus_ratio"]; bounce_count = profile["bounce_count"]
    emi = profile.get("emi_monthly", 0); floor = profile["balance_floor_frac"]
    acct_type = profile.get("account_type", "Overdraft / Cash Credit")
    bank, ifsc = rng.choice(BANKS)

    txns = []; balance = mt * 0.5; start = date(2025, 7, 1); sn = 0
    bounce_months = rng.sample(range(months), min(bounce_count, months)) if bounce_count else []
    monthly = []  # derived CAM summary

    for m in range(months):
        mcredit = mt * bf * rng.uniform(0.9, 1.1)
        if profile.get("offseason_months") and m in profile["offseason_months"]:
            mcredit *= 0.55
        cred_val = 0.0; deb_val = 0.0; n_cr = 0; n_db = 0; month_bal = []

        for _ in range(rng.randint(15, 22)):
            amt = round(mcredit / 18 * rng.uniform(0.6, 1.4), 2)
            d = _rd(start, m, rng); balance += amt; buyer = rng.choice(BUYER_NAMES)
            mode = rng.choice(["UPI", "NEFT", "RTGS", "IMPS"]); sn += 1
            txns.append(_t(sn, d, f"{mode} Cr-{buyer[:12]}", "", amt, balance,
                           "Sales Receipt", mode, buyer, _ref(rng)))
            cred_val += amt; n_cr += 1; month_bal.append(balance)

        # target total outflow = credit * (1 - surplus); EMI + GST come OUT of this,
        # so supplier payments fill the remainder
        target_outflow = mcredit * (1 - surplus)
        emi_this = emi if emi > 0 else 0
        gst_this = round(mcredit * 0.05, 2)
        supplier_budget = max(target_outflow - emi_this - gst_this, mcredit * 0.15)
        n_debits = rng.randint(10, 18)
        for _ in range(n_debits):
            amt = round(supplier_budget / n_debits * rng.uniform(0.7, 1.3), 2)
            d = _rd(start, m, rng)
            balance = max(balance - amt, mt * floor * rng.uniform(0.8, 1.2))
            sup = rng.choice(SUPPLIER_NAMES); mode = rng.choice(["UPI", "NEFT", "RTGS", "CHEQUE"]); sn += 1
            txns.append(_t(sn, d, f"{mode} Dr-{sup[:12]}", amt, "", balance,
                           "Supplier Payment", mode, sup, _ref(rng)))
            deb_val += amt; n_db += 1; month_bal.append(balance)

        if emi > 0:
            d = _dd(start, m, 5); balance -= emi; sn += 1
            txns.append(_t(sn, d, "EMI-TERM LOAN", emi, "", balance, "EMI", "NACH", "LOAN ACCOUNT", _ref(rng)))
            deb_val += emi; n_db += 1

        gst_pay = round(mcredit * 0.05, 2); d = _dd(start, m, 20); balance -= gst_pay; sn += 1
        txns.append(_t(sn, d, "GST PMT-CHALLAN", gst_pay, "", balance,
                       "Statutory Payment-Tax", "NEFT", "GST", _ref(rng)))
        deb_val += gst_pay; n_db += 1

        if m in bounce_months:
            d = _dd(start, m, 15); sn += 1
            txns.append(_t(sn, d, "CHQ RETURN-INSUFF FUNDS", 0.0, "", balance,
                           "Cheque Inward", "CHEQUE", "RETURN", _ref(rng)))

        monthly.append({
            "period": f"{start.year + (start.month-1+m)//12}-{(start.month-1+m)%12+1:02d}",
            "no_of_credits": n_cr, "monthly_credit": round(cred_val, 2),
            "no_of_debits": n_db, "monthly_debit": round(deb_val, 2),
            "inward_returns": 1 if m in bounce_months else 0,
            "closing_balance": round(balance, 2),
            "average_balance": round(sum(month_bal) / len(month_bal), 2) if month_bal else 0,
        })

    txns.sort(key=lambda t: t["date"])
    all_bal = [t["balance"] for t in txns]
    all_bal_sorted = sorted(all_bal)
    metrics = {
        "average_balance": round(sum(all_bal) / len(all_bal), 2),
        "balance_floor_p5": round(all_bal_sorted[max(0, len(all_bal_sorted)//20)], 2),
        "total_bounces": len(bounce_months),
        "bounce_pct": round(100 * len(bounce_months) / max(len(txns), 1), 2),
        "emi_count": months if emi > 0 else 0,
        "total_credits": round(sum(m["monthly_credit"] for m in monthly), 2),
        "total_debits": round(sum(m["monthly_debit"] for m in monthly), 2),
    }
    return {
        "account_meta": {
            "bank_name": bank, "ifsc": ifsc,
            "account_number": f"{rng.randint(10**10, 10**11)}",
            "account_type": acct_type,
            "period_from": "2025-07-01", "period_to": "2026-06-30",
            "months_analysed": months,
            "sanction_limit": profile.get("sanction_limit", 0),
        },
        "transactions": txns, "monthly_summary": monthly, "metrics": metrics,
    }


def _t(sn, d, desc, deb, cr, bal, cat, mode, name, ref):
    return {"sn": sn, "date": d.isoformat(), "description": desc, "debit": deb,
            "credit": cr, "balance": round(bal, 2), "category": cat, "mode": mode,
            "name": name, "reference": ref}

def _ref(rng): return f"{rng.randint(100000000, 999999999)}"
def _rd(start, m, rng):
    y = start.year + (start.month-1+m)//12; mo = (start.month-1+m)%12+1
    return date(y, mo, rng.randint(1, 28))
def _dd(start, m, dom):
    y = start.year + (start.month-1+m)//12; mo = (start.month-1+m)%12+1
    return date(y, mo, dom)
