"""
build_scorecard_excel.py — exports the SCORING PATTERN to Excel so you can see
exactly how each raw signal becomes a score, how signals roll into dimensions,
how tier weights produce the composite, and how gates/ML/bands apply.

    python build_scorecard_excel.py   ->  data_room/_Scorecards.xlsx

One sheet per persona + a Summary sheet. Every number traces from raw -> score.
"""
import os, glob, json, yaml
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from scorer import score_rules, signal_score, PARAMS
from ml_layer import train_model
from decision import assemble_scorecard, REASON_TEXT
from insights import key_figures, build_context, observations, product_suggestions

DATA = os.path.join(os.path.dirname(__file__), "data")
OUT = os.path.join(os.path.dirname(__file__), "data_room", "_Scorecards.xlsx")

DARK="0B3B36"; TEAL="0F6E56"; TINT="E6F2ED"; AMBER="FAEBCF"; RED="F8CBCB"; GREEN="CFEBD9"; WHITE="FFFFFF"; MUT_HEX="5C6B67"
TF=Font(name="Arial",bold=True,color=WHITE,size=13)
HF=Font(name="Arial",bold=True,color=WHITE,size=10)
LF=Font(name="Arial",bold=True,size=10)
BF=Font(name="Arial",size=10)
thin=Side(style="thin",color="CCCCCC"); BD=Border(left=thin,right=thin,top=thin,bottom=thin)

DIM_NAMES={"D1":"Revenue Quality (GST)","D2":"Cash-flow Health (Bank)",
           "D3":"Network Strength (UPI)","D4":"Operational Stability (EPFO)",
           "D5":"Data Integrity (Cross-source)"}
SIG_LABELS={
 "filing_punctuality":"GST filing punctuality (%)","turnover_trend":"Turnover YoY growth",
 "turnover_volatility":"Turnover volatility (CoV)","customer_concentration":"Top-5 buyer share",
 "surplus_ratio":"Monthly surplus ratio","balance_floor_days":"Balance floor (days cover)",
 "bounce_incidents":"Cheque bounces (count)","inflow_regularity":"Inflow active days/month",
 "counterparty_count":"Unique payers","payer_concentration":"Top-5 payer share",
 "receipt_frequency":"Receipt days/month","pf_punctuality":"PF deposit punctuality (%)",
 "headcount_trend":"Headcount trend","reconciliation_ratio":"Banked / declared turnover",
 "circular_flow_share":"Circular-flow share","velocity_anomaly":"Pre-application velocity",
}

def band_row(ws,row,label,ncol):
    ws.merge_cells(start_row=row,start_column=1,end_row=row,end_column=ncol)
    c=ws.cell(row,1,label); c.font=TF; c.fill=PatternFill("solid",fgColor=DARK)
    c.alignment=Alignment(horizontal="left",vertical="center"); ws.row_dimensions[row].height=22

def hdr(ws,row,headers,start=1):
    for j,h in enumerate(headers):
        c=ws.cell(row,start+j,h); c.font=HF; c.fill=PatternFill("solid",fgColor=TEAL)
        c.alignment=Alignment(horizontal="center",vertical="center",wrap_text=True); c.border=BD

def persona_sheet(wb,ent,card,rules,ml_adj,first=False):
    ws=wb.active if first else wb.create_sheet(ent["name"][:28])
    if first: ws.title=ent["name"][:28]
    tier=ent["metadata"]["tier"]
    band_row(ws,1,f"  SCORING PATTERN — {ent['name']}  (Tier {tier})",7)

    # --- Section 1: signal -> score ---
    r=3
    ws.cell(r,1,"STEP 1 — Each raw signal becomes a 0–100 score (via anchor points)").font=LF; r+=1
    hdr(ws,r,["Dimension","Signal","Raw value","Signal score","Weight in dim"]); r+=1
    tier_w=PARAMS["tier_weights"][tier]
    for dim in ["D1","D2","D3","D4","D5"]:
        contribs=rules["contribs"].get(dim,{})
        if not contribs: continue
        sigs=rules["signals"][dim]
        wdict=PARAMS["weights_within"][dim]
        first_in_dim=True
        for sig_name,sc in contribs.items():
            raw=sigs.get(sig_name)
            ws.cell(r,1,DIM_NAMES[dim] if first_in_dim else "").font=BF
            ws.cell(r,2,SIG_LABELS.get(sig_name,sig_name)).font=BF
            rawtxt = f"{raw:.3f}" if isinstance(raw,float) else str(raw)
            ws.cell(r,3,rawtxt).font=BF
            cc=ws.cell(r,4,round(sc,1)); cc.font=BF
            cc.fill=PatternFill("solid",fgColor=GREEN if sc>=60 else (AMBER if sc>=45 else RED))
            ws.cell(r,5,wdict[sig_name]).font=BF
            for col in range(1,6): ws.cell(r,col).border=BD
            first_in_dim=False; r+=1
    r+=1

    # --- Section 2: dimension -> composite ---
    ws.cell(r,1,"STEP 2 — Sub-scores roll into the tier-weighted composite").font=LF; r+=1
    hdr(ws,r,["Dimension","Sub-score","Tier weight","Weighted contribution"]); r+=1
    subs=card["sub_scores"]; comp_num=0; wsum=0
    for dim in ["D1","D2","D3","D4","D5"]:
        if dim not in subs: continue
        w=tier_w.get(dim,0); contrib=subs[dim]*w
        comp_num+=contrib; wsum+=w
        ws.cell(r,1,DIM_NAMES[dim]).font=BF
        ws.cell(r,2,round(subs[dim],1)).font=BF
        ws.cell(r,3,w).font=BF
        ws.cell(r,4,round(contrib,1)).font=BF
        for col in range(1,5): ws.cell(r,col).border=BD
        r+=1
    ws.cell(r,1,"COMPOSITE (weighted / sum of weights)").font=LF
    cc=ws.cell(r,4,card["composite"]); cc.font=LF; cc.fill=PatternFill("solid",fgColor=TINT)
    for col in range(1,5): ws.cell(r,col).border=BD
    r+=2

    # --- Section 3: ML + gates + decision ---
    ws.cell(r,1,"STEP 3 — ML nudge, fraud gates, and final decision").font=LF; r+=1
    rows=[]
    if card["ml_adjustment"]:
        a=card["ml_adjustment"]
        rows.append(("ML adjustment (D2, bounded ±5)",f"{a['before']:.0f} → {a['after']:.0f} ({a['adjustment']:+.1f})"))
    rows.append(("Confidence",card["confidence"]))
    rows.append(("Fraud gates fired",", ".join(card["gates_fired"]) if card["gates_fired"] else "None"))
    rows.append(("BAND",card["band"]))
    rows.append(("Decision",card["outcome"]))
    if card.get("starter_limit"): rows.append(("Starter limit","Rs %s"%f"{card['starter_limit']:,}"))
    rows.append(("Requested loan","Rs %s"%f"{card['requested_loan']:,}"))
    for k,v in rows:
        ws.cell(r,1,k).font=LF
        vc=ws.cell(r,2,v); vc.font=BF
        if k=="BAND":
            vc.fill=PatternFill("solid",fgColor={"A":GREEN,"B":TINT,"C":AMBER,"D":RED}.get(str(v),"FFFFFF"))
            vc.font=LF
        if k=="Fraud gates fired" and card["gates_fired"]:
            vc.fill=PatternFill("solid",fgColor=RED)
        r+=1
    r+=1

    # --- Section 4: reason codes ---
    ws.cell(r,1,"STEP 4 — Reason codes (plain language)").font=LF; r+=1
    for rc in card["reason_codes"]:
        ws.cell(r,1,"• "+rc).font=BF; r+=1
    r+=1

    # --- Section 5: KEY EXTRACTED FIGURES (analyst summary) ---
    ws.cell(r,1,"KEY EXTRACTED FIGURES — what the officer reads before the score").font=LF; r+=1
    hdr(ws,r,["Figure","Value","Feeds"]); r+=1
    for label,val,tag in key_figures(ent):
        is_fraud = label.strip().startswith("Declared") and "only" in str(val)
        ws.cell(r,1,label.strip()).font=BF
        vc=ws.cell(r,2,val); vc.font=BF
        if is_fraud: vc.fill=PatternFill("solid",fgColor=RED)
        ws.cell(r,3,tag).font=BF
        for col in range(1,4): ws.cell(r,col).border=BD
        r+=1
    r+=1

    # --- Section 6: OBSERVATIONS ---
    ctx = build_context(ent, rules, card)
    ws.cell(r,1,"OBSERVATIONS").font=LF; r+=1
    tagfill={"STRENGTH":GREEN,"WATCH":AMBER,"RISK":RED,"ACTION":RED,"NOTE":TINT}
    for tag,note in observations(ctx):
        tc=ws.cell(r,1,tag); tc.font=Font(name="Arial",bold=True,size=9)
        tc.fill=PatternFill("solid",fgColor=tagfill.get(tag,"FFFFFF"))
        nc=ws.cell(r,2,note); nc.font=BF; nc.alignment=Alignment(wrap_text=True,vertical="top")
        ws.merge_cells(start_row=r,start_column=2,end_row=r,end_column=5)
        ws.row_dimensions[r].height=28
        r+=1
    r+=1

    # --- Section 7: PRODUCT SUGGESTION ---
    ws.cell(r,1,"PRODUCT SUGGESTION").font=LF; r+=1
    for prod,rat in product_suggestions(ctx):
        pc=ws.cell(r,1,"• "+prod); pc.font=Font(name="Arial",bold=True,size=10,color=TEAL)
        ws.merge_cells(start_row=r,start_column=1,end_row=r,end_column=5); r+=1
        rc=ws.cell(r,1,"   "+rat); rc.font=Font(name="Arial",italic=True,size=9,color=MUT_HEX)
        rc.alignment=Alignment(wrap_text=True,vertical="top")
        ws.merge_cells(start_row=r,start_column=1,end_row=r,end_column=5)
        ws.row_dimensions[r].height=26; r+=1

    for col,w in zip("ABCDE",[16,26,16,16,16]):
        ws.column_dimensions[col].width=w
    return ws

def summary_sheet(wb,cards):
    ws=wb.create_sheet("Summary",0)
    band_row(ws,1,"  MSME HEALTH CARD — SCORING SUMMARY (all personas)",9)
    hdr(ws,3,["Enterprise","Tier","D1","D2","D3","D4","D5","Composite","Band"])
    r=4
    for c in cards:
        s=c["sub_scores"]
        ws.cell(r,1,c["enterprise"]).font=BF
        ws.cell(r,2,c["tier"]).font=BF
        for j,dim in enumerate(["D1","D2","D3","D4","D5"]):
            v=s.get(dim,"—")
            cell=ws.cell(r,3+j,round(v,0) if isinstance(v,(int,float)) else v); cell.font=BF
            if isinstance(v,(int,float)):
                cell.fill=PatternFill("solid",fgColor=GREEN if v>=60 else (AMBER if v>=45 else RED))
        ws.cell(r,8,c["composite"]).font=LF
        bc=ws.cell(r,9,c["band"]); bc.font=LF
        bc.fill=PatternFill("solid",fgColor={"A":GREEN,"B":TINT,"C":AMBER,"D":RED}[c["band"]])
        for col in range(1,10): ws.cell(r,col).border=BD
        r+=1
    for col,w in zip("ABCDEFGHI",[26,6,7,7,7,7,7,12,8]):
        ws.column_dimensions[col].width=w

def main():
    model=train_model(DATA)
    wb=Workbook()
    flagships=["27AASUN1234A1Z5","19AAXPM4521F1ZQ","07AAPRA3344T1ZL","29AALAK7788K1ZP","24AAAPX9900Q1ZR"]
    cards=[]; first=True
    for fid in flagships:
        ent=json.load(open(os.path.join(DATA,f"{fid}.json")))
        rules=score_rules(ent); adj=model.adjust(ent)
        card=assemble_scorecard(ent,rules,adj)
        cards.append(card)
        persona_sheet(wb,ent,card,rules,adj,first=first); first=False
    summary_sheet(wb,cards)
    os.makedirs(os.path.dirname(OUT),exist_ok=True)
    wb.save(OUT)
    print("Saved scoring pattern to",OUT)

if __name__=="__main__":
    main()
