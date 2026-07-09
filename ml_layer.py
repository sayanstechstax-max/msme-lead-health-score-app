"""
ml_layer.py — adapter that plugs the PROFESSIONAL credit-risk pipeline
(credit_model.py) into the scoring flow, keeping the same .adjust(ent) interface
the rest of the code already uses.

The professional pipeline (WOE -> GBM PD -> isotonic calibration -> SHAP-style
attribution -> validation pack) lives in credit_model.py. Here we:
  - train it once on the population,
  - expose .adjust(ent)  -> bounded ±5 nudge (PD blended with rule-risk guardrail),
  - expose .explain(ent) -> per-applicant PD + reason codes,
  - expose .validation    -> the model-governance metrics (AUC/Gini/KS).

Honesty note unchanged: synthetic data + proxy labels demonstrate methodology,
not real predictive power. Real calibration is a POC-phase task.
"""
import os
from credit_model import (train_credit_model, pd_to_score_nudge,
                          proxy_default_label, CreditRiskModel)
from features import all_signals


def _feature_row(ent):
    sigs = all_signals(ent)
    row = {}
    for dim in sigs.values():
        for k, v in dim.items():
            if not k.startswith("_"):
                row[k] = v
    return row


class MLModel:
    def __init__(self, credit_model):
        self.cm = credit_model
        self.validation = credit_model.validation
        self.base_rate = credit_model.base_rate

    def adjust(self, ent):
        fr = _feature_row(ent)
        pd = self.cm.predict_pd(fr)
        rule_risk = proxy_default_label(fr)
        return pd_to_score_nudge(pd, self.base_rate, max_adj=5, rule_risk=rule_risk)

    def explain(self, ent):
        """Per-applicant PD + SHAP-style reason codes + bounded nudge."""
        fr = _feature_row(ent)
        pd = self.cm.predict_pd(fr)
        rule_risk = proxy_default_label(fr)
        nudge = pd_to_score_nudge(pd, self.base_rate, max_adj=5, rule_risk=rule_risk)
        drivers = self.cm.reason_attribution(fr)
        return {"pd": pd, "base_rate": self.base_rate, "nudge": nudge, "drivers": drivers}

    def iv_table(self):
        return self.cm.woe.iv_table()


def train_model(data_dir):
    """Load a cached trained model if present (fast, stable), else train fresh."""
    cache = os.path.join(os.path.dirname(__file__), "credit_model_cache.pkl")
    if os.path.exists(cache):
        try:
            import pickle
            cm = pickle.load(open(cache, "rb"))
            return MLModel(cm)
        except Exception:
            pass
    cm, _rows = train_credit_model(data_dir)
    return MLModel(cm)
