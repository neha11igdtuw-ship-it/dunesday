import { useEffect, useRef, useState } from "react";
import type { Snapshot } from "./types";

/* In-app guide: rule-based, so it works offline and never invents a step.
   It reads the live snapshot to say what to do next and highlights the control to use. */

interface Step { key: string; text: string; target?: string }
interface Msg { from: "bot" | "me"; text: string; target?: string }

export function nextStep(s: Snapshot): Step {
  if (s.contained) return { key: "contained", target: "#report-btn", text: "The threat is contained. Click “Generate incident report” for the write-up, then “Reset” to try another attack." };
  if (!s.scenario) return { key: "idle", target: ".redteam", text: "Start by picking an attack under RED TEAM. “Ransomware chain” is a good first one." };
  if (!s.trace.suspects.length) return { key: "waiting", target: ".map-card", text: "The attack is running. Watch the map; the first alert usually appears within a few seconds." };
  if (s.autopilot) return { key: "autopilot", target: ".log", text: "Autopilot is on, so SIETCH will pick and run a response itself. Follow it in the incident timeline." };
  if (s.decisions.length) return { key: "responded", target: ".mv", text: "Your response is in place. Watch the map. If the attack is still spreading, compare the new futures and execute another." };
  if (s.multiverse?.universes.length) return { key: "decide", target: ".uni.rec", text: "Threat detected. Compare the futures, then click “Approve & execute” on the RECOMMENDED card. Act quickly, the attack keeps spreading." };
  return { key: "detected", target: ".feed", text: "Threat detected. Click an alert to see why that host was flagged. The Multiverse options appear in a moment." };
}

const TOPICS: { q: string; match: RegExp; a: string; target?: string }[] = [
  { q: "How do I use this?", match: /how (do|to).*(use|work|start|run)|tour|help|begin|guide|steps/i, target: ".redteam",
    a: "1. Pick an attack under RED TEAM.\n2. Wait for alerts; click one to see why it fired.\n3. Compare the futures in the Multiverse.\n4. Click “Approve & execute” on the recommended one.\n5. Generate the incident report, then Reset." },
  { q: "What is the Multiverse?", match: /multiverse|universe|future|card|recommend/i, target: ".mv",
    a: "SIETCH copies the network as it currently believes it to be, tries six responses, and simulates each 300 times over 40 seconds. Each card shows hosts lost, crown-jewel breach chance, downtime and total cost. Lowest cost is recommended." },
  { q: "What do the colours mean?", match: /colou?r|legend|map|circle|dot|ring|crown/i, target: ".legend",
    a: "Teal is clean, orange is suspicious, red is compromised, a dashed ring is isolated, and a gold ring marks a crown jewel (domain controller, database, file server). Click any host for its details." },
  { q: "Autopilot and God view?", match: /auto ?pilot|god|toggle/i, target: ".toggle",
    a: "Autopilot lets SIETCH execute the recommended response without waiting for you. God view reveals which hosts are truly compromised, so you can check the detector; a real defender would not see this." },
  { q: "What do the numbers mean?", match: /number|kpi|metric|precision|recall|time to|saved|forecast/i, target: ".kpis",
    a: "Time to detect and contain are simulation seconds from attack start. “Forecast if ignored” is the expected hosts lost with no action, and “Hosts saved” compares your result with it. P / R is detection precision and recall." },
  { q: "Is this real data?", match: /real|data|simulat|fake|accura/i,
    a: "No. The network, traffic and attacks are simulated, and the models are trained on that synthetic data. Treat the accuracy figures as a prototype result, not real-world performance." },
];

const NEXT = "What should I do now?";

function glow(selector?: string) {
  const el = selector ? document.querySelector(selector) : null;
  if (!el) return;
  el.scrollIntoView({ behavior: "smooth", block: "nearest" });
  el.classList.add("glow");
  window.setTimeout(() => el.classList.remove("glow"), 2600);
}

export default function Assistant({ snap }: { snap: Snapshot }) {
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState<Msg[]>([{ from: "bot", text: "Hi, I’m your SIETCH guide. I’ll walk you through each step. Ask me anything, or follow along." }]);
  const [q, setQ] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const step = nextStep(snap);
  const post = (...m: Msg[]) => setMsgs(prev => [...prev, ...m].slice(-30));

  // Follow the user: announce the new step whenever the situation changes.
  const said = useRef("");
  useEffect(() => {
    if (!open || said.current === step.key) return;
    said.current = step.key;
    post({ from: "bot", text: step.text, target: step.target });
    glow(step.target);
  }, [open, step.key]);

  // Make room for the panel so it never covers the control it is pointing at.
  useEffect(() => { document.body.classList.toggle("guide-open", open); }, [open]);

  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [msgs, open]);

  const ask = async (text: string) => {
    if (!text.trim()) return;
    setQ("");
    const mine: Msg = { from: "me", text };
    const topic = TOPICS.find(t => t.q === text) ?? (/now|next|stuck/i.test(text) ? undefined : TOPICS.find(t => t.match.test(text)));
    if (topic) { post(mine, { from: "bot", text: topic.a, target: topic.target }); glow(topic.target); return; }
    if (/now|next|stuck/i.test(text)) { post(mine, { from: "bot", text: step.text, target: step.target }); glow(step.target); return; }
    post(mine);
    if (!snap.trace.suspects.length) { post({ from: "bot", text: "I can explain the screen or tell you the next step. Try one of the buttons below. Questions about an attack work once one is detected." }); return; }
    try {
      const r = await fetch("/api/ask", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ q: text }) }).then(x => x.json());
      post({ from: "bot", text: r.answer });
    } catch {
      post({ from: "bot", text: "I couldn’t reach the backend. Check that it is running, then try again." });
    }
  };

  if (!open) return <button className="bot-fab" onClick={() => setOpen(true)}>💬 Need help? Ask the guide</button>;

  return (
    <div className="bot" role="dialog" aria-label="SIETCH guide">
      <div className="bot-head"><b>SIETCH guide</b><button aria-label="Close guide" onClick={() => setOpen(false)}>×</button></div>
      <div className="bot-feed" aria-live="polite">
        {msgs.map((m, i) => (
          <div key={i} className={"msg from-" + m.from}>
            {m.text}
            {m.target && <button className="show" onClick={() => glow(m.target)}>Show me</button>}
          </div>
        ))}
        <div ref={end} />
      </div>
      <div className="bot-chips">{[NEXT, ...TOPICS.map(t => t.q)].map(c => <button key={c} onClick={() => ask(c)}>{c}</button>)}</div>
      <form className="ask" onSubmit={e => { e.preventDefault(); ask(q); }}>
        <input value={q} aria-label="Ask the guide" placeholder="Type a question…" onChange={e => setQ(e.target.value)} />
        <button className="btn ghost">Send</button>
      </form>
    </div>
  );
}
