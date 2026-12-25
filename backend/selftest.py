import time
from engine import Engine
t=time.time(); e=Engine(); print("init",round(time.time()-t,1),"s", e.det.quality, flush=True)
t=time.time()
for _ in range(20): e.tick()
print("20 idle ticks", round(time.time()-t,2),"s", flush=True)
for sc in ["ransomware","data_exfil","iot_botnet","stealth_apt"]:
    for auto in (False, True):
        e.reset(); e.autopilot=auto; e.launch(sc)
        t0=time.time()
        for _ in range(70): s=e.tick()
        m=s["metrics"]
        print(sc,"auto" if auto else "passive","| entry",e.world.entry,"| pz",s["trace"]["patient_zero"],"| comp",m["compromised"],"crown",m["crown_breached"],
              "| ttd",m["ttd"],"ttc",m["ttc"],"| P/R",m["precision"],m["recall"],"| base",m["baseline_expected"],"| dec",[d["name"] for d in s["decisions"]],"| %.1fs"%(time.time()-t0),flush=True)
