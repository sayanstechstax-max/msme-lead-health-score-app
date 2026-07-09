import {
  RadarChart, PolarGrid, PolarAngleAxis, Radar, ResponsiveContainer,
  XAxis, Tooltip, Line, ComposedChart, Bar,
} from "recharts";
import { useState } from "react";
import type { HealthCard } from "./types";
import { BAND_COLOR } from "./types";
import { NetworkGraph } from "./components";
import { getRawData } from "./api";

const rupee = (v: number) => "₹" + Math.round(v).toLocaleString("en-IN");
const OBS_COLOR: Record<string, string> = {
  STRENGTH: "#0F6E56", WATCH: "#B4690E", RISK: "#A32D2D", ACTION: "#A32D2D", NOTE: "#5C6B67",
};

// Plain-language explanation of what each dimension tells you about the business
const DIM_HELP: Record<string, string> = {
  D1: "Is the business's income real and stable? Looks at GST turnover trend, filing discipline and how spread-out its customers are.",
  D2: "Can it comfortably cover its bills and a loan? Looks at monthly surplus, cash buffer, bounced payments and existing debt.",
  D3: "Is it a genuine, active business with real customers? Looks at how many distinct payers it has and how regularly money comes in.",
  D4: "Does it employ people and pay their PF on time? A stable, growing payroll signals an established operation. (Tier 1 only.)",
  D5: "Do the numbers add up, or are there red flags? Cross-checks GST vs bank, and scans for money-loops and suspicious spikes.",
};

export function HealthCardView({ card }: { card: HealthCard }) {
  const bc = BAND_COLOR[card.band];
  const radarData = ["D1", "D2", "D3", "D4", "D5"]
    .filter((d) => card.subScores[d] != null)
    .map((d) => ({ dim: card.dimMeta[d].name, score: card.subScores[d] }));

  const cf = card.cashflow.rows.map((r: any) => ({
    month: (r.period || "").slice(5),  // "2025-07" -> "07"
    Inflow: r.inflow, Outflow: r.outflow, Balance: r.closing_balance,
  }));

  return (
    <div className="card">
      <div className="cardhead" style={{ background: bc, color: "#fff" }}>
        <div>
          <h1>{card.name}</h1>
          <div className="sub">{card.sector} · Tier {card.tier} · {card.gstin}</div>
        </div>
        <div className="bandbadge" style={{ color: bc }}>BAND {card.band}</div>
      </div>

      <div className="cardbody">
        {card.gatesFired.length > 0 && (
          <div className="gates">⚠ Fraud gates fired: {card.gatesFired.join(", ")}</div>
        )}

        <div className="scorehero">
          <div className="composite" style={{ color: bc }}>{Math.round(card.composite)}</div>
          <div className="complabel">Composite Health Score / 100</div>
          <div className="confidence">{card.confidence} confidence</div>
        </div>

        {radarData.length >= 3 && (
          <div style={{ height: 260 }}>
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart data={radarData} outerRadius="72%">
                <PolarGrid stroke="#E4EBE8" />
                <PolarAngleAxis dataKey="dim" tick={{ fontSize: 11, fill: "#5C6B67" }} />
                <Radar dataKey="score" stroke={bc} fill={bc} fillOpacity={0.28} />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        )}

        {card.mlAdjustment && (
          <div className="mlnudge">
            ML nudge: {card.dimMeta[card.mlAdjustment.dimension]?.name || card.mlAdjustment.dimension}{" "}
            {card.mlAdjustment.before.toFixed(0)} → {card.mlAdjustment.after.toFixed(0)}{" "}
            ({card.mlAdjustment.adjustment >= 0 ? "+" : ""}{card.mlAdjustment.adjustment}, bounded ±5)
          </div>
        )}

        <div className="grid2">
          <div>
            <div className="sec">Decision</div>
            <div className="decision-title" style={{ color: bc }}>{card.outcome}</div>
            <ul className="reasons">
              {card.reasons.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          </div>
          <div>
            <div className="sec">Dimension breakdown</div>
            <div className="subtle" style={{ marginTop: -4, marginBottom: 10 }}>Five views of the business. Each combines several signals into a 0–100 score — the chips below show the underlying signals.</div>
            {card.breakdown.map((b) => (
              <div className="brow" key={b.dim}>
                <div className="brow-head">
                  <span><span className="brow-name">{b.name}</span><span className="brow-src">{b.source}</span></span>
                  <span className="brow-score" style={{ color: b.score == null ? "#C4D0CB" : bc }}>
                    {b.score == null ? "—" : Math.round(b.score)}
                  </span>
                </div>
                <div className="brow-meaning">{DIM_HELP[b.dim] || b.meaning}</div>
                <div className="bar"><div className="bar-fill" style={{ width: `${b.score || 0}%`, background: bc }} /></div>
                {b.signals && b.signals.length > 0 ? (
                  <div className="sigchips">
                    {b.signals.map((s, i) => {
                      const col = s.score >= 70 ? "#0F6E56" : s.score >= 50 ? "#B4690E" : "#A32D2D";
                      return (
                        <span className="sigchip" key={i}>
                          {s.label} <b style={{ color: col }}>{s.score}</b>
                        </span>
                      );
                    })}
                  </div>
                ) : (
                  <div className="brow-drivers">{b.score == null ? "not available for this tier" : ""}</div>
                )}
              </div>
            ))}
          </div>
        </div>

        {cf.length > 0 && (
          <>
            <div className="sec">Observed cash-flow (12 months, from bank data)</div>
            <div style={{ height: 220 }}>
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={cf}>
                  <XAxis dataKey="month" tick={{ fontSize: 10, fill: "#8A9591" }} />
                  <Tooltip formatter={(v: any) => rupee(v)} />
                  <Bar dataKey="Inflow" fill="#0F6E56" />
                  <Bar dataKey="Outflow" fill="#B4690E" />
                  <Line dataKey="Balance" stroke="#2A78D6" strokeWidth={2} dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </>
        )}

        {Object.keys(card.benchmark).length > 0 && (
          <>
            <div className="sec">How this business compares to peers</div>
            {Object.entries(card.benchmark).map(([dim, b]) => {
              const up = b.delta >= 0, col = up ? "#0F6E56" : "#A32D2D";
              return (
                <div className="bmrow" key={dim}>
                  <span className="bmname">{card.dimMeta[dim]?.name}</span>
                  <div className="bmtrack">
                    <div className="bmpeer" style={{ left: `${b.peer_median}%` }} />
                    <div className="bmdot" style={{ left: `${b.score}%`, background: col }} />
                  </div>
                  <span className="bmval">{Math.round(b.score)}
                    <span style={{ color: col, fontSize: 10 }}> {up ? "▲" : "▼"}{Math.abs(b.delta).toFixed(0)} · {b.percentile}th</span>
                  </span>
                </div>
              );
            })}
          </>
        )}

        <div className="sec">Payment network {card.network.has_fraud_loop ? "· fraud loop highlighted" : ""}</div>
        <NetworkGraph net={card.network} />

        <div className="grid2">
          <div>
            <div className="sec">Key extracted figures</div>
            {card.figures.map(([lab, val], i) => (
              <div className="figrow" key={i}><span className="lab">{lab}</span><span className="val">{val}</span></div>
            ))}
          </div>
          <div>
            <div className="sec">Observations</div>
            {card.observations.map(([kind, text], i) => (
              <div className="obs" key={i}>
                <span className="tag" style={{ background: OBS_COLOR[kind] || "#5C6B67" }}>{kind}</span>
                <span>{text}</span>
              </div>
            ))}
            <div className="sec">Product suggestion</div>
            {card.products.map(([name, desc], i) => (
              <div className="prod" key={i}><div className="prodname">{name}</div><div className="proddesc">{desc}</div></div>
            ))}
          </div>
        </div>

        <div className="sec">Credit appraisal (indicative · RBI / Nayak methods)</div>
        <div className="plainbox" style={{ background: "#FDF6EC", color: "#5A4213", marginBottom: 12 }}>
          <span className="plainicon">📋</span>
          <div><b>What this is:</b> a first-cut estimate of how much this business could borrow and whether it can repay comfortably —
          the same checks a loan officer runs before sanctioning. <b>DSCR</b> below 1.25 means the cash surplus doesn't safely cover the
          repayment. These are <b>indicative figures</b> using standard RBI / Nayak methods; the bank applies its own margins, interest rates and policy before a final sanction.</div>
        </div>
        {card.appraisal.narrative && (
          <div className="apnarrative">
            <span className="plainicon">🧾</span>
            <div><b>This business:</b> {card.appraisal.narrative}</div>
          </div>
        )}
        <div className="apbox-grid">
          <div className="apbox"><div className="aplab">Assessed turnover</div><div className="apval">{rupee(card.appraisal.assessed_turnover)}</div></div>
          <div className="apbox"><div className="aplab">Working-capital limit (Nayak)</div><div className="apval">{rupee(card.appraisal.nayak_wc_limit)}</div></div>
          <div className="apbox"><div className="aplab">Drawing power</div><div className="apval">{rupee(card.appraisal.drawing_power)}</div></div>
          <div className="apbox"><div className="aplab">Annual surplus</div><div className="apval">{rupee(card.appraisal.annual_surplus)}</div></div>
          <div className="apbox"><div className="aplab">DSCR</div><div className="apval" style={{ color: (card.appraisal.dscr || 0) >= 1.25 ? "#0F6E56" : "#A32D2D" }}>{card.appraisal.dscr ?? "n/a"}</div></div>
          <div className="apbox"><div className="aplab">FOIR</div><div className="apval">{card.appraisal.foir != null ? card.appraisal.foir + "%" : "n/a"}</div></div>
        </div>
        <div className="aprec">
          <div><span className="aplab">Recommended limit</span>{" "}
            <span style={{ fontSize: 22, fontWeight: 800, color: card.appraisal.serviceable ? "#0F6E56" : "#A32D2D", marginLeft: 8 }}>
              {rupee(card.appraisal.recommended_limit)}</span>
          </div>
          <div className="apverdict" style={{ background: card.appraisal.serviceable ? "#0F6E56" : "#A32D2D" }}>{card.appraisal.verdict}</div>
        </div>

        <details className="panel">
          <summary>Model risk &amp; Validation</summary>
          <div className="pbody">
            <div className="plainbox">
              <span className="plainicon">💡</span>
              <div><b>In plain terms:</b> beyond the rules, a machine-learning model gives a second opinion on default risk.
              It can only nudge the score by ±5, so the transparent rules always stay in charge — the model refines, it never overrules.</div>
            </div>
            <div className="metricrow">
              <div className="metricbox"><div className="ml">Default probability</div><div className="mv" style={{ color: card.model.pd > card.model.baseRate ? "#A32D2D" : "#0F6E56" }}>{(card.model.pd * 100) < 10 ? (card.model.pd * 100).toFixed(1) : (card.model.pd * 100).toFixed(0)}%</div><div className="ms">avg {(card.model.baseRate * 100).toFixed(0)}%</div></div>
              <div className="metricbox"><div className="ml">Model accuracy (AUC)</div><div className="mv">{card.model.validation.auc}</div><div className="ms">Gini {card.model.validation.gini}</div></div>
              <div className="metricbox"><div className="ml">Score nudge</div><div className="mv">{card.model.nudge >= 0 ? "+" : ""}{card.model.nudge}</div><div className="ms">±5 max</div></div>
            </div>
            <div className="subtle" style={{ marginTop: 10 }}><b>What pushed this decision (top factors):</b></div>
            <div className="chiprow">
              {card.model.drivers.map(([l, c], i) => (
                <span className="driverchip" key={i} style={{ background: c > 0 ? "#FCEBEB" : "#E6F2ED", color: c > 0 ? "#A32D2D" : "#0F6E56" }}>
                  {c > 0 ? "▲" : "▼"} {l}
                </span>
              ))}
            </div>
            <details className="nested">
              <summary>For risk teams — the technical pipeline</summary>
              <div className="nbody">
                WOE feature engineering → gradient-boosted PD model → isotonic calibration → SHAP reason codes → validation (AUC / Gini / KS / PSI).
                Feature power (IV): {card.model.ivTable.map(([l, iv]) => `${l} ${iv.toFixed(2)}`).join(" · ")}.
                Trained on synthetic proxy labels — demonstrates the methodology; real calibration on the bank's defaults is the POC step.
              </div>
            </details>
          </div>
        </details>

        <details className="panel">
          <summary>How this score is built</summary>
          <div className="pbody">
            <div className="plainbox">
              <span className="plainicon">🔍</span>
              <div><b>In plain terms:</b> we read the documents this business already has, turn them into ~20 health signals,
              group those into five scores, and combine them into one number out of 100. Nothing is a black box — every step can be checked by hand.</div>
            </div>
            <div className="steps">
              <div className="stepcard"><div className="stepn">1</div><div><b>Read the data</b><br /><span className="subtle">~20 signals pulled from GST, Bank, UPI &amp; EPFO</span></div></div>
              <div className="stepcard"><div className="stepn">2</div><div><b>Normalise</b><br /><span className="subtle">each signal scored 0–100 on published anchors</span></div></div>
              <div className="stepcard"><div className="stepn">3</div><div><b>Five dimensions</b><br /><span className="subtle">Revenue · Cash-flow · Network · Operations · Integrity</span></div></div>
              <div className="stepcard"><div className="stepn">4</div><div><b>Combine</b><br /><span className="subtle">weighted by data tier, + bounded ML refinement</span></div></div>
              <div className="stepcard"><div className="stepn">5</div><div><b>Decide</b><br /><span className="subtle">fraud gates + band (A–D) → decision &amp; product</span></div></div>
            </div>
            <div className="plainbox" style={{ background: "#E6F2ED", color: "#064236", marginTop: 4 }}>
              <span className="plainicon">⚙️</span>
              <div>Every weight, anchor and rule lives in editable config — the risk team can re-tune the model without touching code.</div>
            </div>

            {card.calc && (
              <>
                <div className="calctitle">Worked example — how {card.name}'s score of {Math.round(card.composite)} is built</div>

                {card.calc.example && (
                  <div className="calcexample">
                    <div className="cehead">① One signal → a 0–100 score</div>
                    <p className="subtle" style={{ margin: "2px 0 8px" }}>
                      Take <b>{card.calc.example.signal}</b> ({card.calc.example.raw}). The raw value is mapped onto published anchor points:
                    </p>
                    <div className="anchorline">
                      {card.calc.example.anchor.map(([x, y], i) => (
                        <span className="anchor" key={i}>{x} → <b>{y}</b></span>
                      ))}
                    </div>
                    <p className="subtle" style={{ marginTop: 6 }}>
                      Interpolating this company's actual value gives a signal score of <b style={{ color: "#0F6E56" }}>{card.calc.example.score}</b>.
                      All ~20 signals are scored this way.
                    </p>
                  </div>
                )}

                <div className="calcexample">
                  <div className="cehead">② Signals → five dimension scores</div>
                  <p className="subtle" style={{ margin: "2px 0 4px" }}>
                    Each dimension is a weighted blend of its signals (e.g. Cash-flow Health = 28% surplus + 22% balance buffer + 22% bounces + 15% inflow + 13% debt). The chips higher up on the card show every signal that feeds in.
                  </p>
                </div>

                <div className="calcexample">
                  <div className="cehead">③ Dimensions → the composite (Tier {card.calc.tier} weighting)</div>
                  <table className="calctable">
                    <thead><tr><th>Dimension</th><th>Score</th><th></th><th>Weight</th><th></th><th>Contribution</th></tr></thead>
                    <tbody>
                      {card.calc.dimensions.map((r) => (
                        <tr key={r.dim}>
                          <td>{r.name}</td>
                          <td><b>{r.score}</b></td>
                          <td className="op">×</td>
                          <td>{(r.weight * 100).toFixed(0)}%</td>
                          <td className="op">=</td>
                          <td><b>{r.contribution}</b></td>
                        </tr>
                      ))}
                      <tr className="calctotal">
                        <td colSpan={5}>Composite health score</td>
                        <td><b style={{ color: BAND_COLOR[card.band] }}>{card.calc.composite}</b></td>
                      </tr>
                    </tbody>
                  </table>
                  <p className="subtle" style={{ marginTop: 6 }}>
                    ④ A bounded ML layer (±5) then refines this, and any fraud gates are applied — giving the final score and band.
                  </p>
                </div>
              </>
            )}
          </div>
        </details>

        <details className="panel">
          <summary>How the appraisal figures are calculated</summary>
          <div className="pbody">
            <div className="plainbox">
              <span className="plainicon">🏦</span>
              <div><b>In plain terms:</b> this is how a bank would size the actual loan — how much turnover we can rely on,
              how big a working-capital limit that supports, and whether the business earns enough to comfortably repay.</div>
            </div>
            <div className="calcrow"><span>Assessed turnover</span><span className="calcf">lower of GST-declared &amp; banked × 1.15</span><b>{rupee(card.appraisal.assessed_turnover)}</b></div>
            <div className="calcrow"><span>Working-capital limit</span><span className="calcf">20% of projected turnover (Nayak method)</span><b>{rupee(card.appraisal.nayak_wc_limit)}</b></div>
            <div className="calcrow"><span>Annual cash surplus</span><span className="calcf">Σ monthly (money in − money out)</span><b>{rupee(card.appraisal.annual_surplus)}</b></div>
            <div className="calcrow"><span>DSCR</span><span className="calcf">surplus ÷ loan repayment (want ≥ 1.25)</span><b style={{ color: (card.appraisal.dscr || 0) >= 1.25 ? "#0F6E56" : "#A32D2D" }}>{card.appraisal.dscr ?? "n/a"}</b></div>
            <div className="calcrow"><span>Recommended limit</span><span className="calcf">most it can safely borrow &amp; still service</span><b>{rupee(card.appraisal.recommended_limit)}</b></div>
            <div className="subtle" style={{ marginTop: 8, fontStyle: "italic" }}>Indicative appraisal using standard RBI / Nayak methods. The bank applies its own margins and interest assumptions.</div>
          </div>
        </details>

        <RawDataPanel gstin={card.gstin} />

        <div className="legend">
          <div className="legend-title">How to read the scores</div>
          <div className="legend-grid">
            <div className="legend-item"><span className="legend-dot" style={{ background: "#0F6E56" }} /><b>70–100</b> Strong — healthy signal, low risk</div>
            <div className="legend-item"><span className="legend-dot" style={{ background: "#B4690E" }} /><b>50–69</b> Moderate — watch, some concern</div>
            <div className="legend-item"><span className="legend-dot" style={{ background: "#A32D2D" }} /><b>0–49</b> Weak — material risk</div>
          </div>
          <div className="legend-grid" style={{ marginTop: 8 }}>
            <div className="legend-item"><span className="legend-band" style={{ background: "#0F6E56" }}>A</span> Approve — strong across the board</div>
            <div className="legend-item"><span className="legend-band" style={{ background: "#2A78D6" }}>B</span> Approve, often with CGTMSE guarantee</div>
            <div className="legend-item"><span className="legend-band" style={{ background: "#B4690E" }}>C</span> Refer to review — marginal</div>
            <div className="legend-item"><span className="legend-band" style={{ background: "#A32D2D" }}>D</span> Decline / fraud review</div>
          </div>
        </div>
      </div>
    </div>
  );
}

function RawDataPanel({ gstin }: { gstin: string }) {
  const [raw, setRaw] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");

  const load = async () => {
    if (raw) return;
    setLoading(true); setErr("");
    try { setRaw(await getRawData(gstin)); }
    catch (e: any) { setErr(e.message); }
    finally { setLoading(false); }
  };

  const download = () => {
    if (!raw) return;
    const blob = new Blob([JSON.stringify(raw, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = `raw_data_${gstin}.json`; a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <details className="panel" onToggle={(e) => (e.target as HTMLDetailsElement).open && load()}>
      <summary>View the raw source data behind this score</summary>
      <div className="pbody">
        <div className="plainbox">
          <span className="plainicon">🗂️</span>
          <div><b>Full transparency:</b> these are the actual GST, bank, UPI and EPFO records the engine read to build this score.
          Nothing is hidden — every number on the card traces back to this data.</div>
        </div>
        {loading && <p className="subtle">Loading source records…</p>}
        {err && <p style={{ color: "#A32D2D", fontSize: 13 }}>Couldn't load raw data ({err}).</p>}
        {raw && (
          <>
            <div className="rawgrid">
              {raw.gst && <div className="rawbox"><b>GST</b><span>{raw.gst.returns_count} returns · declared ₹{Math.round(raw.gst.declared_annual_turnover).toLocaleString("en-IN")}</span></div>}
              {raw.bank && <div className="rawbox"><b>Bank</b><span>{raw.bank.transactions_count} transactions</span></div>}
              {raw.upi && <div className="rawbox"><b>UPI</b><span>{raw.upi.receipts_count} receipts</span></div>}
              {raw.epfo && <div className="rawbox"><b>EPFO</b><span>{raw.epfo.filings_count} filings</span></div>}
            </div>
            <button className="newbtn" style={{ margin: "10px 0", fontSize: 12 }} onClick={download}>⬇ Download full raw data (JSON)</button>
            <details className="nested">
              <summary>Preview the records</summary>
              <pre className="rawpre">{JSON.stringify(raw, null, 2).slice(0, 2600)}{JSON.stringify(raw, null, 2).length > 2600 ? "\n… download for the full file" : ""}</pre>
            </details>
          </>
        )}
      </div>
    </details>
  );
}
