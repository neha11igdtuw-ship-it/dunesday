"""SIETCH network + attack simulator (the 'digital twin').

Generates per-host telemetry every tick, runs attacker propagation over the
trust graph, and applies defender actions (isolate / revoke credentials).
The same propagation kernel (`infection_prob`) is reused by the multiverse
engine so forecasts and ground truth share one physics.
"""
from __future__ import annotations

import numpy as np

FEATURES = ["bytes_out", "bytes_in", "conns", "uniq_dests", "uniq_ports",
            "failed_auth", "dns_q", "beacon", "file_ops"]

# role -> (mean, std, vulnerability, criticality)
ROLES: dict[str, dict] = {
    "workstation": dict(mean=[40, 120, 12, 6, 4, 0.2, 18, 0.05, 6], std=[15, 40, 4, 2, 1.5, 0.4, 6, 0.04, 3], vuln=0.60, crit=1.0),
    "dev":         dict(mean=[60, 150, 16, 8, 5, 0.3, 25, 0.05, 10], std=[20, 50, 5, 3, 1.5, 0.5, 8, 0.04, 4], vuln=0.50, crit=2.0),
    "web":         dict(mean=[300, 200, 80, 40, 6, 0.3, 5, 0.04, 4], std=[80, 60, 20, 10, 1.5, 0.5, 2, 0.03, 2], vuln=0.55, crit=3.0),
    "vpn":         dict(mean=[150, 150, 40, 25, 5, 0.8, 4, 0.04, 1], std=[40, 40, 10, 6, 1.5, 0.8, 2, 0.03, 1], vuln=0.40, crit=3.0),
    "app":         dict(mean=[120, 150, 30, 12, 5, 0.2, 6, 0.04, 8], std=[35, 45, 8, 4, 1.5, 0.4, 2, 0.03, 3], vuln=0.35, crit=4.0),
    "file":        dict(mean=[200, 250, 35, 15, 5, 0.2, 3, 0.03, 60], std=[50, 60, 8, 4, 1.5, 0.4, 1.5, 0.03, 15], vuln=0.35, crit=6.0),
    "dc":          dict(mean=[30, 40, 60, 40, 6, 1.0, 10, 0.03, 5], std=[10, 12, 12, 8, 1.5, 0.9, 3, 0.03, 2], vuln=0.30, crit=10.0),
    "db":          dict(mean=[80, 100, 25, 6, 3, 0.1, 2, 0.02, 30], std=[25, 30, 6, 2, 1, 0.3, 1, 0.02, 8], vuln=0.25, crit=9.0),
    "iot":         dict(mean=[8, 5, 3, 2, 1.5, 0.1, 2, 0.1, 0.5], std=[3, 2, 1, 0.8, 0.6, 0.3, 1, 0.06, 0.4], vuln=0.85, crit=0.5),
}
CROWN_ROLES = {"dc", "db", "file"}

SUBNET_CENTER = {  # map layout (x, y) in a 1000 x 640 canvas
    "dmz": (500, 90), "office": (190, 250), "dev": (190, 520),
    "servers": (500, 330), "db": (810, 250), "iot": (810, 520),
}

# attack scenarios: entry role and payload per compromised role
SCENARIOS = {
    "ransomware": dict(name="Ransomware chain", entry=["workstation", "dev"],
                       payload={"workstation": "encrypt", "dev": "encrypt", "file": "encrypt", "app": "encrypt", "db": "encrypt", "dc": "encrypt"}),
    "data_exfil": dict(name="Data exfiltration", entry=["web", "vpn"],
                       payload={"db": "exfil", "file": "exfil", "app": "exfil", "dc": "exfil"}),
    "stealth_apt": dict(name="Stealth APT (low & slow)", entry=["web", "vpn", "dev"], quiet=True,
                        payload={"db": "stealth", "file": "stealth", "app": "stealth", "dc": "stealth", "workstation": "stealth", "dev": "stealth", "web": "stealth", "vpn": "stealth"}),
    "iot_botnet": dict(name="IoT botnet pivot", entry=["iot"],
                       payload={"iot": "ddos", "workstation": "exfil", "dc": "encrypt"}),
}

BASE_BETA = 0.5     # per-edge infection strength before scaling
TICK_SCALE = 0.17   # attacker speed per tick


def build_topology(seed: int = 7):
    rng = np.random.default_rng(seed)
    nodes: list[dict] = []

    def add(prefix: str, n: int, role: str, subnet: str):
        for i in range(n):
            nodes.append(dict(id=f"{prefix}-{i:02d}", role=role, subnet=subnet))

    add("WEB", 2, "web", "dmz"); add("VPN", 1, "vpn", "dmz")
    add("WS", 12, "workstation", "office")
    add("DEV", 6, "dev", "dev")
    add("APP", 3, "app", "servers"); add("FS", 1, "file", "servers"); add("DC", 1, "dc", "servers")
    add("DB", 2, "db", "db")
    add("CAM", 4, "iot", "iot"); add("PRN", 2, "iot", "iot")

    by_sub: dict[str, list[int]] = {}
    for i, n in enumerate(nodes):
        by_sub.setdefault(n["subnet"], []).append(i)
    for sub, idxs in by_sub.items():
        cx, cy = SUBNET_CENTER[sub]
        r = 40 + 14 * len(idxs) ** 0.5
        for k, i in enumerate(idxs):
            ang = 2 * np.pi * k / len(idxs) - np.pi / 2
            nodes[i]["x"] = float(cx + r * np.cos(ang) * 1.25)
            nodes[i]["y"] = float(cy + r * np.sin(ang) * 0.85)

    for n in nodes:
        n["vuln"] = ROLES[n["role"]]["vuln"]
        n["crit"] = ROLES[n["role"]]["crit"]
        n["crown"] = n["role"] in CROWN_ROLES

    idx = {n["id"]: i for i, n in enumerate(nodes)}
    N = len(nodes)
    W = np.zeros((N, N))

    def link(a, b, w):
        i, j = idx[a], idx[b]
        W[i, j] = W[j, i] = max(W[i, j], w)

    ws = [n["id"] for n in nodes if n["role"] == "workstation"]
    dev = [n["id"] for n in nodes if n["role"] == "dev"]
    app = [n["id"] for n in nodes if n["role"] == "app"]
    iot = [n["id"] for n in nodes if n["role"] == "iot"]
    for k, a in enumerate(ws):  # office mesh: ring + random chords
        link(a, ws[(k + 1) % len(ws)], 0.7)
        for b in rng.choice(ws, 2, replace=False):
            if b != a: link(a, str(b), 0.55)
        link(a, "FS-00", 0.8); link(a, "DC-00", 0.45)
        link(a, str(rng.choice(app)), 0.4)
    for k, a in enumerate(dev):
        link(a, dev[(k + 1) % len(dev)], 0.75); link(a, str(rng.choice(app)), 0.6)
        link(a, "DC-00", 0.4)
    link("DEV-00", "DB-01", 0.35); link("DEV-03", "DB-01", 0.35)
    link("WEB-00", "WEB-01", 0.6); link("VPN-00", "DC-00", 0.5)
    for w in ("WEB-00", "WEB-01"):
        for a in app: link(w, a, 0.6)
    for k in range(0, len(ws), 3): link("VPN-00", ws[k], 0.5)
    for a in app: link(a, "DB-00", 0.7); link(a, "DB-01", 0.7); link(a, "DC-00", 0.5)
    link("FS-00", "DC-00", 0.6); link("FS-00", "DB-00", 0.3)
    for k, a in enumerate(iot):
        link(a, iot[(k + 1) % len(iot)], 0.8); link(a, ws[(k * 2) % len(ws)], 0.5)
    link("DB-00", "DB-01", 0.8)
    return nodes, W


def infection_prob(C: np.ndarray, beta: np.ndarray) -> np.ndarray:
    """P(node j infected this tick) given compromised matrix C (R x N) and
    per-edge infection matrix beta (N x N). Independent-cascade model."""
    log_surv = C.astype(float) @ np.log1p(-np.clip(beta, 0, 0.99))
    return 1.0 - np.exp(log_surv)


def beta_matrix(nodes, W, isolated: np.ndarray, creds_revoked: bool) -> np.ndarray:
    vuln = np.array([n["vuln"] for n in nodes])
    beta = BASE_BETA * W * vuln[None, :] * TICK_SCALE
    if creds_revoked:
        beta = beta * 0.25
    beta[isolated, :] = 0.0
    beta[:, isolated] = 0.0
    return beta


def gen_baseline(role: str, rng) -> np.ndarray:
    r = ROLES[role]
    f = rng.normal(r["mean"], r["std"])
    f = np.maximum(f, 0)
    f[7] = min(f[7], 0.35)
    # benign confounders: nightly backups and patch windows look "busy" but are legitimate
    u = rng.random()
    if u < 0.015 and role in ("file", "db", "app", "web"):
        f[0] += rng.uniform(600, 1800); f[8] += rng.uniform(100, 250)
    elif u < 0.03:
        f[6] *= rng.uniform(2.0, 3.2); f[1] += rng.uniform(150, 400)
    return f


def apply_effect(f: np.ndarray, effect: str, rng, k: float | None = None) -> np.ndarray:
    """Add attack behaviour to a baseline feature vector. k in (0,1] is attacker
    intensity: low values mimic careful operators who stay near the baseline."""
    f = f.copy()
    k = float(rng.uniform(0.45, 1.0)) if k is None else k
    if effect == "beacon":
        f[7] = 0.35 + 0.6 * k * rng.uniform(0.9, 1.0); f[6] *= 1 + 2.0 * k; f[0] += 15 * k
    elif effect == "scan":
        f[4] += 320 * k; f[3] += 60 * k; f[2] += 120 * k
    elif effect == "bruteforce":
        f[5] += 35 * k; f[2] += 20 * k
    elif effect == "exfil":
        f[0] += 9000 * k; f[7] = max(f[7], 0.4 + 0.5 * k); f[3] += 4 * k
    elif effect == "encrypt":
        f[8] += 1000 * k; f[7] = max(f[7], 0.4 + 0.5 * k); f[2] += 40 * k
    elif effect == "ddos":
        f[2] += 600 * k; f[3] += 400 * k; f[0] += 900 * k
    elif effect == "stealth":  # low-and-slow C2 with trickle exfil, jittered so rules see nothing
        f[7] = rng.uniform(0.16, 0.34); f[6] *= rng.uniform(1.3, 1.8); f[0] += rng.uniform(80, 260)
        f[3] += rng.uniform(2, 5); f[1] += rng.uniform(10, 40)
    return f


class World:
    """Ground-truth network + attacker. Detector only sees telemetry."""

    def __init__(self, seed: int = 11):
        self.seed = seed
        self.nodes, self.W = build_topology()
        self.N = len(self.nodes)
        self.idx = {n["id"]: i for i, n in enumerate(self.nodes)}
        self.reset()

    def reset(self):
        self.rng = np.random.default_rng(self.seed + int(np.random.randint(1_000_000)))
        self.tick = 0
        self.scenario: str | None = None
        self.compromised = np.zeros(self.N, bool)
        self.age = np.zeros(self.N, int)
        self.isolated = np.zeros(self.N, bool)
        self.creds_revoked = False
        self.pressure = np.zeros(self.N)
        self.attack_start: int | None = None
        self.entry: str | None = None
        self.compromise_tick: dict[int, int] = {}

    # -- attacker ---------------------------------------------------------
    def launch(self, scenario: str):
        sc = SCENARIOS[scenario]
        cands = [i for i, n in enumerate(self.nodes) if n["role"] in sc["entry"] and not self.isolated[i]]
        i = int(self.rng.choice(cands))
        self.scenario = scenario
        self.compromised[i] = True
        self.age[i] = 0
        self.attack_start = self.tick
        self.entry = self.nodes[i]["id"]
        self.compromise_tick[i] = self.tick
        return self.entry

    def _attacker_step(self):
        if self.scenario is None or not self.compromised.any():
            self.pressure[:] = 0
            return
        beta = beta_matrix(self.nodes, self.W, self.isolated, self.creds_revoked)
        p = infection_prob(self.compromised[None, :], beta)[0]
        p[self.compromised] = 0
        self.pressure = p
        newly = (self.rng.random(self.N) < p) & ~self.compromised
        for j in np.where(newly)[0]:
            self.compromise_tick[int(j)] = self.tick
        self.compromised |= newly
        self.age[self.compromised & ~newly] += 1

    # -- defender actions -------------------------------------------------
    def isolate(self, ids: list[str]):
        for h in ids:
            self.isolated[self.idx[h]] = True

    def revoke_creds(self):
        self.creds_revoked = True

    # -- telemetry --------------------------------------------------------
    def telemetry(self) -> np.ndarray:
        X = np.zeros((self.N, len(FEATURES)))
        sc = SCENARIOS.get(self.scenario or "", None)
        for i, n in enumerate(self.nodes):
            if self.isolated[i]:
                continue
            f = gen_baseline(n["role"], self.rng)
            if self.compromised[i] and sc:
                a = self.age[i]
                quiet = sc.get("quiet", False)
                f = apply_effect(f, "stealth" if quiet else "beacon", self.rng)
                if 3 <= a < 9 and not quiet:
                    f = apply_effect(f, "scan", self.rng)
                if a >= 9:
                    payload = sc["payload"].get(n["role"])
                    if payload:
                        f = apply_effect(f, payload, self.rng)
                    elif a % 5 == 0:
                        f = apply_effect(f, "scan", self.rng)
            elif self.pressure[i] > 0.02:  # being attacked: failed logins
                if self.rng.random() < min(1.0, self.pressure[i] * 7):
                    f = apply_effect(f, "bruteforce", self.rng)
            X[i] = f
        return X

    def step(self) -> np.ndarray:
        self.tick += 1
        self._attacker_step()
        return self.telemetry()

    def edge_traffic(self, X: np.ndarray) -> list[dict]:
        out = []
        N = self.N
        for i in range(N):
            for j in range(i + 1, N):
                if self.W[i, j] <= 0:
                    continue
                dead = self.isolated[i] or self.isolated[j]
                hot = (self.compromised[i] and not self.isolated[i]) or (self.compromised[j] and not self.isolated[j])
                vol = 0.0 if dead else float(self.W[i, j] * (self.rng.uniform(0.4, 1.0)) * (3.0 if hot else 1.0))
                out.append(dict(s=self.nodes[i]["id"], t=self.nodes[j]["id"], v=round(vol, 2), hot=bool(hot and not dead), dead=bool(dead)))
        return out
