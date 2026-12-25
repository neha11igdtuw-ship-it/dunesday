import { useCallback, useEffect, useState } from "react";
import NetworkMap from "./NetworkMap";
import MultiversePanel from "./Multiverse";
import Assistant from "./Assistant";
import type { Snapshot } from "./types";

const api = (path: string, body?: unknown) =>
  fetch("/api/" + path, { method: body === undefined && !["reset", "multiverse"].includes(path) ? "GET" : "POST", headers: { "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) }).then(r => r.json());

const SCENARIOS = [
  { id: "ransomware", label: "Ransomware chain", icon: "🔒" },
  { id: "data_exfil", label: "Data exfiltration", icon: "📤" },
  { id: "iot_botnet", label: "IoT botnet pivot", icon: "📡" },
  { id: "stealth_apt", label: "Stealth APT", icon: "🕵️" },
];

export default function App() {
  const [snap, setSnap] = useState<Snapshot | null>(null);
  const [online, setOnline] = useState(false);
  const [sel, setSel] = useState<string | null>(null);
  const [god, setGod] = useState(false);
  const [report, setReport] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [answer, setAnswer] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let ws: WebSocket, stop = false, t: number;
    const connect = () => {
      ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
      ws.onopen = () => setOnline(true);
      ws.onmessage = e => setSnap(JSON.parse(e.data));
      ws.onclose = () => { setOnline(false); if (!stop) t = window.setTimeout(connect, 1000); };
    };
    connect();
    return () => { stop = true; clearTimeout(t); ws?.close(); };
  }, []);

  const onSelect = useCallback((id: string | null) => setSel(id), []);
  if (!snap) return <div className="boot">{online ? "Syncing…" : "Connecting to SIETCH core… (a sleeping free server can take about a minute to wake)"}</div>;

  const m = snap.metrics;
  const node = snap.nodes.find(n => n.id === sel);
  const nodeAlerts = snap.alerts.filter(a => a.host === sel);
  const threat = !!snap.scenario && snap.trace.suspects.length > 0;
  const state = snap.contained ? "CONTAINED" : threat ? "UNDER ATTACK" : "NOMINAL";
  const flagged = snap.nodes.filter(n => n.status === "compromised" || n.status === "isolated").length;

  const doReport = async () => { setBusy(true); const r = await api("report"); setReport(r.markdown); setBusy(false); };
  const doAsk = async () => { if (!q.trim()) return; setBusy(true); const r = await api("ask", { q }); setAnswer(r.answer); setBusy(false); };

  return (
    <div className="app">
      <header className="top">
        <div className="brand"><span className="logo">◐</span><div><h1>SIETCH</h1><small>Multiverse Response Engine</small></div></div>
        <div className={"state " + (snap.contained ? "ok" : threat ? "bad" : "calm")}>{state}</div>
        <div className="clock">T+{snap.tick}s</div>
        <div className="spacer" />
        <div className="redteam">
          <span className="lbl">RED TEAM</span>
          {SCENARIOS.map(s => (
            <button key={s.id} className="btn atk" disabled={!!snap.scenario} onClick={() => api("attack", { scenario: s.id })}>{s.icon} {s.label}</button>
          ))}
        </div>
        <label className="toggle"><input type="checkbox" checked={snap.autopilot} onChange={e => api("autopilot", { on: e.target.checked })} /><span>Autopilot</span></label>
        <label className="toggle"><input type="checkbox" checked={god} onChange={e => setGod(e.target.checked)} /><span>God view</span></label>
        <button className="btn ghost" onClick={() => { setSel(null); setReport(null); setAnswer(null); api("reset"); }}>Reset</button>
      </header>

      <section className="kpis">
        <Kpi label="Hosts monitored" value={snap.nodes.length} />
        <Kpi label="Flagged / contained" value={flagged} tone={flagged ? "bad" : undefined} />
        <Kpi label="Crown jewels breached" value={snap.scenario ? m.crown_breached : "–"} tone={m.crown_breached ? "bad" : undefined} sub="DC · DB · file server" />
        <Kpi label="Time to detect" value={m.ttd != null ? `${m.ttd}s` : "–"} />
        <Kpi label="Time to contain" value={m.ttc != null ? `${m.ttc}s` : "–"} tone={m.ttc != null ? "ok" : undefined} />
        <Kpi label="Forecast if ignored" value={m.baseline_expected != null ? `${m.baseline_expected} hosts` : "–"} sub="Monte-Carlo, 40s" />
        <Kpi label="Hosts saved" value={m.hosts_saved != null ? m.hosts_saved : "–"} tone={m.hosts_saved ? "ok" : undefined} sub="vs doing nothing" />
        <Kpi label="Detection P / R" value={m.precision != null ? `${m.precision} / ${m.recall}` : `${m.model.precision} / ${m.model.recall}`} sub={m.precision != null ? "live vs ground truth" : "held-out synthetic"} />
      </section>

      <main className="main">
        <div className="map-card">
          <NetworkMap snap={snap} selected={sel} godView={god} onSelect={onSelect} />
          <div className="legend">
            <i style={{ background: "#4fd1c5" }} />clean <i style={{ background: "#f5a623" }} />suspicious <i style={{ background: "#ff3b3b" }} />compromised <i className="dash" />isolated <i className="crown" />crown jewel
            {snap.trace.patient_zero && <span className="p0">◉ patient zero: {snap.trace.patient_zero}</span>}
          </div>
          {!snap.scenario && <div className="hint">Network nominal. Launch an attack from <b>RED TEAM</b> to watch SIETCH detect, trace and fork the future.</div>}
        </div>

        <aside className="side">
          {node && (
            <div className="card">
              <h3>{node.id} <small>{node.role} · {node.subnet}</small><button className="x" onClick={() => setSel(null)}>×</button></h3>
              <div className="chips">
                <span className={"chip " + node.status}>{node.status}</span>
                <span className="chip">P(compromised) {Math.round(node.posterior * 100)}%</span>
                <span className="chip">anomaly {Math.round(node.anomaly * 100)}%</span>
                {node.label !== "normal" && <span className="chip">{node.label}</span>}
              </div>
              <table className="feat"><tbody>
                {Object.entries(node.features).map(([k, v]) => <tr key={k}><td>{k}</td><td>{v}</td></tr>)}
              </tbody></table>
              {nodeAlerts.slice(-1).map(a => (
                <div key={a.id} className="why"><b>Why flagged · {a.mitre}</b>{a.why.map(w => <div key={w.feature}>{w.nice}: {w.value} <span>(baseline {w.baseline}, {w.z > 0 ? "+" : ""}{w.z}σ)</span></div>)}</div>
              ))}
            </div>
          )}
          <div className="card grow">
            <h3>Alerts <small>{snap.alerts.length}</small></h3>
            <div className="feed">
              {snap.alerts.length === 0 && <div className="empty">No alerts.</div>}
              {[...snap.alerts].reverse().map(a => (
                <div key={a.id} className={"alert " + a.severity} onClick={() => setSel(a.host)}>
                  <div><b>{a.host}</b><span className="mitre">{a.mitre}</span><span className="t">T+{a.tick}s</span></div>
                  <div className="tech">{a.technique} · {a.stage}</div>
                </div>
              ))}
            </div>
          </div>
          <div className="card">
            <h3>AI analyst</h3>
            <div className="ask"><input value={q} placeholder="How did they get in?" onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === "Enter" && doAsk()} />
              <button className="btn ghost" onClick={doAsk} disabled={busy}>Ask</button></div>
            {answer && <p className="answer">{answer}</p>}
            <button id="report-btn" className="btn ghost wide" onClick={doReport} disabled={busy || !snap.scenario}>Generate incident report</button>
          </div>
        </aside>
      </main>

      <section className="mv">
        <div className="mv-title">
          <h2>The Multiverse <small>parallel futures, one decision</small></h2>
          {snap.multiverse?.universes.length ? <button className="btn ghost" onClick={() => api("multiverse")}>Re-fork now</button> : null}
        </div>
        {snap.multiverse?.universes.length ? (
          <MultiversePanel nodes={snap.nodes} universes={snap.multiverse.universes} horizon={snap.multiverse.horizon} rollouts={snap.multiverse.rollouts}
            age={snap.mv_age} contained={snap.contained} onExecute={id => api("respond", { universe: id })} />
        ) : (
          <div className="empty big">{snap.contained ? "Threat contained. No futures left to fork." : "No threat detected. When SIETCH flags a compromise it forks the network into parallel universes and simulates each response before you commit."}</div>
        )}
      </section>

      <section className="log card">
        <h3>Incident timeline</h3>
        <div className="loglist">
          {[...snap.log].reverse().map((l, i) => <div key={i} className={"l " + l.kind}><span>T+{l.tick}s</span>{l.text}</div>)}
        </div>
      </section>

      <Assistant snap={snap} />

      {report && (
        <div className="modal" onClick={() => setReport(null)}>
          <div className="sheet" onClick={e => e.stopPropagation()}>
            <button className="x" onClick={() => setReport(null)}>×</button>
            <pre>{report}</pre>
            <button className="btn primary" onClick={() => navigator.clipboard.writeText(report)}>Copy Markdown</button>
          </div>
        </div>
      )}
    </div>
  );
}

function Kpi({ label, value, sub, tone }: { label: string; value: string | number; sub?: string; tone?: string }) {
  return <div className={"kpi " + (tone ?? "")}><span>{label}</span><b>{value}</b>{sub && <small>{sub}</small>}</div>;
}
