"""
generate.py — THE ONE COMMAND YOU RUN.

    python generate.py

It builds synthetic enterprises for each of the five personas, saves each one as
a JSON file (looks like real API data), and writes a summary CSV you can open in
Excel. Run it as many times as you like; a fixed seed makes results reproducible.

Add more borrowers of a persona:  python generate.py --extra 20
"""
import argparse
import csv
import json
import os
import random

from personas import ALL_PERSONAS, enrich_meta
from generators.gst import generate_gst
from generators.aa import generate_aa
from generators.upi import generate_upi
from generators.epfo import generate_epfo

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")


def build_enterprise(persona_key, profile_fn, gstin, seed):
    rng = random.Random(seed)
    profile = enrich_meta(profile_fn(gstin), persona_key)

    gst = None if profile.get("no_gst") else generate_gst(profile, rng)
    aa = generate_aa(profile, rng)
    upi = generate_upi(profile, rng)
    epfo = generate_epfo(profile, rng)

    tier = 1 if profile.get("has_epfo") else (3 if profile.get("no_gst") else 2)

    return {
        "enterprise_id": gstin,
        "name": profile["name"],
        "persona": persona_key,
        "_profile": {"headcount": profile.get("headcount", 0),
                     "avg_wage": profile.get("avg_wage", 15000)},
        "metadata": {
            "pan": gstin[2:12],
            "legal_name": profile["name"],
            "constitution": profile["constitution"],
            "registration_date": profile["registration_date"],
            "nature_of_business": profile["nature_of_business"],
            "tier": tier,
            "requested_loan": profile["requested_loan"],
        },
        "rails": {
            "gst": gst,
            "aa": aa,
            "upi": upi,
            "epfo": epfo,
        },
    }


def summarize(ent):
    """A few headline numbers for the CSV overview."""
    rails = ent["rails"]
    declared = rails["gst"]["declared_annual_turnover"] if rails["gst"] else 0
    banked = rails["aa"]["metrics"]["total_credits"]
    return {
        "enterprise_id": ent["enterprise_id"],
        "name": ent["name"],
        "persona": ent["persona"],
        "tier": ent["metadata"]["tier"],
        "constitution": ent["metadata"]["constitution"],
        "has_gst": rails["gst"] is not None,
        "has_epfo": rails["epfo"] is not None,
        "gst_declared_annual": round(declared, 2),
        "bank_credits_annual": round(banked, 2),
        "requested_loan": ent["metadata"]["requested_loan"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extra", type=int, default=0,
                    help="extra random enterprises per persona (for scale tests)")
    args = ap.parse_args()

    os.makedirs(DATA_DIR, exist_ok=True)
    rows = []
    count = 0

    # One flagship enterprise per persona (fixed IDs so the demo is stable)
    flagship_ids = {
        "healthy_tier1": "27AASUN1234A1Z5",
        "seasonal_tier2": "19AAXPM4521F1ZQ",   # Meera
        "thin_tier3":     "29AALAK7788K1ZP",
        "deteriorating":  "07AAPRA3344T1ZL",
        "fraud_apex":     "24AAAPX9900Q1ZR",
    }

    for key, fn in ALL_PERSONAS.items():
        ent = build_enterprise(key, fn, flagship_ids[key], seed=hash(key) % 10000)
        _save(ent)
        rows.append(summarize(ent))
        count += 1

        for i in range(args.extra):
            gstin = f"{key[:2].upper()}{count:05d}{i:04d}Z"
            ent = build_enterprise(key, fn, gstin, seed=count * 1000 + i)
            _save(ent)
            rows.append(summarize(ent))
            count += 1

    # Write the summary CSV
    csv_path = os.path.join(DATA_DIR, "_summary.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"Generated {count} enterprise(s).")
    print(f"  JSON files : {DATA_DIR}\\<enterprise_id>.json")
    print(f"  Summary CSV: {csv_path}")
    print()
    print("Flagship enterprises to look at:")
    for key, gid in flagship_ids.items():
        print(f"  {key:16s} -> {gid}.json")


def _save(ent):
    path = os.path.join(DATA_DIR, f"{ent['enterprise_id']}.json")
    with open(path, "w") as f:
        json.dump(ent, f, indent=2)


if __name__ == "__main__":
    main()
