"""
calibration.py — Realistic MSME numbers, every figure documented.

These are grounded in typical Indian MSME benchmarks and the structure of real
bank/GST analysis reports. Each persona's headline numbers are here so a banker
reviewing the demo can question and adjust any single figure in one place.

MONEY IS IN RUPEES. Monthly figures unless stated.

Rationale notes:
- Micro/small MSME turnover bands loosely follow Udyam: micro < 5cr, small < 50cr
  annual. Our personas sit at the small/micro end where credit-invisibility bites.
- Real bank modes/categories taken from the uploaded BSA report.
- Realistic loan asks: small MSMEs typically seek 3-10x monthly turnover as a
  working-capital limit; we keep requests modest and defensible.
"""

# Real transaction vocabulary lifted from the reference bank statement
BANK_MODES = ["UPI", "NEFT", "RTGS", "IMPS", "CHEQUE", "NACH"]
CREDIT_CATEGORIES = ["Sales Receipt", "Fund Transfer", "Cheque Inward", "Refund"]
DEBIT_CATEGORIES = ["Supplier Payment", "Fund Transfer", "EMI", "Statutory Payment-Tax",
                    "Bank Charges", "Salary", "Cheque Outward"]

# Believable counterparty names for a small Indian manufacturing/trading MSME
BUYER_NAMES = [
    "CHAMUNDI EXTRUSIONS", "VAKRANGEE PACKAGING", "SRI BALAJI TEXTILES",
    "ROYAL GARMENTS", "KMV ENTERPRISES", "SHREE FABRICS", "NATIONAL TRADERS",
    "POOJA APPARELS", "METRO DISTRIBUTORS", "SUNSHINE RETAIL", "AXIS GARMENTS",
    "GANESH TEXTILES", "PARAMOUNT EXPORTS", "LAXMI TRADING CO", "DEEPAK FABRICS",
]
SUPPLIER_NAMES = [
    "RAW YARN SUPPLIERS", "DYE CHEM INDIA", "PACKAGING SOLUTIONS", "THREAD & CO",
    "COTTON MILLS LTD", "ZIP FASTENERS", "POWER LOOM SPARES", "LABEL PRINT CO",
]

# ---- Persona headline calibration (monthly rupees unless noted) ----
PERSONA_NUMBERS = {
    "healthy_tier1": {
        # Mid-size manufacturer, 45 staff. Small-enterprise band.
        "monthly_turnover": 2_800_000,     # ~3.4cr annual — solid small manufacturer
        "avg_salary": 22_000,              # per employee/month
        "headcount": 45,
        "emi_monthly": 180_000,            # existing term-loan EMI
        "requested_loan": 5_000_000,       # 50L working-capital line
    },
    "seasonal_tier2": {
        # Meera — small garment fabricator, 8 staff. Micro/small border.
        "monthly_turnover": 650_000,       # ~78L annual — realistic small unit
        "avg_salary": 15_000,
        "headcount": 8,                    # below EPFO's 20-employee trigger
        "emi_monthly": 35_000,             # a modest machinery loan
        "requested_loan": 800_000,         # 8L working capital — ~1.2x monthly sales
    },
    "thin_tier3": {
        # Lakshmi kirana — micro, cash+UPI, below GST threshold (<40L annual).
        "monthly_turnover": 220_000,       # ~26L annual — busy neighbourhood store
        "avg_salary": 0,                   # family-run, no formal payroll
        "headcount": 0,
        "emi_monthly": 0,
        "requested_loan": 150_000,         # 1.5L micro working-capital
    },
    "deteriorating": {
        # Prakash — small trader whose numbers are sliding.
        "monthly_turnover": 900_000,       # ~1cr annual, but declining
        "avg_salary": 16_000,
        "headcount": 6,
        "emi_monthly": 90_000,             # a stretched EMI relative to falling sales
        "requested_loan": 1_200_000,
    },
    "fraud_apex": {
        # Apex — DECLARES a healthy 1.4cr annual but banks far less.
        "monthly_turnover": 1_150_000,     # what GST shows
        "avg_salary": 0,
        "headcount": 0,
        "emi_monthly": 60_000,
        "requested_loan": 1_500_000,
    },
}
