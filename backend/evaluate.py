"""Multi-run evaluation: false alarms on a quiet network, and detection/containment per scenario."""
import statistics as st
import numpy as np
from engine import Engine
from sim import SCENARIOS

e = Engine()
np.random.seed(0)
fa = 0
for _ in range(20):
    e.reset()
    for _ in range(100): e.tick()
    fa += len(e.det.first_alert)
print(f"quiet network: {fa} false-alarm hosts over 2000 ticks x {e.world.N} hosts")
for sc in SCENARIOS:
    R = {}
    for auto in (False, True):
        comp, ttd, ttc, pz, contained = [], [], [], 0, 0
        for _ in range(20):
            e.reset(); e.autopilot = auto; e.launch(sc)
            for _ in range(60): s = e.tick()
            m = s["metrics"]; comp.append(m["compromised"])
            if m["ttd"] is not None: ttd.append(m["ttd"])
            if m["ttc"] is not None: ttc.append(m["ttc"]); contained += 1
            pz += s["trace"]["patient_zero"] == e.world.entry
        R[auto] = (st.mean(comp), st.median(ttd) if ttd else None, st.median(ttc) if ttc else None, pz, contained)
    print(f"{sc:12s} no response: {R[False][0]:.1f} hosts | autopilot: {R[True][0]:.1f} hosts, ttd {R[True][1]}s, ttc {R[True][2]}s, contained {R[True][4]}/20, patient-zero {R[True][3]+R[False][3]}/40")
