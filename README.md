# 🏥 HospitalMind

**Five LLM agents run an emergency room. The patients lie. The nurse gets fooled. Nobody scripted any of it.**

A fully emergent multi-agent ER simulation built on [Fable's SAGA framework](https://github.com/fablestudio/fable-saga), running **100% locally on llama3.2** — no API costs, no cloud, no predetermined outcomes.

![HospitalMind dashboard](docs/screenshots/dashboard.png)

## The pitch

Every patient has two stories:
- **What they tell the nurse** — *"it's just indigestion"* (public data, goes into the LLM prompt)
- **What's actually wrong** — a heart attack (private data, **never** enters any staff agent's context)

The triage nurse, ER doctor, charge nurse, and hospital admin are separate LLM agents with **competing goals** — throughput vs. outcomes vs. budget. They see only public information, decide via SAGA action generation, and react to each other through an event bus.

Then you watch what a real understaffed ER produces, emerging live from model reasoning:

- 🩺 **Triage bias** — nurse assigns ESI 3 to a septic patient who says "just a fever"… then *downgrades* him after he visibly deteriorates
- 🚪 **LWBS dominoes** — patients complain twice about the wait, then walk out untreated
- 🛏️ **Boarding cascade** — admitted patients camp in ER beds until nothing is free
- 📉 **Burnout spiral** — staff fatigue rises all shift and it shows in the decisions

Every one of these appeared in real runs. Zero `if` statements decide any outcome — the code only controls *what agents know*, *what actions exist*, and *what actions do*.

## Quick start (free, local)

```bash
ollama pull llama3.2          # local brain, ~2 GB
poetry install
./scripts/start_demo.sh       # starts ollama + dashboard, opens browser, presses START for you
```

Then watch `localhost:8000`: live floor map with patients drifting from waiting room → bed → exit, census and fatigue time-series, a Gantt of every patient's journey, and the **post-hoc triage accuracy chart** that reveals — only after each patient's journey ends — how badly the assigned ESI missed their hidden true acuity.

Press **＋ PATIENT** anytime to make a new (possibly lying) patient walk in.

## How it works

```
patient_archetypes.yaml ──▶ PatientGenerator ──▶ Patient {public | private}
                                                        │ arrives
                    ┌───────────────────────────────────▼──────────────┐
                    │ WorldState  (single source of truth)             │
                    │  beds · queue · fatigue · clock · event log      │
                    └──────┬──────────────────────────────▲────────────┘
             meta-memories │ (public data ONLY)           │ validated mutations
                    ┌──────▼──────────┐          ┌────────┴────────┐
                    │ Agent persona + │──SAGA──▶ │ ActionExecutor  │
                    │ world snapshot  │  llama   │ 17 skill        │
                    │ + notifications │  3.2     │ handlers        │
                    └─────────────────┘          └────────┬────────┘
                           ▲                              │ publishes
                           └────────── EventBus ◀─────────┘
                             (assessment wakes charge nurse,
                              bed wakes doctor, deterioration wakes triage…)
```

One rule makes it interesting: **`private_data` never enters a staff agent's prompt.** The truth only leaks out through patient behavior, deterioration, and test results (an ECG takes 10 sim-minutes; blood culture takes 120).

The rest is guardrails, not decisions: hallucinated skills get rejected and the next-ranked SAGA option runs; an agent spamming the same action twice has it withheld for one turn; ESI must be 1–5; you can't assign an occupied bed.

## Swap the brain

All LLM config lives in `config/bridge_config.yaml` — swap Ollama for GPT-4o-mini without touching code:

```yaml
llm:
  provider: openai        # or: ollama
  model: gpt-4o-mini
```

`OPENAI_API_KEY` comes from the environment. `LLM_PROVIDER` / `LLM_MODEL` env vars override the file (that's how the Docker image flips to OpenAI).

## Deploy (free tier)

`Dockerfile` + `render.yaml` included — connect the repo on [Render](https://render.com), set `OPENAI_API_KEY`, done. Heads-up: every visitor pressing START spends your tokens; gpt-4o-mini + a spending cap recommended.

## Repo map

| Path | What |
|---|---|
| `bridge/` | WorldState, SimClock, EventBus, ActionExecutor, Simulation runner, patient generator |
| `agents/` | Triage nurse, ER doctor, charge nurse, admin, patient — thin personas over SAGA |
| `skills/` | The 17 actions agents can take, defined in YAML |
| `personas/` | Patient archetypes (the liars, the exaggerators, the frequent flyer) |
| `dashboard/` | FastAPI + HTMX + server-rendered SVG charts. No JS framework. |
| `analytics/` | Post-run metrics: ESI disagreements, conflicts, LWBS, loop detection |
| `tests/` | 38 tests, all LLM-free except one live smoke test |

```bash
poetry run pytest tests/                  # unit tests
poetry run python bridge/main.py 30       # headless 30-sim-minute run + report
```

## Why SAGA?

SAGA (Skill to Action Generation) gives each agent a scored, ranked list of actions from a skill list + context string. That separation — *model proposes, world disposes* — is what keeps a 3B local model usable: the executor catches invented skills and malformed parameters instead of letting them corrupt state, and the interesting behavior (who to triage first, whether to believe the drug-seeker) stays entirely with the model.

## License

MIT
