"""
decision.py — reason codes + banding + starter-limit + full scorecard assembly.
Combines the rules score (scorer.py) with the bounded ML adjustment (ml_layer.py).
"""
import os
import yaml
import statistics

PARAMS = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), "scoring_params.yaml")))

# Plain-language templates keyed by signal name (compliance can review this text)
REASON_TEXT = {
    "filing_punctuality":     ("GST filed on time consistently", "GST filings often late"),
    "turnover_trend":         ("Revenue growing steadily", "Revenue flat or declining"),
    "turnover_volatility":    ("Stable month-to-month revenue", "Volatile monthly revenue"),
    "customer_concentration": ("Well-diversified customer base", "Revenue concentrated in few buyers"),
    "surplus_ratio":          ("Healthy cash surplus", "Thin or negative cash surplus"),
    "balance_floor_days":     ("Strong balance buffer", "Low balance buffer in lean months"),
    "bounce_incidents":       ("No/few cheque bounces", "Multiple cheque bounces"),
    "inflow_regularity":      ("Regular incoming payments", "Irregular incoming payments"),
    "counterparty_count":     ("Many paying customers", "Few paying customers"),
    "payer_concentration":    ("Payments spread across payers", "Payments concentrated in few payers"),
    "receipt_frequency":      ("Frequent receipts", "Infrequent receipts"),
    "pf_punctuality":         ("PF deposits on time", "PF deposits often delayed"),
    "headcount_trend":        ("Growing workforce", "Shrinking workforce"),
    "reconciliation_ratio":   ("Banked income matches GST turnover", "Banked income far below declared turnover"),
    "circular_flow_share":    ("No circular fund flows", "Circular fund flows detected"),
    "velocity_anomaly":       ("Normal transaction velocity", "Suspicious pre-application spike"),
}

GATE_TEXT = {
    "GATE_RECON": "Declared GST turnover not backed by banked credits",
    "GATE_CYCLE": "Circular UPI transactions inflating turnover",
    "GATE_VELOCITY": "Abnormal transaction spike before application",
}


def reason_codes(result):
    """Top positive and negative drivers across dimensions."""
    scored = []
    for dim, contribs in result["contribs"].items():
        for sig, s in contribs.items():
            scored.append((sig, s))
    pos = sorted([x for x in scored if x[1] >= 60], key=lambda x: -x[1])[:3]
    neg = sorted([x for x in scored if x[1] < 55], key=lambda x: x[1])[:2]
    codes = [REASON_TEXT[s][0] for s, _ in pos if s in REASON_TEXT]
    codes += [REASON_TEXT[s][1] for s, _ in neg if s in REASON_TEXT]
    # gate reasons take priority
    gate_codes = [GATE_TEXT[g] for g in result["gates_fired"]]
    return gate_codes + codes


def decide_band(composite, d5, confidence, tier, gates):
    b = PARAMS["bands"]
    if gates:
        return "D"
    if composite >= b["A"]["min_composite"] and d5 >= b["A"]["min_D5"] and confidence != "indicative":
        return "A"
    if composite >= b["B"]["min_composite"] and d5 >= b["B"]["min_D5"]:
        return "B"
    if composite >= b["C"]["min_composite"] or tier == 3 or confidence == "indicative":
        return "C"
    return "D"


def starter_limit(ent):
    aa = ent["rails"]["aa"]
    ms = aa["monthly_summary"]
    surpluses = [m["monthly_credit"] - m["monthly_debit"] for m in ms if m["monthly_credit"] > 0]
    median_surplus = statistics.median(surpluses) if surpluses else 0
    cfg = PARAMS["bands"]["starter_limit"]
    val = cfg["multiple_of_monthly_surplus"] * median_surplus
    return int(max(cfg["floor"], min(val, cfg["ceiling"])))


BAND_OUTCOME = {
    "A": "Approve at requested limit",
    "B": "Approve, structured for CGTMSE guarantee eligibility",
    "C": "Approve starter limit (credit ladder), review at 6 months",
    "D": "Decline — refer to fraud review" ,
}


def assemble_scorecard(ent, rules_result, ml_adjust):
    """Combine rules + bounded ML into the final scorecard."""
    sub = dict(rules_result["sub_scores"])
    # apply ML adjustment to D2 (cash-flow) only, bounded
    ml_note = None
    if "D2" in sub and ml_adjust:
        before = sub["D2"]
        sub["D2"] = round(max(0, min(100, before + ml_adjust)), 1)
        ml_note = {"dimension": "D2", "adjustment": ml_adjust, "before": before, "after": sub["D2"]}

    # recompute composite with adjusted sub-scores
    tier_w = PARAMS["tier_weights"][rules_result["tier"]]
    num = denom = 0.0
    for dim, w in tier_w.items():
        if dim in sub:
            num += w * sub[dim]
            denom += w
    composite = round(num / denom, 1) if denom else 0
    if rules_result["gates_fired"]:
        composite = min(composite, PARAMS["gates"]["composite_cap_when_gated"])

    d5 = sub.get("D5", 100)
    band = decide_band(composite, d5, rules_result["confidence"], rules_result["tier"], rules_result["gates_fired"])
    card = {
        "enterprise": ent["name"],
        "tier": rules_result["tier"],
        "sub_scores": sub,
        "composite": composite,
        "confidence": rules_result["confidence"],
        "gates_fired": rules_result["gates_fired"],
        "ml_adjustment": ml_note,
        "band": band,
        "outcome": BAND_OUTCOME[band],
        "reason_codes": reason_codes(rules_result),
        "requested_loan": ent["metadata"]["requested_loan"],
    }
    if band == "C":
        card["starter_limit"] = starter_limit(ent)
    return card
