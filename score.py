"""
score.py — THE COMMAND YOU RUN to score every enterprise.

    python score.py

Trains the bounded ML layer on the generated population, then prints a clean
scorecard for each flagship persona.
"""
import os
import glob
import json
from scorer import score_rules
from ml_layer import train_model
from decision import assemble_scorecard

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

FLAGSHIPS = [
    ("Sunrise Industries", "27AASUN1234A1Z5"),
    ("Meera Fabrication Works", "19AAXPM4521F1ZQ"),
    ("Prakash Traders", "07AAPRA3344T1ZL"),
    ("Lakshmi Kirana Store", "29AALAK7788K1ZP"),
    ("Apex Trading Co.", "24AAAPX9900Q1ZR"),
]

BAND_LABEL = {"A": "BAND A", "B": "BAND B", "C": "BAND C", "D": "BAND D"}


def print_card(card):
    print("=" * 62)
    print(f"  {card['enterprise']}   (Tier {card['tier']})")
    print("-" * 62)
    subs = "   ".join(f"{k}:{v:.0f}" for k, v in card["sub_scores"].items())
    print(f"  Sub-scores : {subs}")
    print(f"  Composite  : {card['composite']:.1f}   Confidence: {card['confidence']}")
    if card["ml_adjustment"]:
        a = card["ml_adjustment"]
        print(f"  ML nudge   : D2 {a['before']:.0f} -> {a['after']:.0f}  ({a['adjustment']:+.1f}, bounded)")
    if card["gates_fired"]:
        print(f"  !! GATES   : {', '.join(card['gates_fired'])}")
    print(f"  DECISION   : {BAND_LABEL[card['band']]} — {card['outcome']}")
    if card.get("starter_limit"):
        print(f"  Starter limit: Rs {card['starter_limit']:,}")
    print(f"  Requested  : Rs {card['requested_loan']:,}")
    print(f"  Why        :")
    for rc in card["reason_codes"][:5]:
        print(f"     • {rc}")
    # key extracted figures
    from insights import key_figures, build_context, observations, product_suggestions
    print(f"  Key figures:")
    for label, val, tag in key_figures(card["_ent"]):
        print(f"     [{tag}] {label.strip()}: {val}")
    ctx = build_context(card["_ent"], card["_rules"], card)
    print(f"  Observations:")
    for tag, note in observations(ctx):
        print(f"     [{tag}] {note}")
    print(f"  Product suggestion:")
    for prod, rat in product_suggestions(ctx):
        print(f"     • {prod}")
    print()


def main():
    print("\nTraining professional credit-risk model on generated population...")
    model = train_model(DATA_DIR)
    v = model.validation
    print(f"  Model validation - AUC {v['auc']} · Gini {v['gini']} · KS {v['ks']} · proxy bad-rate {v['train_bad_rate']*100:.0f}%")
    print(f"  (trained {v['n_train']} + tested {v['n_test']} synthetic borrowers; proxy labels, real calibration is a POC task)\n")

    for name, fid in FLAGSHIPS:
        path = os.path.join(DATA_DIR, f"{fid}.json")
        if not os.path.exists(path):
            continue
        ent = json.load(open(path))
        rules = score_rules(ent)
        adj = model.adjust(ent)
        card = assemble_scorecard(ent, rules, adj)
        card["_ent"] = ent
        card["_rules"] = rules
        print_card(card)


if __name__ == "__main__":
    main()
