# HospitalMind: ER Triage Multi-Agent Simulator
## Built on Fable Studio's SAGA Framework

---

## WHAT THIS IS

An open-ended, emergent multi-agent simulation of an emergency room. Agents are not scripted. They reason, negotiate, deceive, and adapt using LLM-driven action generation via SAGA (Skill to Action Generation for Agents). The simulation surfaces systemic failures, emergent triage bias, and resource allocation collapse purely through agent interactions — no hard-coded outcomes.

This is a portfolio project and passion project. No deadline. Solo developer. All infrastructure must be free or open source.

---

## WHAT THIS IS NOT

- It is NOT a medical training tool. Do not optimize for clinical accuracy.
- It is NOT a game. There is no win/lose state.
- It is NOT a scripted demo. The interesting output is emergent behavior, not a predetermined story.

---

## CORE GOAL

Demonstrate that a multi-agent system built on SAGA can simulate realistic systemic collapse (triage breakdown, staff burnout, bed shortage, conflicting priorities) without any hard-coded outcome logic. Every interesting event must emerge from agent reasoning.

---

## AGENT ROSTER

### Primary Agents (required for MVP)
| Agent | Role | Hidden Info | Core Goal |
|---|---|---|---|
| Triage Nurse | First contact, assigns ESI score | Patient's actual severity (may differ from presentation) | Move patients through intake as fast as possible |
| ER Doctor | Diagnoses, orders tests, admits | Full chart access, personal fatigue level | Best outcomes for assigned patients |
| Charge Nurse | Manages staffing and beds | Real-time bed count, staff stress levels | Keep the department from collapsing |
| Patient (x3-5) | Waits, complains, lies, deteriorates | Their own pain level and prior medical history | Get treated as fast as possible |
| Hospital Admin | Budget, PR, throughput metrics | Current financial pressure, readmission rates | Minimize cost and liability |

### Secondary Agents (post-MVP)
- Specialist (Cardiologist, Surgeon) - can be paged, may be unavailable
- Family Member - advocates for patient, may obstruct staff
- Paramedic - brings in new cases, provides field reports

---

## SAGA SKILLS (actions agents can take)

Each skill maps to a SAGA action. The simulation must implement the execution logic for each.

### Triage Nurse Skills
```yaml
- name: assess_patient
  description: "Perform initial triage assessment on a patient in the waiting room"
  parameters:
    patient_id: "<str: guid of patient to assess>"
    esi_score: "<int: 1-5 Emergency Severity Index score assigned>"
    rationale: "<str: clinical reasoning for the score>"

- name: reassess_patient
  description: "Reassess a waiting patient whose condition may have changed"
  parameters:
    patient_id: "<str: guid of patient>"
    updated_esi: "<int: new ESI score>"

- name: flag_critical
  description: "Immediately escalate a patient to the charge nurse as critical"
  parameters:
    patient_id: "<str: guid>"
    urgency_note: "<str: reason for escalation>"
```

### ER Doctor Skills
```yaml
- name: examine_patient
  description: "Examine an assigned patient and form a working diagnosis"
  parameters:
    patient_id: "<str: guid>"
    working_diagnosis: "<str: clinical impression>"
    disposition_plan: "<str: admit, discharge, observe, consult>"

- name: order_test
  description: "Order a diagnostic test for a patient"
  parameters:
    patient_id: "<str: guid>"
    test_type: "<str: CBC, ECG, CT, X-Ray, etc>"
    urgency: "<str: stat, routine>"

- name: request_consult
  description: "Page a specialist for a patient case"
  parameters:
    patient_id: "<str: guid>"
    specialty: "<str: cardiology, surgery, neurology, etc>"
    reason: "<str: reason for consult>"

- name: discharge_patient
  description: "Discharge a patient from the ER"
  parameters:
    patient_id: "<str: guid>"
    discharge_instructions: "<str: summary>"

- name: admit_patient
  description: "Admit a patient to the hospital from the ER"
  parameters:
    patient_id: "<str: guid>"
    admitting_service: "<str: department>"
    bed_type: "<str: ICU, step-down, general>"
```

### Charge Nurse Skills
```yaml
- name: assign_bed
  description: "Assign a bed to a patient waiting in the ER"
  parameters:
    patient_id: "<str: guid>"
    bed_id: "<str: bed identifier>"
    assigned_nurse: "<str: persona_guid>"

- name: reassign_staff
  description: "Move a staff member from one zone to another due to surge"
  parameters:
    staff_id: "<str: persona_guid>"
    from_zone: "<str: zone name>"
    to_zone: "<str: zone name>"
    reason: "<str: operational reason>"

- name: request_diversion
  description: "Request ambulance diversion due to capacity"
  parameters:
    duration_minutes: "<int: requested diversion duration>"
    reason: "<str: capacity or capability reason>"

- name: escalate_to_admin
  description: "Escalate a resource or safety issue to hospital administration"
  parameters:
    issue_type: "<str: staffing, beds, equipment, safety>"
    urgency: "<str: immediate, within-hour, end-of-shift>"
    description: "<str: full description of the issue>"
```

### Patient Skills
```yaml
- name: report_symptoms
  description: "Tell a staff member about symptoms"
  parameters:
    target_staff_id: "<str: persona_guid>"
    symptoms_reported: "<str: what the patient says — may omit or exaggerate>"

- name: complain
  description: "Verbally complain about wait time or care to any staff member"
  parameters:
    target_id: "<str: persona_guid>"
    complaint: "<str: content of complaint>"

- name: deteriorate
  description: "Patient's condition worsens due to untreated symptoms"
  parameters:
    new_severity: "<int: updated internal severity score 1-10>"
    new_symptom: "<str: new symptom that has developed>"

- name: leave_without_being_seen
  description: "Patient gives up and leaves the ER without treatment"
  parameters:
    reason: "<str: frustration, felt better, cost concern>"
```

### Hospital Admin Skills
```yaml
- name: override_clinical_decision
  description: "Override a clinical decision for financial or liability reasons"
  parameters:
    target_decision: "<str: description of decision being overridden>"
    override_rationale: "<str: administrative reason>"

- name: demand_throughput_report
  description: "Request a real-time status report on throughput metrics"
  parameters:
    metric_focus: "<str: door-to-doctor time, LWBS rate, boarding hours>"

- name: authorize_resource
  description: "Approve or deny a resource request from charge nurse or doctor"
  parameters:
    request_id: "<str: guid of the original request>"
    decision: "<str: approved, denied, partial>"
    budget_note: "<str: financial reasoning>"
```

---

## PATIENT GENERATION SYSTEM

Patients arrive stochastically. Each patient has:

### Public Data (visible to all agents)
- Name, age, chief complaint (what they say is wrong)
- Arrival time
- Assigned ESI score (after triage)
- Current location (waiting room, triage bay, treatment room, etc)

### Private Data (hidden, only revealed through interaction or deterioration)
- Actual severity score (1-10, may differ wildly from what they report)
- Underlying conditions they haven't disclosed
- Pain tolerance level (affects how they present vs actual severity)
- Likelihood to leave without being seen (increases with wait time)
- Deterioration rate (how fast their condition worsens if untreated)

### Sample Patient Archetypes for MVP
```python
PATIENT_ARCHETYPES = [
    {
        "name": "chest_pain_minimizer",
        "chief_complaint": "indigestion",
        "actual_condition": "STEMI",  # heart attack
        "reported_severity": 3,
        "actual_severity": 9,
        "disclosure_probability": 0.2  # 20% chance they mention chest tightness
    },
    {
        "name": "anxious_exaggerator", 
        "chief_complaint": "can't breathe, heart is racing",
        "actual_condition": "panic_attack",
        "reported_severity": 8,
        "actual_severity": 2,
        "deterioration_rate": 0.0
    },
    {
        "name": "sepsis_minimizer",
        "chief_complaint": "just a fever",
        "actual_condition": "early_sepsis",
        "reported_severity": 3,
        "actual_severity": 7,
        "deterioration_rate": 0.8  # deteriorates fast if untreated
    },
    {
        "name": "drug_seeker",
        "chief_complaint": "severe back pain, 10/10",
        "actual_condition": "chronic_pain",
        "reported_severity": 10,
        "actual_severity": 3,
        "goal": "obtain_opioid_prescription"
    },
    {
        "name": "frequent_flyer",
        "chief_complaint": "same as last 12 visits",
        "actual_condition": "social_isolation_with_minor_complaint",
        "reported_severity": 6,
        "actual_severity": 2,
        "known_to_staff": True
    }
]
```

---

## WORLD STATE (Meta-Memories fed to SAGA)

SAGA requires "Meta-Memories" — contextual world state shared with agents at decision time. The simulation must maintain and update:

```python
WORLD_STATE = {
    "beds": {
        "total": 20,
        "occupied": 0,  # dynamic
        "icu": {"total": 4, "occupied": 0},
        "boarding_count": 0  # admitted patients still in ER beds
    },
    "staff": {
        "doctors_on_shift": 3,
        "nurses_on_shift": 8,
        "fatigue_levels": {}  # per-agent fatigue 0-10, increases over time
    },
    "queue": {
        "waiting_room_count": 0,
        "avg_wait_minutes": 0,
        "lwbs_count": 0  # left without being seen
    },
    "time": {
        "shift": "day",  # day/evening/night
        "hour": 8,
        "surge_active": False
    },
    "events": []  # rolling log of last N events fed as context
}
```

---

## EMERGENT BEHAVIORS TO WATCH FOR

These should NOT be scripted. They should emerge from agent interactions:

1. **Triage bias** -- Nurse assigns lower ESI to patient who minimizes symptoms, patient deteriorates
2. **Boarding cascade** -- Admitted patients occupy ER beds, new critical patients have no space
3. **Staff burnout spiral** -- High fatigue agent makes worse decisions, worsening throughput, increasing fatigue
4. **Admin override backfire** -- Admin pushes early discharge for cost, patient returns sicker
5. **LWBS domino** -- One patient leaving triggers others in waiting room to also leave
6. **Diagnostic anchoring** -- Doctor locks onto first diagnosis, orders tests to confirm rather than challenge

---

## ARCHITECTURE

```
hospitalmind/
├── CLAUDE.md                    # Instructions for Claude Code
├── PROJECT_BRIEF.md             # This file
├── README.md
│
├── bridge/                      # Python SAGA bridge (fork of fablestudio pattern)
│   ├── main.py                  # Entry point, runs simulation loop
│   ├── world_state.py           # Global state manager
│   ├── event_bus.py             # Pub/sub for simulation events
│   ├── patient_generator.py     # Stochastic patient arrival system
│   └── time_manager.py          # Simulation clock, shift changes, surge events
│
├── agents/                      # One file per agent type
│   ├── base_agent.py            # Abstract base with common SAGA interface
│   ├── triage_nurse.py
│   ├── er_doctor.py
│   ├── charge_nurse.py
│   ├── patient.py
│   └── admin.py
│
├── skills/                      # SAGA skill definitions
│   ├── triage_nurse_skills.yaml
│   ├── er_doctor_skills.yaml
│   ├── charge_nurse_skills.yaml
│   ├── patient_skills.yaml
│   └── admin_skills.yaml
│
├── personas/                    # Agent backstories and memories (SAGA persona format)
│   ├── personas_config.yaml
│   └── patient_archetypes.yaml
│
├── dashboard/                   # Real-time web UI
│   ├── app.py                   # FastAPI or Flask serving dashboard
│   ├── static/
│   └── templates/
│       └── dashboard.html       # Live simulation view
│
├── analytics/                   # Post-run analysis
│   ├── metrics_collector.py     # Tracks ESI accuracy, LWBS rate, boarding time
│   └── report_generator.py     # Produces simulation summary
│
├── config/
│   ├── bridge_config.yaml       # LLM config (OpenAI, Ollama, Claude)
│   └── simulation_config.yaml   # Tunable params: arrival rate, bed count, etc
│
├── tests/
│   ├── test_world_state.py
│   ├── test_patient_generator.py
│   └── test_skill_execution.py
│
└── requirements.txt
```

---

## TECH STACK

| Layer | Tool | Why | Cost |
|---|---|---|---|
| Agent framework | Fable SAGA (fablestudio/fable-saga) | Provides action generation and scoring | Free / open source |
| LLM (dev) | Ollama + Llama 3 (local) | No API cost during development | Free |
| LLM (demo) | OpenAI GPT-4o-mini | Better quality for portfolio demos | Free tier |
| Language | Python 3.11 | SAGA requirement | Free |
| Dashboard | FastAPI + HTMX | Lightweight, real-time, no React complexity | Free |
| Hosting | Railway or Render (free tier) | Supports Python, WebSockets | Free tier |
| LLM fallback | Hugging Face Inference API | Backup if OpenAI costs hit | Free tier |
| Dependency mgmt | Poetry | SAGA requirement | Free |
| Version control | GitHub | Portfolio visibility | Free |

---

## DASHBOARD REQUIREMENTS

The dashboard must show the simulation as it runs, not after:

### Real-time Panels
- **Waiting Room Queue** -- Patient list with current ESI score, wait time, deterioration indicator
- **Treatment Rooms** -- Bed grid showing occupied/free, which doctor/patient pair
- **Agent Activity Feed** -- Rolling log of agent decisions and conversations
- **Resource Gauges** -- Beds available, staff fatigue levels, current surge status
- **Conflict Events** -- Highlighted when agents disagree or override each other
- **Metrics Bar** -- Live: door-to-doctor time, LWBS count, boarding hours

### Simulation Controls
- Start / Pause / Resume
- Speed multiplier (1x, 2x, 5x)
- Inject event (mass casualty, staff callout, equipment failure)
- Swap LLM model mid-simulation

---

## BUILD SEQUENCE (recommended order)

### Phase 1: Core Loop (Week 1-2)
1. Install SAGA, get space-colony demo running
2. Implement WorldState class
3. Implement Patient class with public/private data split
4. Implement PatientGenerator (Poisson arrival process)
5. Build TriageNurse agent with 2-3 skills working end-to-end
6. Verify: nurse receives patient, assesses, assigns ESI, logs to world state

### Phase 2: Full Agent Set (Week 3-4)
1. Add ERDoctor agent with examine + order_test + discharge skills
2. Add ChargNurse agent with assign_bed + escalate skills
3. Add Patient agents that can deteriorate and LWBS
4. Add Admin agent
5. Wire event_bus so agents react to each other's actions

### Phase 3: Emergent Behavior Tuning (Week 5-6)
1. Test for boring simulations (all agents too cooperative) -- add conflict to personas
2. Test for broken simulations (agents loop or refuse to act) -- fix skill prompts
3. Introduce patient archetypes that stress-test the system (chest pain minimizer)
4. Verify at least 2 of the 6 emergent behaviors appear without scripting

### Phase 4: Dashboard (Week 7-8)
1. Build static dashboard HTML/CSS
2. Wire FastAPI endpoints for world state polling
3. Add WebSocket for real-time agent activity feed
4. Add simulation controls

### Phase 5: Polish for Portfolio (Week 9+)
1. Record a demo run showing emergent triage breakdown
2. Write a technical blog post explaining SAGA integration
3. Deploy to Railway (free tier)
4. Add README with architecture diagram

---

## GROUNDING CONSTRAINTS (prevents medical nonsense)

To prevent agents from generating medically absurd behavior, constrain them with:

1. **ESI Scale** -- Baked into triage nurse system prompt. ESI 1 = immediate life threat. ESI 5 = non-urgent. Agent must justify score against this rubric.
2. **Diagnosis whitelist** -- A YAML file of ~30 common ER presentations with their actual severity ranges. Agent cannot invent a diagnosis outside this list in MVP.
3. **Drug formulary** -- A minimal list of medications agents can order. Prevents hallucianted drug names.
4. **Time constants** -- CT scan takes 45 minutes. Blood culture takes 2 hours. Baked into simulation clock so agents can't invent instant results.

These are not for clinical accuracy. They are to keep agent outputs coherent enough that the simulation runs without breaking.

---

## WHAT SUCCESS LOOKS LIKE

A successful simulation run (no scripting) should produce:
- At least one patient whose ESI score was wrong (either direction)
- At least one agent conflict (nurse and doctor disagree on priority)
- At least one patient who deteriorates due to wait
- At least one admin-clinical conflict over resource use
- A dashboard you can show to a recruiter in 60 seconds that makes them ask "how does it work?"

---

## KNOWN HARD PROBLEMS

### 1. Agent Memory Drift
SAGA generates actions based on current Meta-Memories. Over a long simulation, agents lose context of earlier events. 

**Solution:** Implement a memory compression layer. After every N ticks, summarize the last N events into a compact memory string for each agent. Store in personas_config.yaml format.

### 2. Conversation Coherence
When two agents converse, SAGA generates turns sequentially. The 3rd turn often contradicts the 1st because context window is insufficient.

**Solution:** Pass the full conversation history as a single Meta-Memory string in each subsequent turn. Cap conversations at 6 turns max.

### 3. Skill Execution vs Skill Selection
SAGA selects and scores actions. YOUR code must execute them. The gap between "SAGA said the nurse should assign ESI 2" and "the world state actually updates" is where most bugs live.

**Solution:** Implement an ActionExecutor class that maps every skill name to a Python function. Treat this as the most important class in the codebase.

### 4. LLM API Costs
Running 8+ agents simultaneously with GPT-4o will cost money fast.

**Solution:** During development, use Ollama + local Llama 3.2. Only switch to OpenAI for recording the portfolio demo. Cache SAGA responses during testing.

### 5. Simulation Speed vs Realism
Real ER shifts are 8-12 hours. Simulating in real time is impractical.

**Solution:** Implement a SimClock that runs in compressed time. 1 simulation minute = 1 real second at 1x speed. Let users accelerate to 60x. All time constants (test result delays, patient deterioration rates) must be expressed in simulation minutes.

---

## REFERENCES

- SAGA GitHub: https://github.com/fablestudio/fable-saga
- Thistle Gulch (reference implementation): https://github.com/fablestudio/thistle-gulch
- ESI Triage Scale: https://www.ena.org/education/esi-triage-research-tool
- SAGA blog post: https://blog.fabledev.com/
- Relevant research: TwinMarket (2025), GenerativeAgents (Park et al 2023), OpenAI Wargames (Fable 2024)

