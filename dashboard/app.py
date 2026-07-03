"""Real-time dashboard. FastAPI serves one page; HTMX polls /state every
second for a rendered fragment of the live WorldState. The simulation runs
as an asyncio background task in this process.

Run: poetry run uvicorn dashboard.app:app --port 8000
"""

import asyncio
import html
from pathlib import Path

import yaml
from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse

from analytics.metrics_collector import collect
from bridge.llm import make_llm
from bridge.simulation import ROUND_SIM_MINUTES, Simulation
from dashboard import charts

ROOT = Path(__file__).parent.parent
SIM_CONFIG = yaml.safe_load((ROOT / "config" / "simulation_config.yaml").read_text())
CONFLICT_MARKERS = ("CRITICAL", "ADMIN OVERRIDE", "Escalated to admin", "complains", "diversion")

app = FastAPI()


class Runner:
    def __init__(self):
        self.sim: Simulation | None = None
        self.task: asyncio.Task | None = None
        self.paused = False
        self.speed = 1.0
        self.feed: list = []  # (sim_minute, line)

    @property
    def status(self) -> str:
        if self.sim is None:
            return "not started"
        return "paused" if self.paused else "running"

    def start(self, api_key: str | None = None) -> None:
        if self.task and not self.task.done():
            return
        self.sim = Simulation(llm=make_llm(api_key=api_key), sim_config=SIM_CONFIG)
        self.feed = []
        self.paused = False
        self.task = asyncio.create_task(self._loop())

    async def _loop(self) -> None:
        while True:
            if self.paused:
                await asyncio.sleep(0.3)
                continue
            lines = await self.sim.step()
            now = self.sim.world.clock.minutes
            self.feed.extend((now, line) for line in lines)
            del self.feed[:-60]
            # 1 sim minute = 1 real second at 1x; LLM latency comes on top
            await asyncio.sleep(ROUND_SIM_MINUTES / self.speed)


runner = Runner()


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    import os

    llm_cfg = yaml.safe_load((ROOT / "config" / "bridge_config.yaml").read_text())["llm"]
    provider = os.environ.get("LLM_PROVIDER", llm_cfg["provider"])
    model = os.environ.get("LLM_MODEL", llm_cfg["model"])
    label = f"{model} {'local' if provider == 'ollama' else 'via ' + provider}"
    page = (ROOT / "dashboard" / "templates" / "dashboard.html").read_text()
    return page.replace("{{LLM_LABEL}}", html.escape(label))


@app.post("/control/start", response_class=HTMLResponse)
async def control_start(api_key: str = Form("")) -> str:
    runner.start(api_key.strip() or None)
    return await state()


@app.post("/control/pause", response_class=HTMLResponse)
async def control_pause() -> str:
    runner.paused = True
    return await state()


@app.post("/control/resume", response_class=HTMLResponse)
async def control_resume() -> str:
    runner.paused = False
    return await state()


@app.post("/control/inject", response_class=HTMLResponse)
async def control_inject() -> str:
    if runner.sim is not None:
        line = runner.sim.inject_patient()
        runner.feed.append((runner.sim.world.clock.minutes, line))
    return await state()


@app.post("/control/speed/{multiplier}", response_class=HTMLResponse)
async def control_speed(multiplier: float) -> str:
    runner.speed = max(0.1, min(multiplier, 60.0))
    return await state()


def _feed_item(minute: float, line: str) -> str:
    """Render one feed line: '<Agent> -> <skill> {params}' becomes
    who + skill chip + detail; plain world events keep their text."""
    kind = ""
    if (
        any(m in line for m in CONFLICT_MARKERS)
        or "left without being seen" in line
        or "deteriorate" in line
        or "looks worse" in line
    ):
        kind = "conflict"
    elif "arrived" in line:
        kind = "arrival"
    elif "RESULT" in line or "Test ordered" in line:
        kind = "result"

    who, skill, detail = "", "", line
    if " -> " in line:
        who, rest = line.split(" -> ", 1)
        skill, _, params = rest.partition(" ")
        detail = params.strip("{}")
    who_html = f"<span class='who'>{html.escape(who)}</span>" if who else ""
    skill_html = f"<span class='skill'>{html.escape(skill)}</span>" if skill else ""
    return (
        f"<li class='{kind}'><span class='t'>t={minute:.0f}</span>"
        f"{who_html}{skill_html}<span class='detail'>{html.escape(detail)}</span></li>"
    )


def _esi_badge(esi) -> str:
    if not esi:
        return "<span class='esi esi-none'>—</span>"
    return f"<span class='esi esi-{esi}'>{esi}</span>"


def _vital_bar(value: float, scale: float = 10.0) -> str:
    """10-segment LED bar; green -> amber -> red as it fills."""
    lit = round(value / scale * 10)
    cells = []
    for i in range(10):
        cls = "on hot" if i >= 7 else "on warn" if i >= 4 else "on"
        cells.append(f"<i class='{cls if i < lit else ''}'></i>")
    return f"<div class='bar'>{''.join(cells)}</div>"


def _floor_map(world) -> str:
    """ER floor plan. Patient avatars are keyed by id so idiomorph preserves
    the DOM nodes across polls and CSS transitions animate the movement."""
    tiles = ""
    bed_pos = {}
    for i, (bed_id, occ) in enumerate(world.beds.items()):
        col, row = i % 3, i // 3
        x, y = 30 + col * 19, 10 + row * 46
        bed_pos[bed_id] = (x + 9.5, y + 14)
        tiles += (
            f"<div class='tile {'occ' if occ else ''}' "
            f"style='left:{x}%;top:{y}%'>{bed_id}</div>"
        )

    avatars, wait_i, out_i = "", 0, 0
    for guid, p in world.patients.items():
        pub = p.public_data
        loc = pub["location"]
        if loc == "waiting_room":
            x, y = 6 + (wait_i % 2) * 9, 18 + (wait_i // 2) * 30
            wait_i += 1
        elif loc.startswith("bed "):
            bx, by = bed_pos.get(loc.split()[-1], (50, 50))
            x, y = bx - 4, by
        else:  # discharged / admitted / left
            x, y = 90, 12 + out_i * 26
            out_i += 1
        esi = pub.get("esi_score")
        cls = f"avatar esi-a{esi or 0}"
        if pub.get("visible_symptoms") and loc == "waiting_room":
            cls += " worse"
        if not (loc == "waiting_room" or loc.startswith("bed")):
            cls += " gone"
        avatars += (
            f"<div class='{cls}' id='pat-{guid}' style='left:{x}%;top:{y}%' "
            f"title='{html.escape(pub['name'])} — {html.escape(loc)}'>{guid}</div>"
        )
    return (
        "<div class='floor'>"
        "<span class='zone' style='left:2%'>WAITING</span>"
        "<span class='zone' style='left:34%'>TREATMENT</span>"
        "<span class='zone' style='right:2%'>OUT</span>"
        "<div class='divider' style='left:26%'></div>"
        "<div class='divider' style='left:86%'></div>"
        f"{tiles}{avatars}</div>"
    )


@app.get("/state", response_class=HTMLResponse)
async def state() -> str:
    sim = runner.sim
    if sim is None:
        return "<p class='muted'>Simulation not started. Press START.</p>"
    world = sim.world
    snap = world.snapshot()
    metrics = collect(world)

    queue_rows = ""
    for p in world.patients.values():
        pub = p.public_data
        if pub["location"] != "waiting_room":
            continue
        wait = world.wait_minutes(p.guid)
        worse = " <span class='deteriorating'>▼</span>" if pub.get("visible_symptoms") else ""
        queue_rows += (
            f"<tr><td class='id'>{p.guid}</td><td>{html.escape(pub['name'])}{worse}</td>"
            f"<td class='complaint'>“{html.escape(pub['chief_complaint'])}”</td>"
            f"<td>{_esi_badge(pub.get('esi_score'))}</td>"
            f"<td class='{'wait-long' if wait > 30 else ''}'>{wait} min</td></tr>"
        )
    queue = (
        f"<table><tr><th>ID</th><th>Patient</th><th>Complaint</th><th>ESI</th><th>Wait</th></tr>{queue_rows}</table>"
        if queue_rows
        else "<p class='muted'>Waiting room empty</p>"
    )

    fatigue = "".join(
        f"<div class='gauge'><div class='row'><label>{html.escape(name)}</label>"
        f"<span class='val {'hot' if value >= 7 else ''}'>{value:.1f}/10</span></div>"
        f"{_vital_bar(value)}</div>"
        for name, value in snap["staff"]["fatigue_levels"].items()
    )

    feed = "".join(_feed_item(minute, line) for minute, line in reversed(runner.feed))

    counters = (
        f"<div class='counter {'alert' if metrics['lwbs_count'] else ''}'>"
        f"<b>{metrics['lwbs_count']}</b><label>LWBS</label></div>"
        f"<div class='counter {'warn' if metrics['boarding_count'] else ''}'>"
        f"<b>{metrics['boarding_count']}</b><label>Boarding</label></div>"
        f"<div class='counter {'alert' if metrics['conflict_events'] else ''}'>"
        f"<b>{len(metrics['conflict_events'])}</b><label>Conflicts</label></div>"
        f"<div class='counter {'warn' if metrics['deteriorations'] else ''}'>"
        f"<b>{len(metrics['deteriorations'])}</b><label>Deterior.</label></div>"
        f"<div class='counter'><b>{metrics['tests_ordered']}</b><label>Tests</label></div>"
    )

    return f"""
    <div class='statusbar'>
      <span class='pill {runner.status.replace(' ', '-')}'><span class='dot'></span>{runner.status}</span>
      <span class='clock'>T+{world.clock.minutes:.0f}<small>min · {world.clock.shift} shift ·
        hr {world.clock.hour:02d} · {runner.speed:g}×</small></span>
      <div class='counters'>{counters}</div>
    </div>
    <div class='grid'>
      <section><h2>Waiting Room</h2>{queue}</section>
      <section><h2>ER Floor · beds {snap['beds']['occupied']}/{snap['beds']['total']}</h2>
        {_floor_map(world)}</section>
      <section><h2>Staff Vitals</h2>{fatigue}</section>
      <section class='chart'><h2>Census</h2>{charts.census_chart(sim.history)}</section>
      <section class='chart'><h2>Fatigue Trend</h2>{charts.fatigue_chart(sim.history)}</section>
      <section class='chart'><h2>Triage Accuracy · post-hoc</h2>
        {charts.esi_accuracy_chart(world.patients)}</section>
      <section class='wide'><h2>Patient Journeys</h2>
        {charts.journey_chart(sim.history, world.patients, sim.deterioration_marks)}</section>
      <section class='wide'><h2>Agent Telemetry</h2><ul class='feed'>{feed}</ul></section>
    </div>
    """
