export interface NodeT {
  id: string; role: string; subnet: string; x: number; y: number; crit: number; crown: boolean;
  status: "clean" | "suspicious" | "compromised" | "isolated";
  posterior: number; anomaly: number; label: string; stage: string; features: Record<string, number>;
}
export interface EdgeT { s: string; t: string; v: number; hot: boolean; dead: boolean }
export interface Why { feature: string; nice: string; z: number; value: number; baseline: number }
export interface AlertT {
  id: number; tick: number; host: string; role: string; label: string; severity: "critical" | "high" | "medium";
  mitre: string; technique: string; stage: string; why: Why[]; confidence: number;
}
export interface LogT { tick: number; kind: string; text: string }
export interface Universe {
  id: string; name: string; desc: string; isolate: string[]; creds: boolean; curve: number[];
  exp_compromised: number; p95: number; crown_breach: number; exp_loss: number; disruption: number; cost: number;
  node_prob: number[]; hosts_isolated: number; saved: number; hosts_saved: number; recommended: boolean;
}
export interface Multiverse { universes: Universe[]; recommended: string | null; horizon: number; rollouts: number; patient_zero?: string; suspects: string[] }
export interface Metrics {
  compromised: number; crown_breached: number; isolated: number; precision: number | null; recall: number | null;
  ttd: number | null; ttc: number | null; baseline_expected: number | null; hosts_saved: number | null;
  model: { precision: number; recall: number; type_accuracy: number; samples: number };
}
export interface Snapshot {
  tick: number; scenario: string | null; scenario_name: string | null; nodes: NodeT[]; edges: EdgeT[];
  alerts: AlertT[]; log: LogT[]; trace: { patient_zero: string | null; path: [string, string][]; suspects: string[] };
  multiverse: Multiverse | null; mv_age: number | null; autopilot: boolean; creds_revoked: boolean; contained: boolean;
  decisions: { tick: number; universe: string; name: string; by: string }[]; metrics: Metrics; truth: string[]; entry: string | null;
}
