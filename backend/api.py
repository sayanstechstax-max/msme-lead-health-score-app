"""
api.py — FastAPI backend that exposes the existing MSME scoring engine over HTTP.
The Python engine (features, scorer, ML, insights, appraisal) is used UNCHANGED;
this file only puts an HTTP door on it so the React frontend can call it.

Run:  uvicorn api:app --reload --port 8000
"""
import os, sys, json, glob
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# make the engine importable (it lives one level up)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scorer import score_rules
from ml_layer import train_model
from decision import assemble_scorecard
from insights import (key_figures, build_context, observations, product_suggestions,
                      cashflow_view, dimension_breakdown, DIM_META,
                      peer_benchmark, build_peer_set, counterparty_network,
                      credit_appraisal)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

class UTF8JSONResponse(JSONResponse):
    media_type = "application/json; charset=utf-8"


app = FastAPI(title="MSME Lead & Health Score API", default_response_class=UTF8JSONResponse)


@app.middleware("http")
async def add_utf8_charset(request, call_next):
    response = await call_next(request)
    ct = response.headers.get("content-type", "")
    if ct.startswith("application/json") and "charset" not in ct:
        response.headers["content-type"] = "application/json; charset=utf-8"
    return response
# CORS: allow all by default (demo), or lock to specific origins via env var
_origins = os.environ.get("ALLOWED_ORIGINS", "*")
_origin_list = ["*"] if _origins == "*" else [o.strip() for o in _origins.split(",")]
app.add_middleware(
    CORSMiddleware, allow_origins=_origin_list, allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

# train / load once at startup
MODEL = train_model(DATA)
PEERS = build_peer_set(DATA)

FLAGSHIPS = ["27AASUN1234A1Z5", "19AAXPM4521F1ZQ", "07AAPRA3344T1ZL", "29AALAK7788K1ZP", "24AAAPX9900Q1ZR"]
BAND_STATUS = {"A": "Approve", "B": "Approve w/ guarantee", "C": "Refer to review", "D": "Decline — fraud"}


def _score_entity(ent):
    """Run the full engine on one entity and shape a JSON-friendly result."""
    rules = score_rules(ent)
    card = assemble_scorecard(ent, rules, MODEL.adjust(ent))
    ctx = build_context(ent, rules, card)
    cf_rows, cf_sum = cashflow_view(ent)
    bm = peer_benchmark(card["sub_scores"], PEERS)
    net = counterparty_network(ent)
    appraisal = credit_appraisal(ent)
    ml = MODEL.explain(ent)

    breakdown = dimension_breakdown(rules, card)
    return {
        "name": ent["name"],
        "gstin": ent.get("enterprise_id", ""),
        "sector": ent["metadata"]["nature_of_business"],
        "tier": ent["metadata"]["tier"],
        "composite": card["composite"],
        "band": card["band"],
        "confidence": card["confidence"],
        "outcome": card["outcome"],
        "reasons": card.get("reason_codes", []),
        "gatesFired": card.get("gates_fired", []),
        "subScores": card["sub_scores"],
        "mlAdjustment": card.get("ml_adjustment"),
        "dimMeta": {k: {"name": v[0], "source": v[1], "desc": v[2]} for k, v in DIM_META.items()},
        "breakdown": breakdown,
        "cashflow": {"rows": cf_rows, "summary": cf_sum},
        "benchmark": bm,
        "network": net,
        "figures": key_figures(ent),
        "observations": observations(ctx),
        "products": product_suggestions(ctx),
        "appraisal": appraisal,
        "model": {
            "pd": ml["pd"], "baseRate": ml["base_rate"], "nudge": ml["nudge"],
            "drivers": ml["drivers"],
            "validation": MODEL.validation,
            "ivTable": MODEL.iv_table()[:6],
        },
        "calc": _build_calc(ent, rules, card),
    }


def _build_calc(ent, rules, card):
    """A real worked example of the composite maths for THIS company."""
    import yaml as _yaml
    params = _yaml.safe_load(open(os.path.join(ROOT, "scoring_params.yaml")))
    tier = ent["metadata"]["tier"]
    tw = params["tier_weights"].get(tier, params["tier_weights"].get(str(tier), {}))
    # dimension contribution to composite
    dim_rows = []
    composite_check = 0.0
    for dim, w in tw.items():
        sub = card["sub_scores"].get(dim)
        if sub is None:
            continue
        contrib = sub * w
        composite_check += contrib
        dim_rows.append({
            "dim": dim, "name": DIM_META[dim][0],
            "score": round(sub, 1), "weight": w, "contribution": round(contrib, 1),
        })
    # one signal worked example (filing punctuality if present, else surplus)
    example = None
    contribs = rules.get("contribs", {})
    for dim in ["D1", "D2"]:
        sigs = contribs.get(dim, {})
        if "filing_punctuality" in sigs:
            anchor = params["anchors"]["filing_punctuality"]
            example = {"signal": "GST filing punctuality", "raw": "% of returns filed on time",
                       "score": round(sigs["filing_punctuality"], 1), "anchor": anchor}
            break
        if "surplus_ratio" in sigs:
            anchor = params["anchors"]["surplus_ratio"]
            example = {"signal": "Operating surplus", "raw": "monthly (inflow − outflow) / inflow",
                       "score": round(sigs["surplus_ratio"], 1), "anchor": anchor}
            break
    return {
        "tier": tier,
        "dimensions": dim_rows,
        "composite": round(composite_check, 1),
        "example": example,
        "withinWeights": params["weights_within"],
    }


@app.get("/api/health")
def health():
    return {"status": "ok", "model": MODEL.validation}


@app.get("/api/applications")
def list_applications():
    """Dashboard queue: the 5 flagship applications with headline info."""
    rows = []
    for fid in FLAGSHIPS:
        ent = json.load(open(os.path.join(DATA, f"{fid}.json")))
        rules = score_rules(ent)
        card = assemble_scorecard(ent, rules, MODEL.adjust(ent))
        rows.append({
            "id": fid,
            "name": ent["name"],
            "sector": ent["metadata"]["nature_of_business"],
            "tier": ent["metadata"]["tier"],
            "composite": card["composite"],
            "band": card["band"],
            "status": BAND_STATUS[card["band"]],
        })
    return rows


@app.get("/api/documents/{app_id}")
def documents(app_id: str):
    """What raw documents exist for this applicant (before extraction)."""
    path = os.path.join(DATA, f"{app_id}.json")
    if not os.path.exists(path):
        raise HTTPException(404, "Application not found")
    ent = json.load(open(path))
    rails = ent["rails"]
    docs = []
    docs.append({"type": "GST Returns", "sub": "GSTR-1 & GSTR-3B",
                 "meta": f"{len(rails['gst']['returns'])} monthly filings" if rails["gst"] else "not registered",
                 "present": bool(rails["gst"])})
    docs.append({"type": "Bank Statement", "sub": "Account Aggregator feed",
                 "meta": f"{len(rails['aa']['transactions'])} transactions" if rails["aa"] else "n/a",
                 "present": bool(rails["aa"])})
    docs.append({"type": "UPI Transactions", "sub": "Payment history",
                 "meta": f"{len(rails['upi']['receipts'])} entries" if rails["upi"] else "n/a",
                 "present": bool(rails["upi"])})
    docs.append({"type": "EPFO ECR", "sub": "Provident-fund filings",
                 "meta": f"{len(rails['epfo']['filings'])} monthly ECRs" if rails["epfo"] else "no employees",
                 "present": bool(rails["epfo"])})
    return {"name": ent["name"], "sector": ent["metadata"]["nature_of_business"],
            "tier": ent["metadata"]["tier"], "gstin": ent.get("enterprise_id", ""), "documents": docs}


@app.get("/api/score/{app_id}")
def score_by_id(app_id: str):
    """Full health card for a flagship application."""
    path = os.path.join(DATA, f"{app_id}.json")
    if not os.path.exists(path):
        raise HTTPException(404, "Application not found")
    ent = json.load(open(path))
    return _score_entity(ent)


@app.get("/api/raw/{app_id}")
def raw_data(app_id: str):
    """The raw source records behind the score — for full transparency."""
    path = os.path.join(DATA, f"{app_id}.json")
    if not os.path.exists(path):
        raise HTTPException(404, "Application not found")
    ent = json.load(open(path))
    rails = ent["rails"]
    # summarise each rail so the user can see what we actually read
    def sample(lst, n=8):
        return lst[:n] if isinstance(lst, list) else lst
    summary = {
        "enterprise": ent["name"],
        "gstin": ent.get("enterprise_id", ""),
        "tier": ent["metadata"]["tier"],
        "gst": {
            "declared_annual_turnover": rails["gst"]["declared_annual_turnover"],
            "returns_count": len(rails["gst"]["returns"]),
            "returns_sample": sample(rails["gst"]["returns"]),
            "invoices_sample": sample(rails["gst"].get("invoices", [])),
            "suppliers_sample": sample(rails["gst"].get("suppliers", [])),
        } if rails["gst"] else None,
        "bank": {
            "transactions_count": len(rails["aa"]["transactions"]),
            "transactions_sample": sample(rails["aa"]["transactions"], 12),
        } if rails["aa"] else None,
        "upi": {
            "receipts_count": len(rails["upi"]["receipts"]),
            "receipts_sample": sample(rails["upi"]["receipts"], 12),
        } if rails["upi"] else None,
        "epfo": {
            "filings_count": len(rails["epfo"]["filings"]),
            "filings_sample": sample(rails["epfo"]["filings"]),
        } if rails["epfo"] else None,
    }
    return summary


@app.post("/api/score")
async def score_uploaded(file: UploadFile = File(...)):
    """Score an uploaded application document (Account-Aggregator JSON)."""
    try:
        raw = await file.read()
        payload = json.loads(raw)
        ent = payload.get("application", payload)
        return _score_entity(ent)
    except Exception as e:
        raise HTTPException(400, f"Could not process document: {e}")


# --- serve the built React frontend (if present) so one service hosts both ---
_dist = os.path.join(ROOT, "frontend", "dist")
if os.path.isdir(_dist):
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse

    @app.get("/")
    def _index():
        return FileResponse(os.path.join(_dist, "index.html"))

    # mount assets; SPA fallback for any non-API route
    app.mount("/assets", StaticFiles(directory=os.path.join(_dist, "assets")), name="assets")

    @app.get("/{full_path:path}")
    def _spa(full_path: str):
        # let API routes 404 normally; everything else returns the SPA shell
        if full_path.startswith("api/"):
            raise HTTPException(404, "Not found")
        candidate = os.path.join(_dist, full_path)
        if os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(_dist, "index.html"))


# --- production entrypoint: bind to 0.0.0.0 and the platform-provided PORT ---
if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("api:app", host="0.0.0.0", port=port)
