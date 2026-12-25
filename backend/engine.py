"""Orchestrates World + Detector + Multiverse into one stream of snapshots."""
from __future__ import annotations

import json
import os
import urllib.request

import numpy as np

import multiverse
from detect import KILL_CHAIN, LABELS, MITRE, Detector
from sim import FEATURES, SCENARIOS, World

SEV_RANK = {"critical": 3, "high": 2, "medium": 1}


class Engine:
    def __init__(self):
        self.world = World()
        self.det = Detector()
        self.autopilot = False
        self.reset()

    # ------------------------------------------------------------------
    def reset(self):
        self.world.reset()
        self.det.reset()
        self.alerts: list[dict] = []
        self._alert_keys: set[tuple] = set()
        self.log: list[dict] = []          # defender-visible timeline
        self.mv: dict | None = None
        self.mv_tick = -99
        self.first_mv_tick: int | None = None
        self.decisions: list[dict] = []
        self.last_post = np.zeros(self.world.N)
        self.last = None
        self.trace = dict(patient_zero=None, path=[], suspects=[])
        self.contained_tick: int | None = None
        self.baseline_expected: float | None = None
        self.X = np.zeros((self.world.N, len(FEATURES)))
        self.analysis = dict(posterior=self.last_post, anomaly=np.zeros(self.world.N), labels=["normal"] * self.world.N, why={})
        self.event("system", "Network nominal. SIETCH monitoring %d hosts." % self.world.N)

    def event(self, kind: str, text: str):
        self.log.append(dict(tick=self.world.tick, kind=kind, text=text))

    def launch(self, scenario: str):
        if self.world.scenario:
            return
        self.world.launch(scenario)

    # ------------------------------------------------------------------
    def tick(self) -> dict:
        w = self.world
        X = w.step()
        self.X = X
        a = self.det.analyse(w.nodes, X, w.isolated, w.W, w.tick)
        self.analysis = a
        self.last_post = a["posterior"]
        self.trace = self.det.trace(w.nodes, w.W, a["posterior"])
        self._make_alerts(a)
        self._auto_multiverse()
        self._check_contained()
        snap = self.snapshot(X)
        self.last = snap
        return snap

    def _make_alerts(self, a):
        w = self.world
        for i, n in enumerate(w.nodes):
            hid = n["id"]
            lab = self.det.label.get(hid)
            if not lab or hid not in self.det.first_alert or w.isolated[i]:
                continue
            key = (hid, lab)
            if key in self._alert_keys:
                continue
            self._alert_keys.add(key)
            sev = "critical" if (n["crown"] or lab in ("encrypt", "exfil")) else ("high" if lab != "bruteforce" else "medium")
            m = MITRE[lab]
            al = dict(id=len(self.alerts) + 1, tick=w.tick, host=hid, role=n["role"], label=lab, severity=sev,
                      mitre=m[0], technique=m[1], stage=KILL_CHAIN[lab],
                      why=a["why"].get(hid, []), confidence=round(float(a["posterior"][i]), 2))
            self.alerts.append(al)
            self.event("alert", f"{sev.upper()} · {hid} · {m[1]} ({m[0]})")

    def _suspect_count(self):
        return len(self.trace["suspects"])

    def _auto_multiverse(self):
        t = self.world.tick
        if not self._suspect_count():
            return
        if self.contained_tick is not None:
            return
        due = self.mv is None or t - self.mv_tick >= 4
        if due:
            self.run_multiverse()
            if self.first_mv_tick is None and self.mv and self.mv["universes"]:
                self.first_mv_tick = t
                base = next(u for u in self.mv["universes"] if u["id"] == "none")
                self.baseline_expected = base["exp_compromised"]
                self.event("multiverse", f"Forked {len(self.mv['universes'])} universes ({self.mv['rollouts']} rollouts each).")
        if self.autopilot and self.mv and self.mv["universes"] and self.first_mv_tick is not None and t - self.first_mv_tick >= 3:
            rec = self.mv["recommended"]
            if rec != "none":
                self.respond(rec, by="autopilot")

    def run_multiverse(self):
        w = self.world
        res = multiverse.run(w.nodes, w.W, self.last_post, w.isolated, self.trace["patient_zero"],
                             w.creds_revoked, seed=w.tick)
        self.mv = res
        self.mv_tick = w.tick
        return res

    def respond(self, universe_id: str, by: str = "analyst") -> dict:
        w = self.world
        if not self.mv:
            self.run_multiverse()
        u = next((x for x in (self.mv or {}).get("universes", []) if x["id"] == universe_id), None)
        if not u:
            return dict(ok=False, error="unknown universe")
        if u["isolate"]:
            w.isolate(u["isolate"])
        if u["creds"]:
            w.revoke_creds()
        base = next(x for x in self.mv["universes"] if x["id"] == "none")
        self.decisions.append(dict(tick=w.tick, universe=u["id"], name=u["name"], by=by, isolated=u["isolate"], creds=u["creds"],
                                   forecast_compromised=u["exp_compromised"], baseline_forecast=base["exp_compromised"]))
        self.event("response", f"{by.title()} executed “{u['name']}”: isolated {len(u['isolate'])} host(s)" + (" + revoked credentials" if u["creds"] else ""))
        self.mv_tick = -99  # re-forecast residual risk immediately
        return dict(ok=True, universe=u["id"])

    def _check_contained(self):
        w = self.world
        if self.contained_tick is None and w.scenario and w.compromised.any():
            live = w.compromised & ~w.isolated
            if not live.any():
                self.contained_tick = w.tick
                self.event("response", "Threat contained: every compromised host is isolated.")

    # ------------------------------------------------------------------
    def metrics(self) -> dict:
        w = self.world
        truth = w.compromised
        flagged = np.array([n["id"] in self.det.first_alert and (self.last_post[i] >= 0.5) for i, n in enumerate(w.nodes)])
        tp = int((flagged & truth).sum()); fp = int((flagged & ~truth).sum()); fn = int((~flagged & truth).sum())
        crown = np.array([n["crown"] for n in w.nodes])
        ttd = None
        if w.attack_start is not None and self.det.first_alert:
            ttd = min(self.det.first_alert.values()) - w.attack_start
        ttc = (self.contained_tick - w.attack_start) if (self.contained_tick is not None and w.attack_start is not None) else None
        return dict(
            compromised=int(truth.sum()), crown_breached=int((truth & crown).sum()), isolated=int(w.isolated.sum()),
            precision=round(tp / max(tp + fp, 1), 2) if truth.any() else None,
            recall=round(tp / max(tp + fn, 1), 2) if truth.any() else None,
            ttd=ttd, ttc=ttc, baseline_expected=self.baseline_expected,
            hosts_saved=(round(self.baseline_expected - int(truth.sum()), 1) if (self.baseline_expected is not None and self.contained_tick is not None) else None),
            model=self.det.quality,
        )

    def snapshot(self, X=None) -> dict:
        w = self.world
        X = self.X if X is None else X
        a = self.analysis
        nodes = []
        for i, n in enumerate(w.nodes):
            hid = n["id"]
            post = float(a["posterior"][i])
            if w.isolated[i]:
                status = "isolated"
            elif post >= 0.5 and hid in self.det.first_alert:
                status = "compromised"
            elif post >= 0.25 or self.det.evidence.get(hid, 0) >= 0.5:
                status = "suspicious"
            else:
                status = "clean"
            nodes.append(dict(id=hid, role=n["role"], subnet=n["subnet"], x=round(n["x"], 1), y=round(n["y"], 1),
                              crit=n["crit"], crown=n["crown"], status=status, posterior=round(post, 2),
                              anomaly=round(float(a["anomaly"][i]), 2), label=a["labels"][i],
                              stage=self.det.stage_of(hid) if status in ("compromised", "suspicious", "isolated") else "",
                              features={k: round(float(X[i][j]), 1) for j, k in enumerate(FEATURES)}))
        return dict(
            type="snapshot", tick=w.tick, scenario=w.scenario, scenario_name=SCENARIOS[w.scenario]["name"] if w.scenario else None,
            nodes=nodes, edges=w.edge_traffic(X), alerts=self.alerts[-60:], log=self.log[-80:],
            trace=self.trace, multiverse=self.mv, mv_age=(w.tick - self.mv_tick) if self.mv else None,
            autopilot=self.autopilot, creds_revoked=w.creds_revoked, contained=self.contained_tick is not None,
            decisions=self.decisions, metrics=self.metrics(),
            truth=[w.nodes[i]["id"] for i in np.where(w.compromised)[0]],
            entry=w.entry if self.contained_tick is not None else None,
        )

    # ------------------------------------------------------------------
    def facts(self) -> dict:
        w = self.world
        m = self.metrics()
        return dict(
            tick=w.tick, scenario_hypothesis=self._hypothesis(), patient_zero=self.trace["patient_zero"],
            attack_path=self.trace["path"], flagged_hosts=self.trace["suspects"],
            alerts=[dict(tick=a["tick"], host=a["host"], technique=a["technique"], mitre=a["mitre"], severity=a["severity"],
                         stage=a["stage"], evidence=[f"{x['nice']} {x['value']} vs baseline {x['baseline']}" for x in a["why"][:2]])
                    for a in self.alerts[:25]],
            decisions=self.decisions,
            forecast=[dict(name=u["name"], expected_compromised=u["exp_compromised"], crown_breach_prob=u["crown_breach"],
                           disruption=u["disruption"], cost=u["cost"]) for u in (self.mv or {}).get("universes", [])],
            metrics=dict(time_to_detect_s=m["ttd"], time_to_contain_s=m["ttc"], compromised=m["compromised"],
                         crown_jewels_breached=m["crown_breached"], isolated=m["isolated"], baseline_expected=m["baseline_expected"]),
            contained=self.contained_tick is not None,
        )

    def _hypothesis(self) -> str:
        labs = set(self.det.label.values())
        if "stealth" in labs and not ({"encrypt", "exfil"} & labs): return "Low-and-slow APT: jittered C2 and trickle exfiltration evading signature rules"
        if "encrypt" in labs: return "Ransomware campaign: C2, lateral movement, then mass file encryption"
        if "exfil" in labs: return "Data-theft intrusion: C2 beaconing, discovery, then bulk outbound transfer"
        if "ddos" in labs: return "IoT botnet pivot: compromised devices flooding and scanning"
        if labs: return "Early-stage intrusion: C2 and discovery activity, impact not yet observed"
        return "No active threat"

    def report(self) -> str:
        f = self.facts()
        llm = _llm(f"Write a concise SOC incident report in Markdown (sections: Summary, Timeline, Impact, Response & Forecast, Recommendations). "
                   f"Use only these facts, do not invent hosts or numbers. If regulated customer data may live on affected hosts, "
                   f"note breach-notification assessment.\n\nFACTS:\n{json.dumps(f)}")
        return llm or self._template_report(f)

    def _template_report(self, f) -> str:
        m = f["metrics"]
        lines = ["# SIETCH Incident Report", "", "## Summary",
                 f"**Assessment:** {f['scenario_hypothesis']}.",
                 f"**Patient zero:** `{f['patient_zero'] or 'n/a'}`. **Flagged hosts:** {len(f['flagged_hosts'])}. "
                 f"**Status:** {'Contained' if f['contained'] else 'Active'}.", "", "## Timeline (simulation seconds)"]
        for a in f["alerts"][:12]:
            lines.append(f"- t+{a['tick']}s · **{a['host']}** · {a['technique']} ({a['mitre']}) · {a['severity']}")
        lines += ["", "## Impact",
                  f"- Compromised hosts (ground truth): {m['compromised']}; crown-jewel assets breached: {m['crown_jewels_breached']}",
                  f"- Time to detect: {m['time_to_detect_s']}s; time to contain: {m['time_to_contain_s']}s"]
        if f["attack_path"]:
            lines.append("- Inferred attack path: " + " → ".join(f"{a}>{b}" for a, b in f["attack_path"][:8]))
        lines += ["", "## Response & forecast"]
        for d in f["decisions"]:
            lines.append(f"- t+{d['tick']}s {d['by']} executed **{d['name']}** (forecast {d['forecast_compromised']} hosts vs {d['baseline_forecast']} if no action)")
        for u in f["forecast"]:
            lines.append(f"  - {u['name']}: ~{u['expected_compromised']} hosts, crown-jewel breach {int(u['crown_breach_prob']*100)}%, cost {u['cost']}")
        lines += ["", "## Recommendations",
                  "- Reset credentials for all flagged hosts and review the domain controller for persistence.",
                  "- Re-image isolated hosts before reconnecting; hunt for the inferred entry vector.",
                  "- If affected hosts held regulated customer data, assess breach-notification obligations with Compliance and Legal."]
        return "\n".join(lines)

    def ask(self, q: str) -> str:
        f = self.facts()
        llm = _llm(f"You are a SOC copilot. Answer in 2-4 sentences using only these facts.\n\nFACTS:\n{json.dumps(f)}\n\nQUESTION: {q}")
        if llm:
            return llm
        ql = q.lower()
        if not f["flagged_hosts"]:
            return "No active threat detected right now."
        if "zero" in ql or "start" in ql or "origin" in ql or "how" in ql:
            path = " → ".join(f"{a}>{b}" for a, b in f["attack_path"][:6]) or "not yet resolved"
            return f"Patient zero looks like {f['patient_zero']}. Inferred spread: {path}."
        if "recommend" in ql or "should" in ql or "do" in ql:
            rec = min(f["forecast"], key=lambda u: u["cost"]) if f["forecast"] else None
            return f"Best-scoring response: “{rec['name']}” (≈{rec['expected_compromised']} hosts compromised, cost {rec['cost']})." if rec else "Forecast pending."
        return f"{f['scenario_hypothesis']}. {len(f['flagged_hosts'])} hosts flagged; patient zero {f['patient_zero']}."


def _llm(prompt: str) -> str | None:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=json.dumps(dict(model="claude-sonnet-5-5", max_tokens=1200, messages=[dict(role="user", content=prompt)])).encode(),
            headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read())["content"][0]["text"]
    except Exception:
        return None
