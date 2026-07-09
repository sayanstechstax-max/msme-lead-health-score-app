"""
test_scoring.py — acceptance tests. Run:  python -m pytest test_scoring.py -v
These lock the engine's behaviour so a change that breaks the story fails loudly.
"""
import json
import os
from scorer import score_rules
from ml_layer import train_model
from decision import assemble_scorecard

DATA = os.path.join(os.path.dirname(__file__), "data")


def card_for(fid):
    ent = json.load(open(os.path.join(DATA, f"{fid}.json")))
    rules = score_rules(ent)
    model = train_model(DATA)
    return assemble_scorecard(ent, rules, model.adjust(ent))


def test_meera_is_band_b():
    """Hero persona: thin-file but genuine -> Band B."""
    c = card_for("19AAXPM4521F1ZQ")
    assert c["band"] == "B"
    assert not c["gates_fired"]
    assert 65 <= c["composite"] <= 82


def test_apex_fraud_is_gated():
    """Fraud persona: gates fire, forced to Band D."""
    c = card_for("24AAAPX9900Q1ZR")
    assert c["band"] == "D"
    assert "GATE_RECON" in c["gates_fired"]
    assert "GATE_CYCLE" in c["gates_fired"]
    assert c["composite"] <= 35


def test_sunrise_is_strong():
    """Healthy Tier-1 with all rails -> Band A."""
    c = card_for("27AASUN1234A1Z5")
    assert c["band"] == "A"
    assert c["tier"] == 1
    assert "D4" in c["sub_scores"]     # EPFO dimension present


def test_lakshmi_tier3_degrades():
    """Micro Tier-3: no GST/EPFO, indicative confidence, still scorable."""
    c = card_for("29AALAK7788K1ZP")
    assert c["tier"] == 3
    assert c["confidence"] == "indicative"
    assert "D1" not in c["sub_scores"]   # no GST
    assert "D4" not in c["sub_scores"]   # no EPFO
    assert "D2" in c["sub_scores"]       # cash-flow present


def test_ml_adjustment_is_bounded():
    """ML may only nudge within +/- 10 points."""
    for fid in ["19AAXPM4521F1ZQ", "27AASUN1234A1Z5", "07AAPRA3344T1ZL"]:
        c = card_for(fid)
        if c["ml_adjustment"]:
            assert abs(c["ml_adjustment"]["adjustment"]) <= 10


def test_every_score_has_reasons():
    """No score ships without explanation."""
    for fid in ["19AAXPM4521F1ZQ", "24AAAPX9900Q1ZR", "27AASUN1234A1Z5"]:
        c = card_for(fid)
        assert len(c["reason_codes"]) >= 1
