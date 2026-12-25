"""Hybrid detection: rules + Isolation Forest (unknown threats) + Random Forest
(attack-type classification), fused into a per-host compromise posterior,
with graph-based patient-zero tracing and MITRE ATT&CK tagging.

Models are trained at start-up on synthetic baseline/attack telemetry from the
simulator. The feature schema is flow-level, so swapping in CICIDS2017 /
UNSW-NB15 features is a data-loader change, not an architecture change.
"""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier

from sim import FEATURES, ROLES, apply_effect, gen_baseline

LABELS = ["normal", "beacon", "scan", "bruteforce", "exfil", "encrypt", "ddos", "stealth"]
MITRE = {
    "beacon": ("T1071", "C2 over application protocol"),
    "scan": ("T1046", "Network service discovery"),
    "bruteforce": ("T1110", "Brute force / credential access"),
    "exfil": ("T1041", "Exfiltration over C2 channel"),
    "encrypt": ("T1486", "Data encrypted for impact"),
    "ddos": ("T1498", "Network denial of service"),
    "stealth": ("T1029", "Low-and-slow C2 / scheduled transfer"),
}
KILL_CHAIN = {"beacon": "Command & Control", "scan": "Discovery", "bruteforce": "Lateral Movement",
              "exfil": "Exfiltration", "encrypt": "Impact", "ddos": "Impact", "stealth": "Persistence & Exfiltration"}
# how strongly a label implies the host itself is compromised (vs. merely targeted)
COMPROMISE_WEIGHT = {"beacon": 1.0, "scan": 0.95, "exfil": 1.0, "encrypt": 1.0, "ddos": 1.0, "stealth": 1.0, "bruteforce": 0.45}
FEATURE_NICE = {"bytes_out": "outbound traffic", "bytes_in": "inbound traffic", "conns": "connection count",
                "uniq_dests": "unique destinations", "uniq_ports": "ports touched", "failed_auth": "failed logins",
                "dns_q": "DNS queries", "beacon": "beacon regularity", "file_ops": "file modifications"}


class Detector:
    def __init__(self, seed: int = 3):
        self.rng = np.random.default_rng(seed)
        self.mu = {r: np.array(v["mean"], float) for r, v in ROLES.items()}
        self.sd = {r: np.array(v["std"], float) for r, v in ROLES.items()}
        self._train()
        self.reset()

    def z(self, role: str, raw: np.ndarray) -> np.ndarray:
        return (raw - self.mu[role]) / np.maximum(self.sd[role], 1e-6)

    def _train(self):
        roles = list(ROLES)
        base = []
        for r in roles:
            for _ in range(300):
                base.append(self.z(r, gen_baseline(r, self.rng)))
        base = np.array(base)
        self.iforest = IsolationForest(n_estimators=150, contamination=0.005, random_state=1).fit(base)
        neg = -self.iforest.score_samples(base)
        self.t0 = float(np.percentile(neg, 99.7))
        X, y = [], []
        for r in roles:
            for li, lab in enumerate(LABELS):
                for _ in range(120):
                    f = gen_baseline(r, self.rng)
                    if lab != "normal":
                        f = apply_effect(f, lab, self.rng)
                        if lab in ("scan", "exfil", "encrypt") and self.rng.random() < 0.5:
                            f = apply_effect(f, "beacon", self.rng)  # compromised hosts also beacon
                    X.append(self.z(r, f)); y.append(li)
        X, y = np.array(X), np.array(y)
        self.clf = RandomForestClassifier(n_estimators=80, max_depth=12, random_state=1, n_jobs=1).fit(X, y)
        atk = np.array([self.z("workstation", apply_effect(gen_baseline("workstation", self.rng), "scan", self.rng)) for _ in range(100)])
        self.t1 = float(np.median(-self.iforest.score_samples(atk)))
        # held-out quality numbers shown in the UI
        Xt, yt = [], []
        for r in roles:
            for li, lab in enumerate(LABELS):
                for _ in range(40):
                    f = gen_baseline(r, self.rng)
                    if lab != "normal":
                        f = apply_effect(f, lab, self.rng)
                    Xt.append(self.z(r, f)); yt.append(li)
        pred = self.clf.predict(np.array(Xt)); yt = np.array(yt)
        tp = int(((pred != 0) & (yt != 0)).sum()); fp = int(((pred != 0) & (yt == 0)).sum()); fn = int(((pred == 0) & (yt != 0)).sum())
        self.quality = dict(precision=round(tp / max(tp + fp, 1), 3), recall=round(tp / max(tp + fn, 1), 3),
                            type_accuracy=round(float((pred == yt).mean()), 3), samples=len(yt))

    def reset(self):
        self.evidence: dict[str, float] = {}
        self.first_alert: dict[str, int] = {}
        self.label: dict[str, str] = {}
        self.streak: dict[str, int] = {}

    def _rules(self, raw: np.ndarray) -> list[str]:
        f = dict(zip(FEATURES, raw)); hits = []
        if f["uniq_ports"] > 60: hits.append("scan")
        if f["failed_auth"] > 8: hits.append("bruteforce")
        if f["beacon"] > 0.75: hits.append("beacon")
        if f["bytes_out"] > 2500: hits.append("exfil")
        if f["file_ops"] > 300: hits.append("encrypt")
        if f["conns"] > 250 and f["uniq_dests"] > 120: hits.append("ddos")
        return hits

    def analyse(self, nodes, X: np.ndarray, isolated: np.ndarray, W: np.ndarray, tick: int) -> dict:
        N = len(nodes)
        own = np.zeros(N); anom = np.zeros(N)
        labels = ["normal"] * N
        why: dict[str, list] = {}
        Z = np.array([self.z(n["role"], X[i]) for i, n in enumerate(nodes)])
        A = np.clip((-self.iforest.score_samples(Z) - self.t0) / max(self.t1 - self.t0, 1e-6), 0, 1)
        P = self.clf.predict_proba(Z)
        for i, n in enumerate(nodes):
            hid = n["id"]
            if isolated[i]:  # contained: freeze last known evidence
                own[i] = self.evidence.get(hid, 0.0)
                labels[i] = self.label.get(hid, "normal")
                continue
            z = Z[i]
            a = float(A[i])
            proba = P[i]
            li = int(np.argmax(proba)); lab = LABELS[li]
            rules = self._rules(X[i])
            if lab == "normal" and rules:
                lab = rules[0]
            e_clf = 1.0 - float(proba[0])
            e_rule = 0.9 if rules else 0.0
            raw_e = max(e_clf, 0.8 * a, e_rule)
            prev = self.evidence.get(hid, 0.0)
            e = 0.55 * prev + 0.45 * raw_e if raw_e > prev else 0.8 * prev + 0.2 * raw_e
            self.evidence[hid] = e
            anom[i] = a
            labels[i] = lab
            if e >= 0.5:
                self.streak[hid] = self.streak.get(hid, 0) + 1
                if lab != "normal":
                    self.label[hid] = lab
            else:
                self.streak[hid] = 0
            if self.streak.get(hid, 0) >= 2 and hid not in self.first_alert:
                self.first_alert[hid] = tick
            if lab != "normal":
                top = np.argsort(-np.abs(z))[:3]
                why[hid] = [dict(feature=FEATURES[k], nice=FEATURE_NICE[FEATURES[k]], z=round(float(z[k]), 1),
                                 value=round(float(X[i][k]), 1), baseline=round(float(self.mu[n["role"]][k]), 1)) for k in top]
            own[i] = e
        post = np.zeros(N)
        for i, n in enumerate(nodes):
            hid = n["id"]
            lab = self.label.get(hid, "normal")
            post[i] = own[i] * COMPROMISE_WEIGHT.get(lab, 0.6) if hid in self.first_alert else own[i] * 0.3
        # graph prior: a host adjacent to a confirmed-compromised host is more suspicious
        flagged = (post >= 0.6).astype(float)
        nb = (W * flagged[None, :]).max(axis=1)
        post = np.clip(post + 0.12 * nb * (post > 0.15), 0, 1)
        return dict(posterior=post, anomaly=anom, labels=labels, why=why)

    # -- graph tracing ------------------------------------------------------
    def trace(self, nodes, W, post: np.ndarray) -> dict:
        idx = {n["id"]: i for i, n in enumerate(nodes)}
        comp = [h for h, t in self.first_alert.items() if post[idx[h]] >= 0.5 or self.label.get(h) in ("beacon", "scan", "exfil", "encrypt", "ddos")]
        comp = [h for h in comp if self.label.get(h) != "bruteforce" or post[idx[h]] >= 0.5]
        if not comp:
            return dict(patient_zero=None, path=[], suspects=[])
        comp.sort(key=lambda h: (self.first_alert[h], -post[idx[h]]))
        pz = comp[0]
        path = []
        for h in comp[1:]:
            parents = [p for p in comp if self.first_alert[p] <= self.first_alert[h] and p != h and W[idx[p], idx[h]] > 0]
            if parents:
                p = max(parents, key=lambda p: (W[idx[p], idx[h]], -self.first_alert[p]))
                path.append([p, h])
        return dict(patient_zero=pz, path=path, suspects=comp)

    def stage_of(self, host: str) -> str:
        return KILL_CHAIN.get(self.label.get(host, ""), "")
