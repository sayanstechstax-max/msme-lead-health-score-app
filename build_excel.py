"""build_excel.py - creates a per-enterprise DATA ROOM: separate domain files.
  <Name>/  GST.xlsx | Banking.xlsx | UPI.xlsx | EPFO_ECR.xlsx | Financials.xlsx
Run: python build_excel.py
"""
import json, os, glob
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import analytics as AN

DATA_DIR=os.path.join(os.path.dirname(__file__),"data")
OUT=os.path.join(os.path.dirname(__file__),"data_room")
DARK="0B3B36";TEAL="0F6E56";WHITE="FFFFFF"
HF=Font(name="Arial",bold=True,color=WHITE,size=10)
TF=Font(name="Arial",bold=True,color=WHITE,size=13)
LF=Font(name="Arial",bold=True,size=10);BF=Font(name="Arial",size=10)
thin=Side(style="thin",color="CCCCCC");BD=Border(left=thin,right=thin,top=thin,bottom=thin)

def title(ws,t,n):
    ws.merge_cells(start_row=1,start_column=1,end_row=1,end_column=max(n,2))
    c=ws.cell(1,1,t);c.font=TF;c.fill=PatternFill("solid",fgColor=DARK)
    c.alignment=Alignment(horizontal="left",vertical="center");ws.row_dimensions[1].height=24

def hdr(ws,row,hs):
    for j,h in enumerate(hs):
        c=ws.cell(row,1+j,h);c.font=HF;c.fill=PatternFill("solid",fgColor=TEAL)
        c.alignment=Alignment(horizontal="center",vertical="center");c.border=BD

def tbl(wb,name,hs,rows,keys,w=None,first=False):
    ws=wb.active if first else wb.create_sheet(name[:31])
    if first: ws.title=name[:31]
    title(ws,"  "+name,len(hs));hdr(ws,2,hs)
    for i,r in enumerate(rows):
        for j,k in enumerate(keys):
            c=ws.cell(3+i,1+j,r.get(k,""));c.font=BF;c.border=BD
    for j,wd in enumerate(w or [16]*len(hs)):
        ws.column_dimensions[chr(65+j)].width=wd
    ws.freeze_panes="A3";return ws

def kv_sheet(wb,name,pairs,first=False):
    ws=wb.active if first else wb.create_sheet(name[:31])
    if first: ws.title=name[:31]
    title(ws,"  "+name,2)
    for i,(k,v) in enumerate(pairs):
        a=ws.cell(3+i,1,k);a.font=LF;b=ws.cell(3+i,2,v);b.font=BF
    ws.column_dimensions["A"].width=34;ws.column_dimensions["B"].width=30
    return ws

# ---------------- FILE BUILDERS ----------------

def gst_file(ent,folder):
    if not ent["rails"]["gst"]: return
    g=ent["rails"]["gst"];wb=Workbook()
    fs=g["filing_summary"]
    kv_sheet(wb,"Filing Summary",[("GSTIN",g["gstin"]),("PAN",g["pan"]),
        ("Returns filed",fs["returns_filed"]),("On time",fs["filed_on_time"]),
        ("Late",fs["filed_late"]),("On-time %",fs["on_time_pct"]),
        ("Declared annual turnover",g["declared_annual_turnover"])],first=True)
    tbl(wb,"GSTR Returns",["Period","GSTR-1","GSTR-3B","Difference","Taxable","IGST","CGST","SGST","Due","Filed","On Time"],
        g["returns"],["period","gstr1_revenue","gstr3b_revenue","difference","taxable_value","igst","cgst","sgst","due_date","filed_date","filed_on_time"],
        [10,12,12,11,12,10,10,10,12,12,8])
    tbl(wb,"Invoices",["Buyer","Value","Type","State"],g["invoices"],["buyer","value","type","state"],[28,14,8,16])
    tbl(wb,"Suppliers",["Supplier","Value","State"],g["suppliers"],["supplier","value","state"],[26,14,16])
    tbl(wb,"Customers Analysis",["Rank","Buyer","Type","Class","Months","Revenue","% Share"],
        AN.gst_customer_analysis(g),["rank","buyer","type","customer_class","months_active","revenue","pct_share"],[6,26,8,15,10,15,10])
    tbl(wb,"State-wise Revenue",["State","Revenue","% Share"],AN.gst_state_wise(g),["state","revenue","pct_share"],[18,16,12])
    wb.save(f"{folder}/GST.xlsx")

def banking_file(ent,folder):
    aa=ent["rails"]["aa"];m=aa["account_meta"];wb=Workbook()
    kv_sheet(wb,"Account Summary",[("Bank",m["bank_name"]),("IFSC",m["ifsc"]),
        ("Account No",m["account_number"]),("Type",m["account_type"]),
        ("Period",f"{m['period_from']} to {m['period_to']}"),
        ("Sanction Limit",m["sanction_limit"]),
        ("Avg Balance",aa["metrics"]["average_balance"]),
        ("Balance Floor (P5)",aa["metrics"]["balance_floor_p5"]),
        ("Total Bounces",aa["metrics"]["total_bounces"]),
        ("Total Credits",aa["metrics"]["total_credits"]),
        ("Total Debits",aa["metrics"]["total_debits"])],first=True)
    tbl(wb,"Statement",["SN","Date","Description","Debit","Credit","Balance","Category","Mode","Name","Reference"],
        aa["transactions"],["sn","date","description","debit","credit","balance","category","mode","name","reference"],
        [6,12,24,12,12,14,18,8,20,12])
    tbl(wb,"Monthly Summary",["Period","No.Cr","Monthly Credit","No.Dr","Monthly Debit","I/W Ret","Closing Bal","Avg Bal"],
        aa["monthly_summary"],["period","no_of_credits","monthly_credit","no_of_debits","monthly_debit","inward_returns","closing_balance","average_balance"],
        [10,10,15,10,15,10,14,14])
    fl=AN.bank_risk_flags(aa,ent["persona"])
    ws=tbl(wb,"Risk Flags",["SN","Category","Flag","Description","Colour"],fl,["sn","category","flag","description","colour"],[6,16,30,44,10])
    pal={"Red":"F8CBCB","Amber":"FAEBCF","Green":"CFEBD9"}
    for i,f in enumerate(fl):
        cc=ws.cell(3+i,5);cc.fill=PatternFill("solid",fgColor=pal.get(f["colour"],"FFFFFF"));cc.alignment=Alignment(horizontal="center")
    le=AN.bank_loans_emi(aa)
    if le["emi_instances"]:
        tbl(wb,"Loans & EMI",["Date","Lender","Amount","Mode"],le["emi_instances"],["date","lender","amount","mode"],[12,20,14,10])
    tbl(wb,"Trade Credits",["Rank","Party","Total","% Receipts","Monthly Avg","Months","Count"],
        AN.bank_trade_parties(aa,"credit"),["rank","party","total","pct_of_total","monthly_avg","months_active","count"],[6,24,16,12,16,10,8])
    tbl(wb,"Trade Debits",["Rank","Party","Total","% Payments","Monthly Avg","Months","Count"],
        AN.bank_trade_parties(aa,"debit"),["rank","party","total","pct_of_total","monthly_avg","months_active","count"],[6,24,16,12,16,10,8])
    tbl(wb,"Statutory Payments",["Period","Income Tax","GST","EPFO","Total"],AN.bank_statutory(aa),["period","income_tax","gst","epfo","total"],[12,14,14,12,14])
    sp=AN.bank_spend_analysis(aa)
    if sp:
        cats=sorted({k for r in sp for k in r if k!="period"})
        tbl(wb,"Spend Analysis",["Period"]+cats,sp,["period"]+cats,[12]+[16]*len(cats))
    wb.save(f"{folder}/Banking.xlsx")

def upi_file(ent,folder):
    u=ent["rails"]["upi"];wb=Workbook()
    tbl(wb,"UPI Transactions",["Date","Counterparty","Amount","Direction","Type","To"],
        u["receipts"],["date","counterparty","amount","direction","type","to"],[12,24,14,12,12,20],first=True)
    # counterparty ranking
    from collections import defaultdict
    agg=defaultdict(float)
    for r in u["receipts"]:
        if r["direction"]=="received": agg[r["counterparty"]]+=r["amount"]
    tot=sum(agg.values()) or 1
    rank=[{"rank":i+1,"vpa":k,"total":round(v,2),"pct":round(100*v/tot,2)}
          for i,(k,v) in enumerate(sorted(agg.items(),key=lambda x:-x[1])[:15])]
    tbl(wb,"Counterparty Ranking",["Rank","VPA","Total Received","% Share"],rank,["rank","vpa","total","pct"],[6,26,16,10])
    wb.save(f"{folder}/UPI.xlsx")

def epfo_file(ent,folder):
    e=ent["rails"]["epfo"]
    if not e: return
    wb=Workbook();first=True
    thin_b=Side(style="thin",color="999999")
    box=Border(left=thin_b,right=thin_b,top=thin_b,bottom=thin_b)
    for f in e["filings"]:
        ws=wb.active if first else wb.create_sheet(f["wage_month"][:31])
        if first: ws.title=f["wage_month"][:31];first=False
        # Title band (rows 1-2)
        ws.merge_cells("A1:K1")
        c=ws.cell(1,1,"EMPLOYEES' PROVIDENT FUND ORGANISATION")
        c.font=Font(name="Arial",bold=True,color=WHITE,size=12)
        c.fill=PatternFill("solid",fgColor=DARK);c.alignment=Alignment(horizontal="center",vertical="center")
        ws.row_dimensions[1].height=22
        ws.merge_cells("A2:K2")
        c=ws.cell(2,1,"Ministry of Labour & Employment, Govt. of India  |  Electronic Challan cum Return (ECR)")
        c.font=Font(name="Arial",italic=True,size=9,color="333333");c.alignment=Alignment(horizontal="center")
        # Two-column header block (rows 4-9)
        left=[("Establishment ID",f["establishment_id"]),("Establishment Name",f["establishment_name"]),
              ("Address",f["address"]),("Return Type",f["return_type"]),
              ("ECR Uploaded On",f["uploaded_on"]),("Total Members",f["total_members"])]
        right=[("TRRN",f["trrn"]),("CRN / Challan Ref.",f["crn"]),("Wage Month",f["wage_month"]),
               ("Contribution Rate",f["contribution_rate"]),("Due Date",f["due_date"]),("Status",f["status"])]
        for i,(k,v) in enumerate(left):
            ws.cell(4+i,1,k).font=LF;ws.cell(4+i,2,v).font=BF
        for i,(k,v) in enumerate(right):
            ws.cell(4+i,6,k).font=LF;ws.cell(4+i,7,v).font=BF
        # Column headers (row 11) - exact real labels
        hs=["S.No","Member Name","UAN","Gross Wages","EPF Wages","EPS Wages","EDLI Wages",
            "EE Share\n(A/C 1) 12%","ER Share\n(A/C 1)","Pension\n(A/C 10) 8.33%","NCP\nDays"]
        for j,h in enumerate(hs):
            c=ws.cell(11,1+j,h);c.font=HF;c.fill=PatternFill("solid",fgColor=TEAL)
            c.alignment=Alignment(horizontal="center",vertical="center",wrap_text=True);c.border=box
        ws.row_dimensions[11].height=30
        keys=["sno","member_name","uan","gross_wages","epf_wages","eps_wages","edli_wages","ee_share","er_share","pension","ncp_days"]
        r0=12
        for i,mem in enumerate(f["members"]):
            for j,k in enumerate(keys):
                c=ws.cell(r0+i,1+j,mem[k]);c.font=BF;c.border=box
                if j>=3: c.alignment=Alignment(horizontal="right")
        # TOTAL row with formulas
        tr=r0+len(f["members"])
        ws.cell(tr,1,"TOTAL").font=LF
        ws.cell(tr,2,f"{f['total_members']} Members").font=LF
        for col in range(4,12):
            L=chr(64+col)
            c=ws.cell(tr,col,f"=SUM({L}{r0}:{L}{tr-1})");c.font=LF
            c.fill=PatternFill("solid",fgColor="E6F2ED");c.border=box
        ws.cell(tr,1).fill=PatternFill("solid",fgColor="E6F2ED")
        ws.cell(tr,2).fill=PatternFill("solid",fgColor="E6F2ED")
        for j,wd in enumerate([7,26,15,12,11,11,11,12,11,13,7]):
            ws.column_dimensions[chr(65+j)].width=wd
    wb.save(f"{folder}/EPFO_ECR.xlsx")

def main():
    os.makedirs(OUT,exist_ok=True)
    n=0
    for fp in glob.glob(os.path.join(DATA_DIR,"*.json")):
        if os.path.basename(fp).startswith("_"): continue
        ent=json.load(open(fp))
        folder=os.path.join(OUT,ent["name"].replace(" ","_").replace(".",""))
        os.makedirs(folder,exist_ok=True)
        gst_file(ent,folder);banking_file(ent,folder);upi_file(ent,folder)
        epfo_file(ent,folder)
        n+=1
    print(f"Built data room for {n} enterprises in {OUT}/")
    print("Each folder: GST.xlsx | Banking.xlsx | UPI.xlsx | EPFO_ECR.xlsx")

if __name__=="__main__":
    main()
