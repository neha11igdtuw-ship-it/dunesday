# SIETCH — Multiverse Response Engine (Dunesday Track 1: Project Doomsday)

Detects cyber threats across a (simulated) network, traces patient zero, and **forks the network into parallel
universes** to simulate each possible response before you commit to one.

## Run
```bash
# backend (Python 3.11+)
python3 -m venv .venv && .venv/bin/pip install fastapi "uvicorn[standard]" scikit-learn networkx numpy
cd backend && ../.venv/bin/uvicorn main:app --port 8000
# frontend
cd frontend && npm install && npm run dev      # http://localhost:5173
```
Optional: `export ANTHROPIC_API_KEY=...` enables LLM-written incident reports / copilot answers (template fallback otherwise).
Headless check: `cd backend && ../.venv/bin/python selftest.py`
Multi-run metrics: `cd backend && ../.venv/bin/python evaluate.py`

## Architecture
- `backend/sim.py` — 34-host topology, per-host flow telemetry, attacker propagation (independent-cascade), 4 scenarios (incl. a low-and-slow stealth APT), benign backup/patch noise.
- `backend/detect.py` — rules + Isolation Forest (unknown threats) + Random Forest (attack type) → per-host compromise
  posterior, z-score explanations, MITRE ATT&CK tags, graph patient-zero / attack-path tracing.
- `backend/multiverse.py` — forks detector *belief*, applies 6 candidate responses, 300 Monte-Carlo rollouts × 40s each,
  ranks by expected loss + downtime.
- `backend/engine.py` / `main.py` — orchestration, metrics, report/copilot, FastAPI + WebSocket stream.
- `frontend/` — React + TypeScript live canvas map, alerts, multiverse comparison, one-click approve, autopilot, and a built-in
  rule-based guide that walks new users through each step.
- `deck/make_deck.py` — builds the slides (`pip install python-pptx pillow`, then `python deck/make_deck.py`).

## Honest notes
- Network and attacks are simulated; models are trained on synthetic telemetry from the simulator (the hackathon allows this).
  The flow-feature schema maps to CICIDS2017 / UNSW-NB15, so a real-dataset loader is a drop-in.
- Held-out accuracy on synthetic data is optimistic; live precision/recall vs ground truth is shown in the UI.
