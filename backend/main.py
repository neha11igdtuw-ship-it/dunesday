"""SIETCH API: WebSocket snapshot stream + control endpoints."""
import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from engine import Engine
from sim import SCENARIOS

engine = Engine()
clients: set[WebSocket] = set()
state = dict(interval=1.0, paused=False)
lock = asyncio.Lock()


async def broadcast(msg: dict):
    data = json.dumps(msg)
    dead = []
    for c in clients:
        try:
            await c.send_text(data)
        except Exception:
            dead.append(c)
    for c in dead:
        clients.discard(c)


async def loop():
    while True:
        await asyncio.sleep(state["interval"])
        if state["paused"] or not clients:
            continue
        async with lock:
            snap = await asyncio.get_running_loop().run_in_executor(None, engine.tick)
        await broadcast(snap)


@asynccontextmanager
async def lifespan(app):
    t = asyncio.create_task(loop())
    yield
    t.cancel()


app = FastAPI(title="SIETCH", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    clients.add(sock)
    try:
        await sock.send_text(json.dumps(engine.last or engine.snapshot()))
        while True:
            await sock.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(sock)


class Attack(BaseModel):
    scenario: str


class Respond(BaseModel):
    universe: str


class Toggle(BaseModel):
    on: bool


class Speed(BaseModel):
    interval: float


class Ask(BaseModel):
    q: str


async def push():
    snap = engine.snapshot()
    engine.last = snap
    await broadcast(snap)
    return snap


@app.get("/api/scenarios")
def scenarios():
    return {k: v["name"] for k, v in SCENARIOS.items()}


@app.post("/api/attack")
async def attack(a: Attack):
    if a.scenario not in SCENARIOS:
        return dict(ok=False, error="unknown scenario")
    async with lock:
        engine.launch(a.scenario)
    return dict(ok=True)


@app.post("/api/reset")
async def reset():
    async with lock:
        engine.reset()
    await push()
    return dict(ok=True)


@app.post("/api/multiverse")
async def run_mv():
    async with lock:
        engine.run_multiverse()
    await push()
    return dict(ok=True)


@app.post("/api/respond")
async def respond(r: Respond):
    async with lock:
        res = engine.respond(r.universe)
    await push()
    return res


@app.post("/api/autopilot")
async def autopilot(t: Toggle):
    engine.autopilot = t.on
    return dict(ok=True, autopilot=t.on)


@app.post("/api/speed")
async def speed(s: Speed):
    state["interval"] = max(0.15, min(4.0, s.interval))
    return dict(ok=True)


@app.post("/api/pause")
async def pause(t: Toggle):
    state["paused"] = t.on
    return dict(ok=True)


@app.get("/api/report")
async def report():
    async with lock:
        text = await asyncio.get_running_loop().run_in_executor(None, engine.report)
    return dict(markdown=text)


@app.post("/api/ask")
async def ask(a: Ask):
    async with lock:
        text = await asyncio.get_running_loop().run_in_executor(None, engine.ask, a.q)
    return dict(answer=text)


# In production the built UI is served from the same service (mounted last so /api and /ws win).
DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="ui")
