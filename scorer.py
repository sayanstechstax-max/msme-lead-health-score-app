"""
scorer.py — turns signals into sub-scores, applies caps & gates, computes the
tier-weighted composite, confidence, and fires fraud gates. Rules layer only here;
the bounded ML adjustment is applied separately (ml_layer.py) and added on top.

Everything is driven by scoring_params.yaml so weights/anchors can change without
touching code.
"""
import os
import yaml
from features import all_signals

PARAMS = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), "scoring_params.yaml")))


def interp(x, anchors):
    """Linear interpolation between anchor points; clamps beyond the ends."""
    if x <= anchors[0][0]:
        return anchors[0][1]
    if x >= anchors[-1][0]:
        return anchors[-1][1]
    for (x1, s1), (x2, s2) in zip(anchors, anchors[1:]):
        if x1 <= x <= x2:
            t = (x - x1) / (x2 - x1) if x2 != x1 else 0
            return s1 + t * (s2 - s1)
    return anchors[-1][1]


def signal_score(name, value):
    """Map one raw signal to 0..100 using its anchors."""
    anchors = PARAMS["anchors"].get(name)
    if anchors is None or value is None:
        return None
    return round(interp(value, anchors), 1)


def dimension_score(dim, sigs):
    """Weighted sub-score for a dimension; re-normalizes over present signals."""
    weights = PARAMS["weights_within"][dim]
    num, denom = 0.0, 0.0
    contribs = {}
    for sig_name, w in weights.items():
        raw = sigs.get(sig_name)
        s = signal_score(sig_name, raw)
        if s is None:
            continue
        num += w * s
        denom += w
        contribs[sig_name] = s
    if denom == 0:
        return None, {}
    return round(num / denom, 1), contribs


def evaluate_gates(d5_sigs):
    """Return list of fired fraud gate names."""
    g = PARAMS["gates"]
    fired = []
    recon = d5_sigs.get("reconciliation_ratio")
    if recon is not None and recon < g["reconciliation_below"]:
        fired.append("GATE_RECON")
    if d5_sigs.get("circular_flow_share", 0) >= g["circular_flow_at_or_above"]:
        fired.append("GATE_CYCLE")
    if d5_sigs.get("velocity_anomaly", 1) >= g["velocity_at_or_above"]:
        fired.append("GATE_VELOCITY")
    return fired


def apply_caps(dim_scores, sigs):
    """Downward-only rules caps."""
    caps = PARAMS["caps"]
    d2 = sigs["D2"]
    if dim_scores.get("D2") is not None:
        if d2.get("bounce_incidents", 0) >= 4:
            dim_scores["D2"] = min(dim_scores["D2"], caps["bounce_ge_4_caps_D2_at"])
        if d2.get("_emi_ratio", 0) >= 0.5:
            dim_scores["D2"] = min(dim_scores["D2"], caps["emi_ge_50pct_caps_D2_at"])
    return dim_scores


def confidence_level(ent):
    tier = ent["metadata"]["tier"]
    if tier == 3:
        return "indicative"
    # months of history from GST returns (proxy for coverage)
    gst = ent["rails"]["gst"]
    months = len(gst["returns"]) if gst else 0
    c = PARAMS["confidence"]
    if months >= c["high_min_months"] * 2:   # 24 months = high
        return "high"
    if months >= c["medium_min_months"]:
        return "medium"
    return "indicative"


def score_rules(ent):
    """Full rules-layer score. Returns a dict the ML layer and decision use."""
    sigs = all_signals(ent)
    tier = ent["metadata"]["tier"]
    tier_w = PARAMS["tier_weights"][tier]

    dim_scores = {}
    dim_contribs = {}
    for dim in ["D1", "D2", "D3", "D4", "D5"]:
        s, contribs = dimension_score(dim, sigs[dim])
        if s is not None:
            dim_scores[dim] = s
            dim_contribs[dim] = contribs

    dim_scores = apply_caps(dim_scores, sigs)

    # tier-weighted composite over present dimensions
    num, denom = 0.0, 0.0
    for dim, w in tier_w.items():
        if dim in dim_scores:
            num += w * dim_scores[dim]
            denom += w
    composite = round(num / denom, 1) if denom else 0

    gates = evaluate_gates(sigs["D5"])
    if gates:
        composite = min(composite, PARAMS["gates"]["composite_cap_when_gated"])

    return {
        "tier": tier,
        "signals": sigs,
        "sub_scores": dim_scores,
        "contribs": dim_contribs,
        "composite_rules": composite,
        "gates_fired": gates,
        "confidence": confidence_level(ent),
    }
