import { useEffect, useRef } from "react";
import type { NodeT, Universe } from "./types";

function heat(p: number) {
  const a = [79, 209, 197], m = [245, 166, 35], b = [255, 59, 59];
  const t = Math.min(1, Math.max(0, p));
  const [c0, c1, u] = t < 0.5 ? [a, m, t * 2] : [m, b, (t - 0.5) * 2];
  return `rgb(${c0.map((v, i) => Math.round(v + (c1[i] - v) * u)).join(",")})`;
}

function MiniMap({ nodes, u }: { nodes: NodeT[]; u: Universe }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const cv = ref.current!, ctx = cv.getContext("2d")!;
    const d = window.devicePixelRatio || 1;
    cv.width = 300 * d; cv.height = 190 * d;
    ctx.setTransform(0.3 * d, 0, 0, 0.3 * d, 0, 0);
    ctx.clearRect(0, 0, 1000, 640);
    const iso = new Set(u.isolate);
    nodes.forEach((n, i) => {
      const wasIso = n.status === "isolated" || iso.has(n.id);
      const p = u.node_prob[i] ?? 0;
      ctx.beginPath(); ctx.arc(n.x, n.y, 15 + n.crit * 1.5, 0, 7);
      if (wasIso) { ctx.fillStyle = "#12151c"; ctx.fill(); ctx.strokeStyle = "#8b93a3"; ctx.lineWidth = 6; ctx.setLineDash([10, 8]); ctx.stroke(); ctx.setLineDash([]); }
      else { ctx.fillStyle = heat(p); ctx.globalAlpha = 0.35 + 0.65 * Math.max(p, 0.25); ctx.fill(); ctx.globalAlpha = 1; }
      if (n.crown) { ctx.strokeStyle = "#ffd66b"; ctx.lineWidth = 5; ctx.beginPath(); ctx.arc(n.x, n.y, 24 + n.crit * 1.5, 0, 7); ctx.stroke(); }
    });
  }, [nodes, u]);
  return <canvas ref={ref} className="mini" />;
}

function Spark({ curve, base, h }: { curve: number[]; base: number[]; h: number }) {
  const w = 160, H = 38, mx = Math.max(h, ...base, ...curve, 1);
  const pts = (c: number[]) => c.map((v, i) => `${(i / (c.length - 1)) * w},${H - (v / mx) * (H - 3) - 1}`).join(" ");
  return (
    <svg viewBox={`0 0 ${w} ${H}`} className="spark" preserveAspectRatio="none">
      <polyline points={pts(base)} fill="none" stroke="rgba(255,255,255,0.22)" strokeDasharray="3 3" strokeWidth="1.2" />
      <polyline points={pts(curve)} fill="none" stroke="#f5a623" strokeWidth="2" />
    </svg>
  );
}

interface Props { nodes: NodeT[]; universes: Universe[]; horizon: number; rollouts: number; age: number | null; contained: boolean; onExecute: (id: string) => void }

export default function MultiversePanel({ nodes, universes, horizon, rollouts, age, contained, onExecute }: Props) {
  const base = universes.find(u => u.id === "none");
  const sorted = [...universes].sort((a, b) => a.cost - b.cost);
  const rank = (id: string) => sorted.findIndex(u => u.id === id) + 1;
  return (
    <div className="mv-grid">
      {universes.map(u => (
        <div key={u.id} className={"uni" + (u.recommended ? " rec" : "") + (u.id === "none" ? " none" : "")}>
          <div className="uni-head">
            <span className="uni-name">{u.name}</span>
            {u.recommended ? <span className="tag rec">RECOMMENDED</span> : <span className="tag">#{rank(u.id)}</span>}
          </div>
          <MiniMap nodes={nodes} u={u} />
          <Spark curve={u.curve} base={base?.curve ?? u.curve} h={nodes.length} />
          <div className="uni-stats">
            <div><b>{u.exp_compromised}</b><span>hosts lost</span></div>
            <div><b>{Math.round(u.crown_breach * 100)}%</b><span>crown breach</span></div>
            <div><b>{u.disruption}</b><span>downtime</span></div>
            <div><b>{u.cost}</b><span>total cost</span></div>
          </div>
          <p className="uni-desc">{u.desc}</p>
          {u.id !== "none" && (
            <button className={"btn " + (u.recommended ? "primary" : "ghost")} disabled={contained} onClick={() => onExecute(u.id)}>
              {u.recommended ? "Approve & execute" : "Execute"}{u.hosts_saved > 0 ? ` · saves ~${u.hosts_saved} hosts` : ""}
            </button>
          )}
        </div>
      ))}
      <div className="mv-foot">{rollouts} Monte-Carlo rollouts × {horizon}s horizon per universe · forked from detector belief · forecast age {age ?? 0}s</div>
    </div>
  );
}
