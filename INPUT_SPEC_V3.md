# Data Room Specification V3 — Separate domain files per enterprise

Each enterprise now has its own FOLDER (a "data room") with separate files by
domain, exactly as a credit team receives documents:

  <Enterprise>/
    GST.xlsx         - Filing Summary, GSTR Returns, Invoices, Suppliers,
                       Customers Analysis, State-wise Revenue
    Banking.xlsx     - Account Summary, Statement, Monthly Summary, Risk Flags,
                       Loans & EMI, Trade Credits, Trade Debits, Statutory, Spend
    UPI.xlsx         - UPI Transactions, Counterparty Ranking
    EPFO_ECR.xlsx    - full ECR Statement per month (member rows), Tier 1 only
    Financials.xlsx  - Profit & Loss, Balance Sheet, Cash Flow, Key Ratios

RECONCILIATION (all figures tie together):
  - Financials revenue      = GST GSTR-3B annual turnover
  - Employee cost           = EPFO wage bill (or estimated)
  - Interest/EMI            = Banking EMI outflows
  - Cash on balance sheet   = Banking average balance
  - Balance sheet BALANCES to the rupee

HONEST TIER GAPS (reinforce the inclusion story):
  - Sunrise (T1): all 5 files incl. EPFO ECR + full financials
  - Meera/Prakash (T2): 4 files (no EPFO), full financials
  - Lakshmi (T3): 3 files (no GST, no EPFO), SIMPLIFIED financials only
                  ("micro enterprise below audit threshold" - the credit-invisible case)
  - Apex (fraud): full files, but Risk Flags shows RED fraud flags and
                  financials reveal the declared-vs-banked gap

Underlying JSON (data/) and analytical CSVs (data_csv/) remain for the engine.
