"""UPI generator - v3, rich. Now both received AND sent, with realistic VPAs
and a transaction type. Fraud persona injects the circular flow."""
import random
from datetime import date, timedelta
from calibration import BUYER_NAMES, SUPPLIER_NAMES

HANDLES = ["@ybl", "@okhdfcbank", "@okaxis", "@paytm", "@ibl", "@upi"]


def generate_upi(profile, rng):
    n = profile["counterparty_count"]; mt = profile["monthly_turnover"]
    conc = profile["payer_concentration"]; months = 6
    def vpa(name): return name.split()[0].lower() + rng.choice(HANDLES)
    payers = [vpa(rng.choice(BUYER_NAMES)) for _ in range(n)]
    suppliers = [vpa(rng.choice(SUPPLIER_NAMES)) for _ in range(max(3, n//3))]
    receipts = []; start = date(2026, 1, 1)
    ent = profile["gstin"] + "@upi"

    for m in range(months):
        mv = mt * profile["banked_fraction"] * rng.uniform(0.9, 1.1)
        top5, rest = payers[:5], payers[5:]
        tv, rv = mv * conc, mv * (1 - conc)
        for p in top5:
            receipts.append(_r(_d(start, m, rng), p, tv/5/4, rng, "received", "collection"))
        for p in rest:
            receipts.append(_r(_d(start, m, rng), p, rv/max(len(rest),1), rng, "received", "collection"))
        # some outgoing payments to suppliers
        for s in suppliers[:3]:
            receipts.append(_r(_d(start, m, rng), s, mv*0.1, rng, "sent", "payment"))

    if profile.get("inject_cycle"):
        cv = mt * 0.6; c1, c2 = "shellC1@ybl", "shellC2@paytm"; base = date(2026, 5, 1)
        receipts.append(_r(base, ent, cv, rng, "sent", "p2p", to=c1))
        receipts.append(_r(base+timedelta(days=3), c1, cv*0.98, rng, "received", "p2p", to=c2))
        receipts.append(_r(base+timedelta(days=7), c2, cv*0.95, rng, "received", "p2p", to=ent))

    receipts.sort(key=lambda x: x["date"])
    return {"vpa": ent, "receipts": receipts}


def _r(d, cp, amt, rng, direction, ttype, to=None):
    rec = {"date": d.isoformat(), "counterparty": cp,
           "amount": round(amt * rng.uniform(0.7, 1.3), 2),
           "direction": direction, "type": ttype}
    if to: rec["to"] = to
    return rec

def _d(start, m, rng):
    y = start.year + (start.month-1+m)//12; mo = (start.month-1+m)%12+1
    return date(y, mo, rng.randint(1, 28))
