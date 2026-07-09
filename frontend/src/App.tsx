import { useState, useEffect } from "react";
import type { AppRow, DocsResponse, HealthCard } from "./types";
import { BAND_COLOR } from "./types";
import { getApplications, getDocuments, scoreById, scoreUploaded } from "./api";
import { TopBar, Footer, initials } from "./components";
import { HealthCardView } from "./HealthCardView";

type Screen =
  | { name: "login" }
  | { name: "dashboard" }
  | { name: "new" }
  | { name: "documents"; id: string }
  | { name: "extract"; id?: string; file?: File }
  | { name: "card"; card: HealthCard; from: string };

export default function App() {
  const [screen, setScreen] = useState<Screen>({ name: "login" });
  return (
    <>
      {screen.name === "login" && <Login onNext={() => setScreen({ name: "dashboard" })} />}
      {screen.name === "dashboard" && <Dashboard go={setScreen} />}
      {screen.name === "new" && <NewApplication go={setScreen} />}
      {screen.name === "documents" && <Documents id={screen.id} go={setScreen} />}
      {screen.name === "extract" && <Extract id={screen.id} file={screen.file} go={setScreen} />}
      {screen.name === "card" && <CardScreen card={screen.card} from={screen.from} go={setScreen} />}
    </>
  );
}

function Login({ onNext }: { onNext: () => void }) {
  return (
    <div className="login">
      <div className="login-card">
        <div className="login-logo">₹</div>
        <h1>MSME Lead &amp; Health Score</h1>
        <div className="tag">Lead, Health Score &amp; Soft Appraisal Portal</div>
        <div className="sub">Alternate-Data Credit Assessment for Relationship Managers</div>
        <label>Officer ID</label><input defaultValue="officer.demo" />
        <label>Password</label><input type="password" defaultValue="password" />
        <button className="btn" onClick={onNext}>Sign in</button>
        <div className="hint">Demo portal · click Sign in to continue</div>
      </div>
      <div className="login-footer"><Footer light /></div>
    </div>
  );
}

function Dashboard({ go }: { go: (s: Screen) => void }) {
  const [rows, setRows] = useState<AppRow[] | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { getApplications().then(setRows).catch((e) => setErr(e.message)); }, []);
  const n = rows?.length || 0;
  const approve = rows?.filter((r) => r.band === "A" || r.band === "B").length || 0;
  const review = rows?.filter((r) => r.band === "C").length || 0;
  const decline = rows?.filter((r) => r.band === "D").length || 0;
  return (
    <>
      <TopBar />
      <div className="wrap">
        <div className="pagehead">
          <div>
            <h2>Loan Applications</h2>
            <div className="subh">MSME applications scored from alternate data — click any application to open its Health Card.</div>
          </div>
          <button className="newbtn" onClick={() => go({ name: "new" })}>+ New Application</button>
        </div>
        {err && <div className="hintbar" style={{ background: "#FCEBEB", color: "#A32D2D" }}>Cannot reach the scoring API ({err}). Is the backend running on port 8000?</div>}
        {!rows && !err && <div className="loading">Loading applications…</div>}
        {rows && (
          <>
            <div className="tiles">
              <div className="tile"><div className="n">{n}</div><div className="l">Applications</div></div>
              <div className="tile"><div className="n" style={{ color: "#0F6E56" }}>{approve}</div><div className="l">Approvable (A / B)</div></div>
              <div className="tile"><div className="n" style={{ color: "#B4690E" }}>{review}</div><div className="l">Refer / review (C)</div></div>
              <div className="tile"><div className="n" style={{ color: "#A32D2D" }}>{decline}</div><div className="l">Declined / fraud (D)</div></div>
            </div>
            <div className="hintbar">Tip — open <b>Meera Fabrication Works</b> (the inclusion win) and <b>Apex Trading Co.</b> (fraud caught) to see the range.</div>
            <div className="applbl">Applications queue</div>
            {rows.map((r) => {
              const bc = BAND_COLOR[r.band];
              const scol = r.composite >= 70 ? "#0F6E56" : r.composite >= 55 ? "#B4690E" : "#A32D2D";
              return (
                <div className="approw" key={r.id} onClick={() => go({ name: "documents", id: r.id })}>
                  <div className="apident">
                    <div className="apavatar" style={{ background: bc + "1A", color: bc }}>{initials(r.name)}</div>
                    <div>
                      <div className="apname">{r.name}</div>
                      <div className="apmeta">{r.sector} · Tier {r.tier}</div>
                    </div>
                  </div>
                  <div className="apright">
                    <div>
                      <div className="apscore" style={{ color: scol }}>{Math.round(r.composite)}<span>/100</span></div>
                      <div className="apscorelbl">Health score</div>
                    </div>
                    <div className="apband" style={{ background: bc }}>BAND {r.band}</div>
                    <div className="apstatus">{r.status}</div>
                    <div className="apchev">›</div>
                  </div>
                </div>
              );
            })}
          </>
        )}
        <Footer />
      </div>
    </>
  );
}

function NewApplication({ go }: { go: (s: Screen) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const samples = [
    { name: "sample_application_Meera.json", label: "Meera Fabrication Works", note: "Genuine thin-file borrower" },
    { name: "sample_application_Apex.json", label: "Apex Trading Co.", note: "Contains fraud signals" },
  ];
  return (
    <>
      <TopBar />
      <div className="wrap">
        <button className="backbtn" onClick={() => go({ name: "dashboard" })} style={{ marginBottom: 14 }}>‹ Back to Applications</button>
        <div className="pagehead"><div><h2>New Application</h2>
          <div className="subh">Assess a new MSME by submitting its alternate-data documents.</div></div></div>
        <div className="hintbar">In production, the borrower consents via the Account Aggregator and their GST, bank, UPI and EPFO records flow in automatically. To try it here: download a sample below, then upload it.</div>
        <div className="applbl">Step 1 · Download a sample application document</div>
        <div style={{ display: "flex", gap: 12, marginBottom: 20, flexWrap: "wrap" }}>
          {samples.map((s) => (
            <div key={s.name} style={{ flex: 1, minWidth: 240, background: "#fff", borderRadius: 12, padding: 16, boxShadow: "0 1px 3px rgba(16,40,34,.06)" }}>
              <div style={{ fontWeight: 700, fontSize: 14 }}>{s.label}</div>
              <div style={{ fontSize: 12, color: "#5C6B67", margin: "3px 0 10px" }}>{s.note}</div>
              <a className="newbtn" style={{ display: "inline-block", fontSize: 12 }} href={`/samples/${s.name}`} download>⬇ Download {s.name}</a>
            </div>
          ))}
        </div>
        <div className="applbl">Step 2 · Upload the document to assess</div>
        <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(16,40,34,.06)" }}>
          <input type="file" accept=".json" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          {file && (
            <button className="newbtn" style={{ marginLeft: 12 }} onClick={() => go({ name: "extract", file })}>
              ⚙ Extract &amp; Analyse →
            </button>
          )}
        </div>
        <Footer />
      </div>
    </>
  );
}

function Documents({ id, go }: { id: string; go: (s: Screen) => void }) {
  const [docs, setDocs] = useState<DocsResponse | null>(null);
  useEffect(() => { getDocuments(id).then(setDocs); }, [id]);
  if (!docs) return (<><TopBar /><div className="wrap"><div className="loading">Loading documents…</div></div></>);
  const present = docs.documents.filter((d) => d.present).length;
  return (
    <>
      <TopBar />
      <div className="wrap">
        <button className="backbtn" onClick={() => go({ name: "dashboard" })} style={{ marginBottom: 14 }}>‹ Back to Applications</button>
        <div className="pagehead"><div><h2>{docs.name}</h2>
          <div className="subh">{docs.sector} · Tier {docs.tier} · {docs.gstin}</div></div></div>
        <div className="stepbar">
          <div className="step active">1 · Documents on file</div>
          <div className="step">2 · Extract &amp; analyse</div>
          <div className="step">3 · Financial Health Card</div>
        </div>
        <div className="subh" style={{ marginBottom: 14 }}><b>{present} data source(s) available.</b> The raw records the applicant already leaves — no audited financials required.</div>
        {docs.documents.map((d, i) => (
          <div className={`doc ${d.present ? "" : "absent"}`} key={i}>
            <div className="docicon">{d.present ? "📄" : "—"}</div>
            <div>
              <div className="doctitle">{d.type}</div>
              <div className="docsub">{d.sub}</div>
              <div className="docmeta">{d.meta}</div>
            </div>
            <div className={`docstat ${d.present ? "ok" : "none"}`}>{d.present ? "Available" : "Not on file"}</div>
          </div>
        ))}
        <div className="extractbar">
          <p>The engine will read these documents, extract ~20 signals across GST, Bank, UPI and EPFO, and compute the Financial Health Card.</p>
          <button className="newbtn" onClick={() => go({ name: "extract", id })}>⚙ Extract &amp; Analyse →</button>
        </div>
        <Footer />
      </div>
    </>
  );
}

function Extract({ id, file, go }: { id?: string; file?: File; go: (s: Screen) => void }) {
  const [step, setStep] = useState(0);
  const [card, setCard] = useState<HealthCard | null>(null);
  const [err, setErr] = useState("");
  const steps = [
    "Reading GST returns", "Parsing bank statement", "Analysing UPI network",
    "Checking EPFO filings", "Cross-verifying sources", "Scoring & calibrating",
  ];
  useEffect(() => {
    const p = id ? scoreById(id) : file ? scoreUploaded(file) : Promise.reject(new Error("no input"));
    p.then(setCard).catch((e) => setErr(e.message));
  }, [id, file]);
  useEffect(() => {
    if (step < steps.length) { const t = setTimeout(() => setStep(step + 1), 650); return () => clearTimeout(t); }
    else if (card) { const t = setTimeout(() => go({ name: "card", card, from: id ? "documents:" + id : "new" }), 700); return () => clearTimeout(t); }
  }, [step, card]);
  return (
    <>
      <TopBar />
      <div className="ewrap">
        <div className="ehead"><h2>Extracting &amp; Analysing</h2><p>Reading documents and computing the Financial Health Card</p></div>
        {err && <div className="hintbar" style={{ background: "#FCEBEB", color: "#A32D2D" }}>Error: {err}. Is the backend running?</div>}
        <div className="ebar"><div className="efill" style={{ width: `${(Math.min(step, steps.length) / steps.length) * 100}%` }} /></div>
        {steps.map((s, i) => (
          <div className={`estep ${i < step ? "done" : i === step ? "on" : ""}`} key={i}>
            {i < step ? <div className="etick">✓</div> : i === step ? <div className="espin" /> : <div className="ewait" />}
            <div><div className="etitle">{s}</div></div>
          </div>
        ))}
      </div>
    </>
  );
}

function CardScreen({ card, from, go }: { card: HealthCard; from: string; go: (s: Screen) => void }) {
  const goBack = () => go(from.startsWith("documents:") ? { name: "documents", id: from.split(":")[1] } : { name: "dashboard" });
  return (
    <>
      <TopBar />
      <div className="wrap">
        <div style={{ display: "flex", gap: 10, marginBottom: 16 }}>
          <button className="backbtn" onClick={goBack}>‹ Back</button>
          <button className="backbtn" onClick={() => go({ name: "dashboard" })}>⌂ Dashboard</button>
        </div>
        <HealthCardView card={card} />
        <Footer />
      </div>
    </>
  );
}
