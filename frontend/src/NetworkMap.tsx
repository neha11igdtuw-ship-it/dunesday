import { useEffect, useRef } from "react";
import type { Snapshot } from "./types";

export const COLORS = { clean: "#4fd1c5", suspicious: "#f5a623", compromised: "#ff3b3b", isolated: "#6b7280", crown: "#ffd66b" };
const W = 1000, H = 640;

interface Props { snap: Snapshot; selected: string | null; godView: boolean; onSelect: (id: string | null) => void }

export default function NetworkMap({ snap, selected, godView, onSelect }: Props) {
  const ref = useRef<HTMLCanvasElement>(null);
  const snapRef = useRef(snap);
  const selRef = useRef(selected);
  const godRef = useRef(godView);
  snapRef.current = snap; selRef.current = selected; godRef.current = godView;

  useEffect(() => {
    const cv = ref.current!;
    const ctx = cv.getContext("2d")!;
    let raf = 0;
    const resize = () => {
      const r = cv.getBoundingClientRect(); const d = window.devicePixelRatio || 1;
      cv.width = r.width * d; cv.height = r.height * d;
    };
    resize();
    const ro = new ResizeObserver(resize); ro.observe(cv);

    const draw = (now: number) => {
      const s = snapRef.current;
      const d = window.devicePixelRatio || 1;
      const sc = Math.min(cv.width / W, cv.height / H);
      const ox = (cv.width - W * sc) / 2, oy = (cv.height - H * sc) / 2;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, cv.width, cv.height);
      ctx.setTransform(sc, 0, 0, sc, ox, oy);
      const pos: Record<string, { x: number; y: number }> = {};
      s.nodes.forEach(n => (pos[n.id] = { x: n.x, y: n.y }));

      // subnet halos
      const subs: Record<string, { x: number; y: number; n: number }> = {};
      s.nodes.forEach(n => { const a = (subs[n.subnet] ||= { x: 0, y: 0, n: 0 }); a.x += n.x; a.y += n.y; a.n++; });
      Object.entries(subs).forEach(([name, a]) => {
        const cx = a.x / a.n, cy = a.y / a.n;
        const g = ctx.createRadialGradient(cx, cy, 10, cx, cy, 130);
        g.addColorStop(0, "rgba(245,166,35,0.07)"); g.addColorStop(1, "rgba(245,166,35,0)");
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, 130, 0, 7); ctx.fill();
        ctx.fillStyle = "rgba(245,200,120,0.55)"; ctx.font = "600 11px 'JetBrains Mono', monospace"; ctx.textAlign = "center";
        ctx.fillText(name.toUpperCase(), cx, cy + (name === "servers" ? 78 : 112) * (name === "dmz" ? 0.85 : 1));
      });

      const pathSet = new Set(s.trace.path.map(p => p[0] + ">" + p[1]));
      // edges
      s.edges.forEach((e, k) => {
        const a = pos[e.s], b = pos[e.t]; if (!a || !b) return;
        const onPath = pathSet.has(e.s + ">" + e.t) || pathSet.has(e.t + ">" + e.s);
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y);
        if (e.dead) { ctx.setLineDash([3, 5]); ctx.strokeStyle = "rgba(120,130,150,0.18)"; ctx.lineWidth = 1; }
        else if (onPath) { ctx.setLineDash([]); ctx.strokeStyle = "rgba(255,59,59,0.85)"; ctx.lineWidth = 2.4; }
        else if (e.hot) { ctx.setLineDash([]); ctx.strokeStyle = "rgba(255,90,70,0.35)"; ctx.lineWidth = 1.2; }
        else { ctx.setLineDash([]); ctx.strokeStyle = "rgba(120,200,210,0.12)"; ctx.lineWidth = 1; }
        ctx.stroke(); ctx.setLineDash([]);
        if (!e.dead && e.v > 0.1) {
          const n = e.hot ? 3 : 1;
          for (let q = 0; q < n; q++) {
            const sp = e.hot ? 1 / 900 : 1 / 2600;
            const t = ((now * sp + (k * 0.137) + q / n) % 1);
            const fwd = k % 2 === 0;
            const px = a.x + (b.x - a.x) * (fwd ? t : 1 - t), py = a.y + (b.y - a.y) * (fwd ? t : 1 - t);
            ctx.fillStyle = e.hot ? "rgba(255,120,90,0.95)" : "rgba(130,230,240,0.55)";
            ctx.beginPath(); ctx.arc(px, py, e.hot ? 2.2 : 1.5, 0, 7); ctx.fill();
          }
        }
      });

      // nodes
      const truth = new Set(s.truth);
      s.nodes.forEach(n => {
        const r = 6 + n.crit * 0.9;
        const col = COLORS[n.status];
        const pulse = (Math.sin(now / 260 + n.x) + 1) / 2;
        if (n.status === "compromised") {
          ctx.strokeStyle = `rgba(255,59,59,${0.5 - pulse * 0.4})`; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.arc(n.x, n.y, r + 5 + pulse * 12, 0, 7); ctx.stroke();
        }
        if (n.status === "suspicious") {
          ctx.strokeStyle = `rgba(245,166,35,${0.5 - pulse * 0.3})`; ctx.lineWidth = 1.5;
          ctx.beginPath(); ctx.arc(n.x, n.y, r + 4 + pulse * 6, 0, 7); ctx.stroke();
        }
        const glow = ctx.createRadialGradient(n.x, n.y, 0, n.x, n.y, r * 2.6);
        glow.addColorStop(0, col + "55"); glow.addColorStop(1, col + "00");
        ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(n.x, n.y, r * 2.6, 0, 7); ctx.fill();
        ctx.beginPath(); ctx.arc(n.x, n.y, r, 0, 7);
        ctx.fillStyle = n.status === "isolated" ? "#161a22" : col + "cc"; ctx.fill();
        ctx.lineWidth = 1.6; ctx.strokeStyle = col;
        if (n.status === "isolated") ctx.setLineDash([3, 3]);
        ctx.stroke(); ctx.setLineDash([]);
        if (n.status === "isolated") {
          ctx.strokeStyle = "#9ca3af"; ctx.lineWidth = 1.5; ctx.beginPath();
          ctx.moveTo(n.x - r * 0.5, n.y - r * 0.5); ctx.lineTo(n.x + r * 0.5, n.y + r * 0.5);
          ctx.moveTo(n.x + r * 0.5, n.y - r * 0.5); ctx.lineTo(n.x - r * 0.5, n.y + r * 0.5); ctx.stroke();
        }
        if (n.crown) { // gold crown ring
          ctx.strokeStyle = COLORS.crown; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.arc(n.x, n.y, r + 3, 0, 7); ctx.stroke();
        }
        if (godRef.current && truth.has(n.id) && n.status !== "compromised" && n.status !== "isolated") {
          ctx.strokeStyle = "#e879f9"; ctx.lineWidth = 2; ctx.setLineDash([2, 2]);
          ctx.beginPath(); ctx.arc(n.x, n.y, r + 8, 0, 7); ctx.stroke(); ctx.setLineDash([]);
        }
        if (selRef.current === n.id) {
          ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(n.x, n.y, r + 9, 0, 7); ctx.stroke();
        }
        const showLabel = n.crown || n.status !== "clean" || selRef.current === n.id || n.id === s.trace.patient_zero;
        if (showLabel) {
          ctx.fillStyle = n.id === s.trace.patient_zero ? "#ff8a80" : "rgba(235,235,245,0.85)";
          ctx.font = "500 10px 'JetBrains Mono', monospace"; ctx.textAlign = "center";
          ctx.fillText((n.id === s.trace.patient_zero ? "◉ P0 " : "") + n.id, n.x, n.y - r - 8);
        }
      });
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);

    const click = (ev: MouseEvent) => {
      const rect = cv.getBoundingClientRect();
      const sc = Math.min(rect.width / W, rect.height / H);
      const ox = (rect.width - W * sc) / 2, oy = (rect.height - H * sc) / 2;
      const x = (ev.clientX - rect.left - ox) / sc, y = (ev.clientY - rect.top - oy) / sc;
      let best: string | null = null, bd = 22;
      snapRef.current.nodes.forEach(n => { const dd = Math.hypot(n.x - x, n.y - y); if (dd < bd) { bd = dd; best = n.id; } });
      onSelect(best);
    };
    cv.addEventListener("click", click);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); cv.removeEventListener("click", click); };
  }, [onSelect]);

  return <canvas ref={ref} className="map" />;
}
