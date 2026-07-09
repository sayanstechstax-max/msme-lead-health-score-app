# MSME Financial Health Card — Prototype

Alternate-data credit scoring for New-to-Credit MSMEs.
Scores enterprises from GST, Bank (AA), UPI and EPFO data across five dimensions,
catches fraud, and recommends a lending decision + product — all explainable.

## What's inside

| Layer | Files |
|---|---|
| Data generation | `generate.py`, `generators/`, `personas.py`, `calibration.py` |
| Data room (Excel) | `build_excel.py` → `data_room/<Business>/` |
| Scoring engine | `features.py`, `scorer.py`, `ml_layer.py`, `decision.py`, `insights.py` |
| Editable rules | `scoring_params.yaml`, `insights_rules.yaml` |
| Scorecards (Excel) | `build_scorecard_excel.py` → `data_room/_Scorecards.xlsx` |
| Health cards (HTML) | `build_card_html.py` → `data_room/cards/index.html` |
| Interactive demo | `app.py` (Streamlit) |
| Tests | `test_scoring.py` |

## Setup (one time)

Install Python 3.11+, then:

```
pip install pyyaml openpyxl streamlit plotly pytest
```

## Run it

**1. Generate the synthetic data:**
```
python generate.py
```

**2. See the scores in the console:**
```
python score.py
```

**3. Run the tests (proof it works):**
```
python -m pytest test_scoring.py -v
```

**4. Build the Excel data room + scorecards:**
```
python build_excel.py
python build_scorecard_excel.py
```

**5. Open the health cards (no install needed):**
```
python build_card_html.py
```
then open `data_room/cards/index.html` in any browser.

**6. Run the INTERACTIVE demo (for the live pitch):**
```
streamlit run app.py
```
A browser opens. Two modes in the sidebar:
- **Browse demo applications** — pick any of the 5 businesses, see its card, and
  use the sliders to re-tune the model live.
- **Upload a document** — download a sample application document (Account
  Aggregator JSON), then upload it to score it live through the real engine.
  Try `sample_application_Apex.json` to watch the fraud gates fire on upload.

## The five demo businesses

| Business | Band | Shows |
|---|---|---|
| Sunrise Industries | A | Strong Tier-1, all rails |
| Meera Fabrication | B | Thin-file but genuine — the inclusion win |
| Prakash Traders | B | Weaker, flagged |
| Lakshmi Kirana | B | Micro, sub-GST — the invisible borrower |
| Apex Trading | D | Fraud caught (declared ≫ banked + circular UPI) |

## Editing the logic (no code)

- **Scores:** edit anchors, weights, gates, bands in `scoring_params.yaml`
- **Observations & products:** edit `insights_rules.yaml`

Changes flow through automatically on the next run.

## Honest notes

- Data is synthetic, modelled on real BSA/GST/EPFO report structures.
- **The ML layer is a professional credit-risk pipeline** — Weight-of-Evidence
  (WOE/IV) feature engineering → gradient-boosted Probability-of-Default model →
  isotonic PD calibration → SHAP-style per-applicant reason codes → a validation
  pack (AUC / Gini / KS / PSI). It is trained on synthetic data with **proxy
  default labels**, so the numbers demonstrate the *methodology*, not real
  predictive power. Real calibration on the bank's default history is the POC step.
- The model only **nudges the rules-based score within ±10**, blended with a
  transparent rule-risk guardrail — the auditable rules always keep the final say.
- Product names are generic types; map to the bank's actual SKUs.

## The professional ML pipeline (`credit_model.py`)

| Stage | Technique | Why it's the professional standard |
|---|---|---|
| Features | Weight of Evidence + Information Value | How bank scorecards are really built |
| Model | Gradient-boosted PD classifier | Predicts Probability of Default |
| Calibration | Isotonic regression | Turns raw output into a real PD % |
| Explainability | SHAP-style attribution | Per-applicant reason codes (compliance) |
| Validation | AUC / Gini / KS / PSI | Model-governance / audit pack |
| Governance | Bounded ±10 nudge + rule guardrail | ML refines, rules decide |

Cached artifacts (`credit_model_cache.pkl`, `peer_scores_cache.json`) let the
prototype run fast on the 5 flagships while the model/benchmark reflect a 700+
synthetic-borrower population. Delete them to retrain/recompute from scratch.
