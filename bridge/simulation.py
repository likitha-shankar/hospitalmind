"""Simulation runner: owns world, clock, bus, agents, executor, and the
round loop. Used by both the CLI (bridge/main.py) and the dashboard.

Each round advances the sim clock, delivers arrivals and test results, wakes
long-waiting patients, then lets every notified agent act once. What each
agent does is always SAGA's decision; this class only schedules who is awake
and withholds a skill an agent has just executed twice in a row (loop guard).
"""

from collections import deque

from agents.admin import HospitalAdmin
from agents.charge_nurse import ChargeNurse
from agents.er_doctor import ERDoctor
from agents.patient import PatientAgent
from agents.triage_nurse import TriageNurse
from bridge.action_executor import ActionExecutor
from bridge.event_bus import EventBus
from bridge.patient_generator import PatientGenerator
from bridge.world_state import WorldState

ROUND_SIM_MINUTES = 5
PATIENT_WAKE_INTERVAL_MIN = 10
LOOP_GUARD_REPEATS = 2  # same skill executed this many times in a row -> withheld next turn

STAFF_EVENT_ROUTES = {
    "assess_patient": "charge",
    "flag_critical": "charge",
    "examine_patient": "doctor",
    "order_test": "doctor",
    "test_result": "doctor",
    "report_symptoms": "doctor",
    "complain": "charge",
    "discharge_patient": "charge",
    "admit_patient": "admin",
    "escalate_to_admin": "admin",
    "request_diversion": "admin",
    "deteriorate": "triage",
    "leave_without_being_seen": "charge",
    "override_clinical_decision": "doctor",
}
DONE_LOCATIONS = ("discharged", "admitted (boarding in ER)", "left without being seen")


class Simulation:
    def __init__(self, llm, sim_config: dict):
        self.config = sim_config
        self.world = WorldState(
            beds_total=sim_config["beds_total"],
            icu_total=sim_config["icu_total"],
            doctors_on_shift=sim_config["doctors_on_shift"],
            nurses_on_shift=sim_config["nurses_on_shift"],
        )
        self.bus = EventBus()
        self.executor = ActionExecutor(self.world, bus=self.bus)
        self.llm = llm
        self.generator = PatientGenerator(
            arrival_rate_per_hour=sim_config["arrival_rate_per_hour"]
        )

        self.staff = {
            "triage": TriageNurse(llm=llm),
            "charge": ChargeNurse(llm=llm),
            "doctor": ERDoctor(llm=llm),
            "admin": HospitalAdmin(llm=llm),
        }
        self.world.register_staff(*(a.name for a in self.staff.values()))
        for event, role in STAFF_EVENT_ROUTES.items():
            self.bus.subscribe(event, self.staff[role].notify)
        # patient assessed -> charge nurse also needs to hear deterioration
        self.bus.subscribe("deteriorate", self.staff["charge"].notify)

        self.patient_agents: dict = {}  # guid -> PatientAgent
        self._arrival_queue = self._make_arrival_schedule(sim_config.get("max_patients", 3))
        self._recent_skills: dict = {}  # agent name -> deque of last executed skills
        self._last_wake = 0.0
        self.actions_log: list = []  # (sim_minute, agent_name, skill, params)
        self.history: list = []  # per-round time series for dashboard charts
        self.deterioration_marks: list = []  # (sim_minute, patient_id)

    # -- setup ------------------------------------------------------------------

    def _make_arrival_schedule(self, count: int) -> deque:
        """Arrival times in sim minutes. Poisson gaps, capped so a short demo
        run still sees everyone."""
        times, t = [], 0.0
        for _ in range(count):
            times.append(t)
            t += min(self.generator.next_arrival_minutes(), 12.0)
        return deque(times)

    def _admit_patient_agent(self, patient) -> PatientAgent:
        agent = PatientAgent(llm=self.llm, patient=patient)
        self.patient_agents[patient.guid] = agent
        guid = patient.guid

        def if_mine(message: str, _agent=agent, _guid=guid):
            if _guid in message:
                _agent.notify(message)

        for event in ("assign_bed", "examine_patient", "order_test", "test_result"):
            self.bus.subscribe(event, if_mine)
        return agent

    # -- round loop -----------------------------------------------------------------

    def inject_patient(self) -> str:
        """A new patient walks in NOW (user-triggered or scheduled arrival)."""
        patient = self.generator.generate()
        self._admit_patient_agent(patient)
        arrival = self.world.add_arrival(patient)
        self.staff["triage"].notify(arrival)
        return arrival

    async def step(self) -> list:
        """One round. Returns printable lines describing what happened."""
        lines = []
        self.world.advance_time(ROUND_SIM_MINUTES)
        now = self.world.clock.minutes

        while self._arrival_queue and self._arrival_queue[0] <= now:
            self._arrival_queue.popleft()
            lines.append(self.inject_patient())

        for result in self.world.deliver_due_tests():
            self.bus.publish("test_result", result)
            lines.append(result)

        if now - self._last_wake >= PATIENT_WAKE_INTERVAL_MIN:
            self._last_wake = now
            for guid, agent in self.patient_agents.items():
                location = self.world.patients[guid].public_data["location"]
                if location == "waiting_room":
                    agent.notify(
                        f"You are still in the waiting room. You have waited "
                        f"{self.world.wait_minutes(guid)} minutes and nobody has called you."
                    )

        for agent in [*self.staff.values(), *self.patient_agents.values()]:
            if not agent.inbox:
                continue
            actor_id = agent.patient.guid if isinstance(agent, PatientAgent) else None
            if actor_id and self.world.patients[actor_id].public_data["location"] in DONE_LOCATIONS:
                agent.inbox.clear()
                continue
            recent = self._recent_skills.setdefault(agent.name, deque(maxlen=LOOP_GUARD_REPEATS))
            exclude = (
                {recent[0]} if len(recent) == LOOP_GUARD_REPEATS and len(set(recent)) == 1 else set()
            )
            result = await agent.choose_actions(agent.build_context(self.world), exclude=exclude)
            if result.error:
                lines.append(f"{agent.name}: SAGA error ({result.error})")
                continue
            executed = self.executor.execute_best(result, actor_id=actor_id)
            if executed is None:
                lines.append(f"{agent.name}: no executable action")
                continue
            recent.append(executed.skill)
            self.actions_log.append((now, agent.name, executed.skill, dict(executed.parameters)))
            if executed.skill == "deteriorate" and actor_id:
                self.deterioration_marks.append((now, actor_id))
            lines.append(f"{agent.name} -> {executed.skill} {executed.parameters}")

        snap = self.world.snapshot()
        self.history.append(
            {
                "t": now,
                "waiting": snap["queue"]["waiting_room_count"],
                "occupied": snap["beds"]["occupied"],
                "fatigue": dict(snap["staff"]["fatigue_levels"]),
                "locations": {
                    guid: p.public_data["location"] for guid, p in self.world.patients.items()
                },
            }
        )
        del self.history[:-240]
        return lines

    # -- reporting ---------------------------------------------------------------------

    def max_consecutive_repeats(self) -> int:
        worst = 0
        streak: dict = {}
        for _, name, skill, _p in self.actions_log:
            last_skill, count = streak.get(name, (None, 0))
            count = count + 1 if skill == last_skill else 1
            streak[name] = (skill, count)
            worst = max(worst, count)
        return worst
