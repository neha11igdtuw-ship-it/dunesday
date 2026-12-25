# 🛡️ SIETCH: Multiverse Response Engine

**See every future before you fight a cyber attack.**

SIETCH detects threats across a simulated network, traces where the attack started, then forks the network into
parallel futures and tests each possible response before you commit to one.

Built for **Dunesday, Track 1: Project Doomsday** by **Neha, CSE '29**.

**Live app:** https://sietch-5c94.onrender.com/ (the free server can take about a minute to wake)

![Live network map showing an attack spreading](deck/assets/map.jpg)

## The problem
Spotting an attack is only half the job. The hard part is choosing a response: isolate too little and the attacker
reaches critical servers, isolate too much and the business stops.

## What it does
| Feature | Description |
|---|---|
| 🔍 **Detect** | Rules, anomaly detection and an attack classifier, with plain-language reasons and MITRE ATT&CK tags |
| 🧭 **Trace** | Finds patient zero and the likely attack path |
| 🌌 **Multiverse** | Simulates six responses, 300 Monte-Carlo runs each, ranked by loss plus downtime |
| ✅ **Respond** | One-click approval or autopilot, with a timeline and incident report |
| 💬 **Guide** | A built-in helper that shows new users the next step |

![Response futures compared side by side](deck/assets/mv.jpg)

## Try it
1. Pick an attack under **Red Team**: ransomware, data exfiltration, IoT botnet or stealth APT.
2. Watch the alerts and click one to see why it fired.
3. Compare the futures in **The Multiverse**.
4. Click **Approve & execute** on the recommended response.
5. Generate the incident report, then press **Reset**.

## How it works
```mermaid
flowchart LR
  A[Digital twin<br/>34 hosts] --> B[Detection<br/>rules + ML + graph]
  B --> C[Multiverse<br/>Monte-Carlo]
  C --> D[Decision<br/>approve or autopilot]
  D --> A
```

**Stack:** Python, FastAPI, WebSocket, scikit-learn, NumPy, React, TypeScript, Vite.

## Results (simulation, 20 runs per attack)
| Attack | Hosts lost, no response | Hosts lost, autopilot | Median time to contain |
|---|---|---|---|
| Ransomware | 32.5 | 3.0 | 7 s |
| Data exfiltration | 28.7 | 1.6 | 6 s |
| Stealth APT | 26.9 | 1.8 | 6 s |
| IoT botnet | 29.6 | 1.6 | 6 s |

## Run locally
Needs Python 3.11+ and Node 18+.

Terminal 1, backend:
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd backend && ../.venv/bin/uvicorn main:app --port 8000
```
Terminal 2, frontend:
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173.

Optional: set `ANTHROPIC_API_KEY` for LLM-written reports and answers. Without it, templates are used.

Checks, run from `backend/`: `../.venv/bin/python selftest.py` and `../.venv/bin/python evaluate.py`.

## Deploy on Render
The repo includes a [render.yaml](render.yaml) blueprint. In Render choose **New → Blueprint**, select this repo and
apply. One free web service builds the UI and serves it together with the API.

## Project layout
| Path | Purpose |
|---|---|
| `backend/sim.py` | Network, traffic and attack simulation |
| `backend/detect.py` | Detection, explanations and patient-zero tracing |
| `backend/multiverse.py` | Response forecasting |
| `backend/engine.py`, `main.py` | Orchestration, reports and API |
| `frontend/` | React dashboard and guide |
| `deck/` | Slides and demo script. Rebuild with `pip install python-pptx pillow qrcode`, then `python deck/make_deck.py` |

## Limitations
- The network, attacks and training data are simulated, so the accuracy does not carry over to real traffic.
- All visitors to one deployment share the same simulation.
- There is no login. Do not connect it to real systems as it is.

## Next steps
Test on public captures (CICIDS2017, UNSW-NB15), connect to real firewall and identity tools with human approval,
and scale to larger networks.
