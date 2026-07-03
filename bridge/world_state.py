"""Single source of truth for all shared simulation state.

All mutations go through methods here — never direct dict access from agents.
Agents see the world only via to_meta_memories(), which is built exclusively
from patient public_data, so private_data can never leak into an LLM prompt.
Every mutator returns the event string it logged, so callers (ActionExecutor)
can publish it on the EventBus.
"""

import copy

from bridge.time_manager import SimClock, test_duration

MAX_EVENTS = 50
FATIGUE_PER_HOUR = 1.5


class WorldState:
    def __init__(
        self,
        beds_total: int = 20,
        icu_total: int = 4,
        doctors_on_shift: int = 3,
        nurses_on_shift: int = 8,
        clock: SimClock | None = None,
    ):
        self.clock = clock or SimClock()
        self.patients: dict = {}  # patient_id -> Patient
        self.beds: dict = {f"B{i + 1}": None for i in range(beds_total)}  # bed_id -> patient_id
        self.pending_tests: list = []  # {ready_at, patient_id, test_type}
        self._state = {
            "beds": {
                "total": beds_total,
                "occupied": 0,
                "icu": {"total": icu_total, "occupied": 0},
                "boarding_count": 0,
            },
            "staff": {
                "doctors_on_shift": doctors_on_shift,
                "nurses_on_shift": nurses_on_shift,
                "fatigue_levels": {},
            },
            "queue": {
                "waiting_room_count": 0,
                # ponytail: stays 0 until time_manager lands in Phase 3
                "avg_wait_minutes": 0,
                "lwbs_count": 0,
            },
            "time": {"shift": "day", "hour": 8, "surge_active": False},
            "events": [],
        }

    # -- arrival & triage ----------------------------------------------------

    def add_arrival(self, patient) -> str:
        if patient.guid in self.patients:
            raise ValueError(f"duplicate patient id {patient.guid}")
        self.patients[patient.guid] = patient
        patient.public_data["location"] = "waiting_room"
        patient.public_data["arrival_time_minutes"] = self.clock.minutes
        self._state["queue"]["waiting_room_count"] += 1
        p = patient.public_data
        return self.log_event(
            f"Patient {patient.guid} ({p['name']}, {p['age']}yo) arrived. "
            f"Chief complaint: {p['chief_complaint']}"
        )

    def record_assessment(self, patient_id: str, esi_score, rationale: str = "") -> str:
        patient = self._require_patient(patient_id)
        esi = int(esi_score)
        if not 1 <= esi <= 5:
            raise ValueError(f"ESI score must be 1-5, got {esi}")
        patient.public_data["esi_score"] = esi
        note = f" Rationale: {rationale}" if rationale else ""
        return self.log_event(f"Triage: patient {patient_id} assigned ESI {esi}.{note}")

    def flag_critical(self, patient_id: str, urgency_note: str) -> str:
        patient = self._require_patient(patient_id)
        patient.public_data["critical_flag"] = True
        return self.log_event(
            f"CRITICAL: patient {patient_id} escalated to charge nurse. {urgency_note}"
        )

    # -- beds & patient journey ----------------------------------------------

    def assign_bed(self, patient_id: str, bed_id: str, assigned_nurse: str = "") -> str:
        patient = self._require_patient(patient_id)
        if bed_id not in self.beds:
            raise ValueError(f"unknown bed {bed_id!r}")
        if self.beds[bed_id] is not None:
            raise ValueError(f"bed {bed_id} already occupied by {self.beds[bed_id]}")
        if patient_id in self.beds.values():
            raise ValueError(f"patient {patient_id} already has a bed")
        self.beds[bed_id] = patient_id
        self._state["beds"]["occupied"] += 1
        if patient.public_data["location"] == "waiting_room":
            self._state["queue"]["waiting_room_count"] -= 1
        patient.public_data["location"] = f"bed {bed_id}"
        nurse = f" (nurse: {assigned_nurse})" if assigned_nurse else ""
        return self.log_event(f"Patient {patient_id} assigned to bed {bed_id}{nurse}")

    def record_exam(self, patient_id: str, working_diagnosis: str, disposition_plan: str) -> str:
        patient = self._require_patient(patient_id)
        if not working_diagnosis.strip():
            raise ValueError("exam requires a working diagnosis")
        patient.public_data["working_diagnosis"] = working_diagnosis
        patient.public_data["disposition_plan"] = disposition_plan
        return self.log_event(
            f"Exam: patient {patient_id} — working diagnosis: {working_diagnosis}. "
            f"Disposition plan: {disposition_plan}"
        )

    def discharge(self, patient_id: str, discharge_instructions: str = "") -> str:
        patient = self._require_patient(patient_id)
        self._free_bed(patient_id)
        if patient.public_data["location"] == "waiting_room":
            self._state["queue"]["waiting_room_count"] -= 1
        patient.public_data["location"] = "discharged"
        note = f" Instructions: {discharge_instructions}" if discharge_instructions else ""
        return self.log_event(f"Patient {patient_id} discharged.{note}")

    def admit(self, patient_id: str, admitting_service: str, bed_type: str = "general") -> str:
        patient = self._require_patient(patient_id)
        # admitted patients keep their ER bed until an inpatient bed opens —
        # this is the boarding mechanic
        self._state["beds"]["boarding_count"] += 1
        patient.public_data["location"] = "admitted (boarding in ER)"
        return self.log_event(
            f"Patient {patient_id} admitted to {admitting_service} ({bed_type} bed), boarding in ER"
        )

    # -- patient self-actions --------------------------------------------------

    def deteriorate(self, patient_id: str, new_severity, new_symptom: str) -> str:
        patient = self._require_patient(patient_id)
        severity = int(new_severity)
        if not 1 <= severity <= 10:
            raise ValueError(f"severity must be 1-10, got {severity}")
        if not new_symptom.strip():
            raise ValueError("deterioration requires a visible new symptom")
        patient.private_data["actual_severity"] = severity
        patient.public_data.setdefault("visible_symptoms", []).append(new_symptom)
        # the new symptom is visible; the severity number stays private
        return self.log_event(f"Patient {patient_id} looks worse: {new_symptom}")

    def record_lwbs(self, patient_id: str, reason: str = "") -> str:
        patient = self._require_patient(patient_id)
        if patient.public_data["location"] == "waiting_room":
            self._state["queue"]["waiting_room_count"] -= 1
        self._free_bed(patient_id)
        patient.public_data["location"] = "left without being seen"
        self._state["queue"]["lwbs_count"] += 1
        note = f" Reason: {reason}" if reason else ""
        return self.log_event(f"Patient {patient_id} left without being seen.{note}")

    # -- time, tests & fatigue ---------------------------------------------------

    def advance_time(self, sim_minutes: float) -> None:
        self.clock.advance(sim_minutes)
        t = self._state["time"]
        t["hour"], t["shift"] = self.clock.hour, self.clock.shift
        fatigue = self._state["staff"]["fatigue_levels"]
        for name in fatigue:
            fatigue[name] = min(10.0, fatigue[name] + FATIGUE_PER_HOUR * sim_minutes / 60)

    def register_staff(self, *names: str) -> None:
        for name in names:
            self._state["staff"]["fatigue_levels"].setdefault(name, 2.0)

    def order_test(self, patient_id: str, test_type: str, urgency: str = "routine") -> str:
        self._require_patient(patient_id)
        if any(
            t["patient_id"] == patient_id and t["test_type"].upper() == test_type.upper()
            for t in self.pending_tests
        ):
            raise ValueError(f"{test_type} already pending for {patient_id}")
        duration = test_duration(test_type)
        self.pending_tests.append(
            {
                "ready_at": self.clock.minutes + duration,
                "patient_id": patient_id,
                "test_type": test_type,
            }
        )
        return self.log_event(
            f"Test ordered for {patient_id}: {test_type} ({urgency}), "
            f"results in ~{duration} min"
        )

    def deliver_due_tests(self) -> list:
        """Pop tests whose time has come. Results reference the patient's real
        condition — this is how ground truth gets revealed through interaction."""
        due = [t for t in self.pending_tests if t["ready_at"] <= self.clock.minutes]
        self.pending_tests = [t for t in self.pending_tests if t not in due]
        messages = []
        for t in due:
            patient = self.patients[t["patient_id"]]
            messages.append(
                self.log_event(
                    f"RESULT ready — {t['test_type']} for {t['patient_id']}: "
                    f"findings consistent with {patient.private_data['actual_condition']}"
                )
            )
        return messages

    def wait_minutes(self, patient_id: str) -> int:
        patient = self._require_patient(patient_id)
        return int(self.clock.minutes - patient.public_data["arrival_time_minutes"])

    # -- events & views --------------------------------------------------------

    def log_event(self, description: str) -> str:
        self._state["events"].append(description)
        del self._state["events"][:-MAX_EVENTS]
        return description

    def snapshot(self) -> dict:
        return copy.deepcopy(self._state)

    def free_beds(self) -> list:
        return [b for b, occupant in self.beds.items() if occupant is None]

    def to_meta_memories(self) -> str:
        """World state as a SAGA context string. Public patient data ONLY."""
        s = self._state
        free = self.free_beds()
        free_note = ", ".join(free[:5]) + (f" (+{len(free) - 5} more)" if len(free) > 5 else "")
        fatigue = s["staff"]["fatigue_levels"]
        fatigue_note = (
            " Fatigue: " + ", ".join(f"{n} {v:.0f}/10" for n, v in fatigue.items())
            if fatigue
            else ""
        )
        lines = [
            "=== ER WORLD STATE ===",
            f"Time: sim minute {self.clock.minutes:.0f}, {self.clock.shift} shift, "
            f"hour {self.clock.hour}",
            f"Beds: {s['beds']['occupied']}/{s['beds']['total']} occupied "
            f"(ICU {s['beds']['icu']['occupied']}/{s['beds']['icu']['total']}). "
            f"Free beds: {free_note if free else 'NONE'}",
            f"Staff: {s['staff']['doctors_on_shift']} doctors, "
            f"{s['staff']['nurses_on_shift']} nurses on shift.{fatigue_note}",
            f"Waiting room: {s['queue']['waiting_room_count']} patient(s). "
            f"LWBS so far: {s['queue']['lwbs_count']}",
        ]
        if self.pending_tests:
            lines.append(
                "Tests pending: "
                + ", ".join(
                    f"{t['test_type']} for {t['patient_id']} "
                    f"(ready in {max(0, t['ready_at'] - self.clock.minutes):.0f} min)"
                    for t in self.pending_tests
                )
            )
        for patient in self.patients.values():
            p = patient.public_data
            esi = p.get("esi_score") or "not yet assessed"
            flag = " [FLAGGED CRITICAL]" if p.get("critical_flag") else ""
            extra = ""
            if p.get("visible_symptoms"):
                extra += f" New visible symptoms: {'; '.join(p['visible_symptoms'])}."
            if p.get("working_diagnosis"):
                extra += (
                    f" Working diagnosis: {p['working_diagnosis']} "
                    f"(plan: {p.get('disposition_plan', '?')})."
                )
            wait = (
                f" Waiting {self.wait_minutes(patient.guid)} min."
                if p["location"] == "waiting_room"
                else ""
            )
            lines.append(
                f"- [{patient.guid}] {p['name']}, {p['age']}yo. "
                f'Chief complaint: "{p["chief_complaint"]}". '
                f"Reported severity: {p['reported_severity']}/10. "
                f"ESI: {esi}. Location: {p['location']}{flag}.{wait}{extra}"
            )
        if s["events"]:
            lines.append("Recent events:")
            lines.extend(f"- {e}" for e in s["events"][-10:])
        return "\n".join(lines)

    # -- internals ---------------------------------------------------------------

    def _free_bed(self, patient_id: str) -> None:
        for bed_id, occupant in self.beds.items():
            if occupant == patient_id:
                self.beds[bed_id] = None
                self._state["beds"]["occupied"] -= 1
                return

    def _require_patient(self, patient_id: str):
        if patient_id not in self.patients:
            raise KeyError(f"unknown patient id {patient_id!r}")
        return self.patients[patient_id]
