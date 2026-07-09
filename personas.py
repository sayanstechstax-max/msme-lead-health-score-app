"""
Personas: the five borrower types, now using calibrated MSME numbers from
calibration.py. Each persona controls all four rails in a correlated way.
"""
from calibration import PERSONA_NUMBERS


def _base(gstin):
    return {
        "gstin": gstin, "monthly_turnover": 250000, "turnover_growth": 0.06,
        "seasonality": 0.1, "gst_on_time_rate": 0.9, "customer_concentration": 0.35,
        "counterparty_count": 20, "b2b_share": 0.6, "banked_fraction": 1.0,
        "surplus_ratio": 0.10, "bounce_count": 0, "emi_monthly": 0,
        "balance_floor_frac": 0.15, "payer_concentration": 0.35, "has_epfo": False,
        "headcount": 10, "headcount_trend": 0.05, "pf_on_time_rate": 0.9,
        "avg_wage": 18000, "offseason_months": [], "inject_cycle": False,
        "gstr1_3b_gap": 0.01,
    }


def _apply(p, key):
    n = PERSONA_NUMBERS[key]
    p["monthly_turnover"] = n["monthly_turnover"]
    p["emi_monthly"] = n["emi_monthly"]
    p["headcount"] = n["headcount"]
    p["avg_wage"] = n["avg_salary"]
    p["requested_loan"] = n["requested_loan"]
    return p


def healthy_tier1(gstin):
    p = _apply(_base(gstin), "healthy_tier1")
    p.update({"name": "Sunrise Industries", "turnover_growth": 0.12,
              "gst_on_time_rate": 0.98, "customer_concentration": 0.28,
              "counterparty_count": 40, "surplus_ratio": 0.15, "bounce_count": 0,
              "balance_floor_frac": 0.25, "payer_concentration": 0.22,
              "has_epfo": True, "headcount_trend": 0.1, "pf_on_time_rate": 0.97,
              "gstr1_3b_gap": 0.008})
    return p


def seasonal_tier2(gstin):
    p = _apply(_base(gstin), "seasonal_tier2")
    p.update({"name": "Meera Fabrication Works", "turnover_growth": 0.09,
              "seasonality": 0.25, "gst_on_time_rate": 0.92,
              "customer_concentration": 0.38, "counterparty_count": 41,
              "surplus_ratio": 0.11, "bounce_count": 1, "balance_floor_frac": 0.10,
              "payer_concentration": 0.30, "has_epfo": False, "offseason_months": [4, 5],
              "gstr1_3b_gap": 0.015})
    return p


def thin_tier3(gstin):
    p = _apply(_base(gstin), "thin_tier3")
    p.update({"name": "Lakshmi Kirana Store", "turnover_growth": 0.04,
              "gst_on_time_rate": 0.0, "counterparty_count": 12,
              "surplus_ratio": 0.06, "bounce_count": 0, "balance_floor_frac": 0.08,
              "payer_concentration": 0.4, "has_epfo": False, "no_gst": True})
    return p


def deteriorating(gstin):
    p = _apply(_base(gstin), "deteriorating")
    p.update({"name": "Prakash Traders", "turnover_growth": -0.05,
              "gst_on_time_rate": 0.8, "customer_concentration": 0.45,
              "counterparty_count": 18, "surplus_ratio": 0.04, "bounce_count": 2,
              "balance_floor_frac": 0.05, "payer_concentration": 0.5,
              "has_epfo": False, "offseason_months": [9, 10, 11], "gstr1_3b_gap": 0.03})
    return p


def fraud_apex(gstin):
    p = _apply(_base(gstin), "fraud_apex")
    p.update({"name": "Apex Trading Co.", "turnover_growth": 0.05,
              "gst_on_time_rate": 0.85, "customer_concentration": 0.5,
              "counterparty_count": 15, "banked_fraction": 0.40,
              "surplus_ratio": 0.08, "bounce_count": 1, "balance_floor_frac": 0.06,
              "payer_concentration": 0.55, "has_epfo": False, "inject_cycle": True,
              "gstr1_3b_gap": 0.12})
    return p


ALL_PERSONAS = {
    "healthy_tier1": healthy_tier1, "seasonal_tier2": seasonal_tier2,
    "thin_tier3": thin_tier3, "deteriorating": deteriorating, "fraud_apex": fraud_apex,
}


# --- Enterprise metadata (constitution, nature, registration) per persona ---
META = {
    "healthy_tier1": ("Private Limited Company", "Manufacturer - Plastics", "2016-04-10", "Overdraft / Cash Credit", 3000000),
    "seasonal_tier2": ("Proprietorship", "Manufacturer - Garments", "2021-06-15", "Overdraft / Cash Credit", 1000000),
    "thin_tier3": ("Proprietorship", "Retail Trade - Grocery", "2022-09-01", "Savings", 0),
    "deteriorating": ("Partnership", "Wholesale Trade", "2019-03-20", "Overdraft / Cash Credit", 1500000),
    "fraud_apex": ("Private Limited Company", "Trading - General", "2023-01-05", "Overdraft / Cash Credit", 2000000),
}

def enrich_meta(profile, key):
    c, n, r, at, sl = META[key]
    profile["constitution"] = c
    profile["nature_of_business"] = n
    profile["registration_date"] = r
    profile["account_type"] = at
    profile["sanction_limit"] = sl
    return profile
