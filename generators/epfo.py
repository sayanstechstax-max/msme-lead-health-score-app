"""EPFO generator - v4, ECR-statement format matching the real upload.
Produces member-level monthly rows: Gross/EPF/EPS/EDLI wages, EE/ER shares,
pension, NCP days - plus the establishment header block."""
import random
from datetime import date, timedelta

FIRST = ["RAJESH","PRIYA","AMIT","SNEHA","MOHAMMED","DEEPIKA","VIKRAM","ANJALI",
         "SURESH","KAVITA","ARUN","NEHA","RAVI","POOJA","SANJAY","MEENA","KIRAN",
         "DIVYA","MANOJ","SWATI","GANESH","REKHA","NITIN","ASHA"]
LAST = ["SHARMA","MENON","RATHORE","PATEL","KHAN","REDDY","NAIR","GUPTA","IYER",
        "JOSHI","PRAKASH","AGARWAL","DESAI","PILLAI","VERMA","SINGH","RAO","BOSE"]
MONTHS = ["JUL","AUG","SEP","OCT","NOV","DEC","JAN","FEB","MAR","APR","MAY","JUN"]


def generate_epfo(profile, rng):
    if not profile.get("has_epfo"):
        return None
    months = 12
    hc = profile["headcount"]
    trend = profile["headcount_trend"]
    on_time = profile["pf_on_time_rate"]
    wage = profile["avg_wage"]

    # a stable roster of members; count drifts with trend
    roster = [f"{rng.choice(FIRST)} {rng.choice(LAST)}" for _ in range(hc * 2 + 10)]
    uan_base = rng.randint(100400000000, 100500000000)
    est_id = "MH" + str(rng.randint(10000, 99999)) + "000"

    filings = []
    start_year = 2025
    for m in range(months):
        h = max(1, round(hc * ((1 + trend) ** (m / 12.0)) + rng.randint(-1, 1)))
        members = []
        total = {"gross": 0, "epf": 0, "eps": 0, "edli": 0, "ee": 0, "er": 0, "pension": 0}
        for i in range(h):
            gross = int(wage * rng.uniform(0.7, 2.2) / 500) * 500
            epf_wage = min(gross, int(gross * 0.58 / 500) * 500)
            eps_wage = min(15000, epf_wage)
            edli_wage = eps_wage
            ee = round(epf_wage * 0.12)
            pension = round(eps_wage * 0.0833)
            er = ee - pension
            ncp = rng.choice([0, 0, 0, 0, 0, 2, 4]) if rng.random() < 0.15 else 0
            members.append({
                "sno": i + 1, "member_name": roster[i], "uan": str(uan_base + i),
                "gross_wages": gross, "epf_wages": epf_wage, "eps_wages": eps_wage,
                "edli_wages": edli_wage, "ee_share": ee, "er_share": er,
                "pension": pension, "ncp_days": ncp,
            })
            total["gross"] += gross; total["epf"] += epf_wage; total["eps"] += eps_wage
            total["edli"] += edli_wage; total["ee"] += ee; total["er"] += er
            total["pension"] += pension

        mon = MONTHS[m]
        yr = start_year + (1 if m >= 6 else 0)
        wage_month = f"{mon}-{yr}"
        due = date(yr, ((m + 7 - 1) % 12) + 1, 15)
        on_t = rng.random() < on_time
        upload = due - timedelta(days=rng.randint(1, 8)) if on_t else due + timedelta(days=rng.randint(1, 20))
        crn = f"MH/BAN/{est_id[2:7]}/ECR/{mon}{yr}"
        filings.append({
            "wage_month": wage_month,
            "establishment_id": est_id,
            "establishment_name": profile["name"].upper(),
            "address": profile.get("address", "Plot 12, MIDC Industrial Area, Maharashtra - 400001"),
            "trrn": str(rng.randint(10**12, 10**13)),
            "crn": crn,
            "return_type": "ECR",
            "contribution_rate": "12%",
            "total_members": h,
            "uploaded_on": upload.strftime("%d-%b-%Y").upper() + f" {rng.randint(9,18):02d}:{rng.randint(0,59):02d}:{rng.randint(0,59):02d}",
            "due_date": due.strftime("%d-%b-%Y").upper(),
            "filed_on_time": on_t,
            "status": "APPROVED - PAYMENT CONFIRMED" if on_t else "APPROVED - PAYMENT PENDING",
            "members": members,
            "totals": {k: round(v, 2) for k, v in total.items()},
            "contribution_base": total["epf"],
        })

    return {"establishment_id": est_id, "filings": filings}
