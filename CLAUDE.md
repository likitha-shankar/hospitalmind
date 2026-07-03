# CLAUDE.md -- Instructions for Claude Code

## PROJECT IDENTITY

This is HospitalMind: an ER Triage Multi-Agent Simulator built on Fable Studio's SAGA framework.

Read PROJECT_BRIEF.md before writing any code. It contains the full architecture, agent roster, skill definitions, patient archetypes, and build sequence. Do not deviate from the architecture defined there without flagging it explicitly.

---

## YOUR OPERATING RULES

### 1. Build in phases. Do not skip ahead.
The build sequence in PROJECT_BRIEF.md has a specific order. Phase 1 must pass before Phase 2 starts. If you are in Phase 1, do not write dashboard code. If you are in Phase 2, do not optimize prompts. Stay in your phase.

### 2. Emergent behavior is the product. Never hard-code outcomes.
You must never write logic that forces a specific agent decision. No `if patient.name == "chest_pain": triage_nurse.assign(ESI=2)`. The only thing your code controls is:
- What information agents receive (Meta-Memories)
- What actions are available (Skills)
- What happens when an action is executed (ActionExecutor)
The decision of WHICH action to take must always come from SAGA, never from your conditional logic.

### 3. ActionExecutor is the most important class.
Every skill in the skills/ YAML files must have a corresponding method in ActionExecutor. If a skill exists without an executor method, the simulation is broken. Check this before marking any phase complete.

### 4. Maintain WorldState as the single source of truth.
No agent object should store its own copy of bed count, queue length, or other shared state. All shared state lives in WorldState. Agents receive a snapshot of WorldState as Meta-Memories. If you find yourself writing `self.beds_available` in an agent class, stop and refactor.

### 5. Test before adding features.
Each phase has associated tests. Do not start the next phase until current tests pass. Tests live in tests/. Run them with `poetry run pytest`.

### 6. LLM config lives in bridge_config.yaml only.
Do not hardcode model names, API keys, or temperatures in Python files. All LLM configuration is read from config/bridge_config.yaml at runtime. This lets us swap Ollama for OpenAI without touching code.

### 7. Patient private data must stay private.
The Patient class has two data stores: `public_data` and `private_data`. When generating Meta-Memories for any agent that is NOT the patient themselves, you must never include private_data fields. The simulation breaks the moment a triage nurse "knows" the patient's actual severity at assessment time.

---

## FILE STRUCTURE RULES

- New agent types go in `agents/` only
- New skills go in `skills/` YAML files only
- New patient archetypes go in `personas/patient_archetypes.yaml`
- World state mutations go through `WorldState` methods only, never direct dict access
- Dashboard routes go in `dashboard/app.py`
- All config is in `config/`

---

## SAGA INTEGRATION NOTES

SAGA is already installed via `fable-saga` on PyPI. Import it as:
```python
from fable_saga import ActionsAgent
from fable_saga.actions import Action, Skill
```

To generate actions for an agent:
```python
agent = ActionsAgent(llm=your_langchain_llm)
result = await agent.generate_actions(
    skills=agent_skills,          # list of Skill objects from YAML
    context=meta_memories_string, # string describing world state + agent state
    retries=2
)
# result.actions is a list of Action objects, scored and ranked
best_action = result.actions[0]
```

The ActionExecutor then maps `best_action.skill` (a string name) to a Python function.

---

## CONVERSATION GENERATION

Use SAGA's ConversationsAgent for inter-agent dialogue:
```python
from fable_saga.conversations import ConversationsAgent

conv_agent = ConversationsAgent(llm=your_langchain_llm)
result = await conv_agent.generate_conversation(
    personas=[agent1_persona, agent2_persona],
    context=conversation_context,
    max_turns=6   # always cap at 6 to prevent drift
)
```

Always pass the full prior conversation history as part of `conversation_context` on subsequent turns.

---

## WHAT DONE LOOKS LIKE FOR EACH PHASE

### Phase 1 done means:
- `poetry run python bridge/main.py` runs without error
- A patient is generated, arrives, and a triage nurse assesses them
- WorldState reflects the assessment
- `poetry run pytest tests/test_world_state.py tests/test_patient_generator.py` passes

### Phase 2 done means:
- All 5 agent types instantiate without error
- A full patient journey works: arrival -> triage -> bed assignment -> doctor exam -> discharge
- EventBus correctly notifies relevant agents of relevant events
- `poetry run pytest tests/` all pass

### Phase 3 done means:
- Running 30 simulation minutes with 3 patients produces at least 1 ESI disagreement or conflict event
- At least 1 patient archetype has deteriorated during a run
- No agent loops (same action 3+ times in a row)

### Phase 4 done means:
- Dashboard loads at localhost:8000
- Real-time feed updates without page refresh
- Bed grid reflects current WorldState
- Simulation can be paused and resumed from UI

---

## WHAT TO DO WHEN STUCK

If SAGA returns empty actions or errors:
1. Print the raw prompt being sent (set `debug_prompt: true` in bridge_config.yaml)
2. Check that skills YAML is valid (run `python -c "import yaml; yaml.safe_load(open('skills/triage_nurse_skills.yaml'))"`)
3. Check that context string is under 3000 tokens (SAGA degrades with very long contexts)
4. Try with temperature 0.3 in bridge_config.yaml for more deterministic action selection

If agents are too cooperative (no conflict):
1. Add competing goals to persona backstories in personas_config.yaml
2. Add resource scarcity to WorldState (reduce beds, reduce staff)
3. Add a high-acuity patient that forces prioritization conflict

---

## NEVER DO THESE THINGS

- Never import OpenAI directly. Use LangChain wrappers only (SAGA requires this)
- Never store secrets in code. Use environment variables
- Never write a patient outcome before SAGA has decided the agent actions that led to it
- Never generate more than 6 conversation turns between two agents in one interaction
- Never modify files in the SAGA library itself

