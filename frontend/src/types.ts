// types.ts — typed data contracts matching the FastAPI responses

export interface AppRow {
  id: string;
  name: string;
  sector: string;
  tier: number;
  composite: number;
  band: "A" | "B" | "C" | "D";
  status: string;
}

export interface DocItem {
  type: string;
  sub: string;
  meta: string;
  present: boolean;
}

export interface DocsResponse {
  name: string;
  sector: string;
  tier: number;
  gstin: string;
  documents: DocItem[];
}

export interface BreakdownItem {
  dim: string;
  name: string;
  source: string;
  score: number | null;
  meaning: string;
  drivers: string[];
  signals: { label: string; score: number }[];
}

export interface BenchmarkItem {
  score: number;
  peer_median: number;
  delta: number;
  percentile: number;
}

export interface NetworkNode { id: string; type: string; }
export interface NetworkEdge { src: string; dst: string; amount: number; fraud: boolean; }
export interface Network { nodes: NetworkNode[]; edges: NetworkEdge[]; has_fraud_loop: boolean; }

export interface Appraisal {
  assessed_turnover: number;
  nayak_wc_limit: number;
  drawing_power: number;
  annual_surplus: number;
  dscr: number | null;
  foir: number | null;
  requested_limit: number;
  recommended_limit: number;
  verdict: string;
  serviceable: boolean;
  narrative: string;
}

export interface ModelInfo {
  pd: number;
  baseRate: number;
  nudge: number;
  drivers: [string, number][];
  validation: { auc: number; gini: number; ks: number; n_train: number; n_test: number };
  ivTable: [string, number, string][];
}

export interface HealthCard {
  name: string;
  gstin: string;
  sector: string;
  tier: number;
  composite: number;
  band: "A" | "B" | "C" | "D";
  confidence: string;
  outcome: string;
  reasons: string[];
  gatesFired: string[];
  subScores: Record<string, number>;
  mlAdjustment: { dimension: string; before: number; after: number; adjustment: number } | null;
  dimMeta: Record<string, { name: string; source: string; desc: string }>;
  breakdown: BreakdownItem[];
  cashflow: {
    rows: { period: string; inflow: number; outflow: number; net: number; closing_balance: number }[];
    summary: { total_inflow: number; total_outflow: number; net_surplus: number; positive_months: number; total_months: number };
  };
  benchmark: Record<string, BenchmarkItem>;
  network: Network;
  figures: [string, string, string][];
  observations: [string, string][];
  products: [string, string][];
  appraisal: Appraisal;
  model: ModelInfo;
  calc: {
    tier: number;
    dimensions: { dim: string; name: string; score: number; weight: number; contribution: number }[];
    composite: number;
    example: { signal: string; raw: string; score: number; anchor: [number, number][] } | null;
    withinWeights: Record<string, Record<string, number>>;
  };
}

export const BAND_COLOR: Record<string, string> = {
  A: "#0F6E56", B: "#2A78D6", C: "#B4690E", D: "#A32D2D",
};
