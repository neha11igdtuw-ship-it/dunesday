"""Multiverse engine: fork the defender's *belief* about the network into
parallel universes, apply a candidate response in each, Monte-Carlo the attacker
forward, and rank the futures by expected loss + business disruption.

Forks start from the detector's posterior (not ground truth), so the engine
works under the same uncertainty a real SOC has.
"""
from __future__ import annotations

import numpy as np

from sim import beta_matrix, infection_prob

HORIZON = 40
ROLLOUTS = 300
ISOLATION_COST = 0.6   # fraction of a host's criticality lost as downtime when isolated


def _rollout(nodes, W, post, isolated0, isolate_ids, creds, rng, idx):
    N = len(nodes)
    crit = np.array([n["crit"] for n in nodes])
    isolated = isolated0.copy()
    for h in isolate_ids:
        isolated[idx[h]] = True
    beta = beta_matrix(nodes, W, isolated, creds)
    C = rng.random((ROLLOUTS, N)) < post[None, :]
    C |= (post >= 0.8)[None, :]
    curve = np.zeros(HORIZON + 1)
    curve[0] = C.sum(1).mean()
    for t in range(1, HORIZON + 1):
        p = infection_prob(C, beta)
        C = C | ((rng.random(C.shape) < p) & ~C)
        curve[t] = C.sum(1).mean()
    comp_prob = C.mean(0)
    crown = np.array([n["crown"] for n in nodes])
    loss = (C * crit[None, :]).sum(1)
    disruption = float((isolated & ~isolated0) @ crit * ISOLATION_COST)
    return dict(
        curve=[round(float(x), 2) for x in curve],
        exp_compromised=round(float(C.sum(1).mean()), 1),
        p95=int(np.percentile(C.sum(1), 95)),
        crown_breach=round(float((C[:, crown].any(1)).mean()), 3),
        exp_loss=round(float(loss.mean()), 1),
        disruption=round(disruption, 1),
        cost=round(float(loss.mean()) + disruption, 1),
        node_prob=[round(float(x), 2) for x in comp_prob],
        hosts_isolated=int((isolated & ~isolated0).sum()),
    )


def run(nodes, W, post: np.ndarray, isolated0: np.ndarray, patient_zero: str | None,
        creds_already: bool, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    idx = {n["id"]: i for i, n in enumerate(nodes)}
    N = len(nodes)
    suspects = [nodes[i]["id"] for i in np.argsort(-post) if post[i] >= 0.5 and not isolated0[i]]
    if not suspects:
        return dict(universes=[], recommended=None, horizon=HORIZON, rollouts=ROLLOUTS, suspects=[])
    pz = patient_zero if patient_zero in idx and not isolated0[idx[patient_zero]] else suspects[0]
    pz_sub = nodes[idx[pz]]["subnet"]
    subnet_ids = [n["id"] for i, n in enumerate(nodes) if n["subnet"] == pz_sub and not isolated0[i]]
    crown_ids = [n["id"] for i, n in enumerate(nodes) if n["crown"] and not isolated0[i]]

    defs = [
        dict(id="none", name="Do nothing", desc="Let the attacker run. This is the baseline future.", isolate=[], creds=False),
        dict(id="pz", name=f"Isolate patient zero", desc=f"Cut {pz} off the network and nothing else.", isolate=[pz], creds=False),
        dict(id="suspects", name="Isolate all suspects", desc=f"Quarantine all {len(suspects)} flagged hosts.", isolate=suspects, creds=False),
        dict(id="creds", name="Revoke credentials + isolate", desc="Rotate shared credentials (slows lateral movement) and quarantine all suspects.", isolate=suspects, creds=True),
        dict(id="subnet", name=f"Isolate {pz_sub} subnet", desc=f"Blunt option: take the whole {pz_sub} segment offline.", isolate=subnet_ids, creds=False),
        dict(id="fortress", name="Fortress mode", desc="Quarantine suspects, rotate credentials and wall off every crown-jewel asset.", isolate=sorted(set(suspects) | set(crown_ids)), creds=True),
    ]
    universes = []
    for d in defs:
        r = _rollout(nodes, W, post, isolated0, d["isolate"], d["creds"] or creds_already, rng, idx)
        universes.append(dict(id=d["id"], name=d["name"], desc=d["desc"], isolate=d["isolate"], creds=d["creds"], **r))
    base = next(u for u in universes if u["id"] == "none")
    for u in universes:
        u["saved"] = round(base["exp_loss"] - u["exp_loss"], 1)
        u["hosts_saved"] = round(base["exp_compromised"] - u["exp_compromised"], 1)
    rec = min(universes, key=lambda u: u["cost"])
    for u in universes:
        u["recommended"] = u["id"] == rec["id"]
    return dict(universes=universes, recommended=rec["id"], horizon=HORIZON, rollouts=ROLLOUTS,
                patient_zero=pz, suspects=suspects)
