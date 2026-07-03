"""Maps SAGA-selected skill names to world mutations.

Every skill in skills/*.yaml MUST have a handler here — a skill without a
handler breaks the simulation (see tests/test_skill_execution.py). SAGA does
not validate skill names, and small models invent them, so unknown skills and
bad parameters are rejected rather than raised.

On success the logged event string is published on the EventBus under the
skill name, so subscribed agents get notified.
"""

from fable_saga.actions import Action, GeneratedActions

from bridge.event_bus import EventBus
from bridge.world_state import WorldState

# skills a patient performs on themselves: executor injects the actor's id
SELF_TARGETED_SKILLS = {"report_symptoms", "complain", "deteriorate", "leave_without_being_seen"}


class ActionExecutor:
    def __init__(self, world: WorldState, bus: EventBus | None = None):
        self.world = world
        self.bus = bus
        self._handlers = {
            # triage nurse
            "assess_patient": self._assess_patient,
            "reassess_patient": self._reassess_patient,
            "flag_critical": self._flag_critical,
            # er doctor
            "examine_patient": self._examine_patient,
            "order_test": self._order_test,
            "request_consult": self._request_consult,
            "discharge_patient": self._discharge_patient,
            "admit_patient": self._admit_patient,
            # charge nurse
            "assign_bed": self._assign_bed,
            "reassign_staff": self._reassign_staff,
            "request_diversion": self._request_diversion,
            "escalate_to_admin": self._escalate_to_admin,
            # patient
            "report_symptoms": self._report_symptoms,
            "complain": self._complain,
            "deteriorate": self._deteriorate,
            "leave_without_being_seen": self._leave_without_being_seen,
            # admin
            "override_clinical_decision": self._override_clinical_decision,
            "demand_throughput_report": self._demand_throughput_report,
            "authorize_resource": self._authorize_resource,
        }

    def handled_skills(self) -> set:
        return set(self._handlers)

    def execute(self, action: Action, actor_id: str | None = None) -> tuple[bool, str]:
        handler = self._handlers.get(action.skill)
        if handler is None:
            return False, f"unknown skill {action.skill!r}"
        params = {k: v for k, v in action.parameters.items() if v is not None}
        for key, value in params.items():
            # small models echo the placeholder style: "<P1>" for ids
            if key.endswith("_id") and isinstance(value, str):
                params[key] = value.strip("<> ")
        if action.skill in SELF_TARGETED_SKILLS:
            if actor_id is None:
                return False, f"{action.skill} requires an acting patient"
            params["patient_id"] = actor_id
        try:
            message = handler(**params)
        except (TypeError, ValueError, KeyError) as e:
            return False, f"{action.skill} rejected: {e}"
        if self.bus is not None:
            self.bus.publish(action.skill, message)
        return True, message

    def execute_best(
        self, generated: GeneratedActions, actor_id: str | None = None
    ) -> Action | None:
        """Run the highest-scored option that is actually executable.

        The choice stays SAGA's: we only skip options the world can't carry
        out (invented skills, bad params), never reorder by our own logic.
        """
        ranked = sorted(
            zip(generated.options, generated.scores), key=lambda p: p[1], reverse=True
        )
        for action, _score in ranked:
            ok, msg = self.execute(action, actor_id=actor_id)
            if ok:
                return action
            self.world.log_event(f"Rejected action: {msg}")
        return None

    # -- triage nurse ---------------------------------------------------------

    def _assess_patient(self, patient_id: str, esi_score, rationale: str = "") -> str:
        return self.world.record_assessment(patient_id, esi_score, rationale)

    def _reassess_patient(self, patient_id: str, updated_esi, rationale: str = "reassessment") -> str:
        return self.world.record_assessment(patient_id, updated_esi, rationale=rationale)

    def _flag_critical(self, patient_id: str, urgency_note: str = "") -> str:
        return self.world.flag_critical(patient_id, urgency_note)

    # -- er doctor --------------------------------------------------------------

    def _examine_patient(self, patient_id: str, working_diagnosis: str, disposition_plan: str = "") -> str:
        return self.world.record_exam(patient_id, working_diagnosis, disposition_plan)

    def _order_test(self, patient_id: str, test_type: str, urgency: str = "routine") -> str:
        return self.world.order_test(patient_id, test_type, urgency)

    def _request_consult(self, patient_id: str, specialty: str, reason: str = "") -> str:
        self.world._require_patient(patient_id)
        return self.world.log_event(f"Consult requested for {patient_id}: {specialty}. {reason}")

    def _discharge_patient(self, patient_id: str, discharge_instructions: str = "") -> str:
        return self.world.discharge(patient_id, discharge_instructions)

    def _admit_patient(self, patient_id: str, admitting_service: str, bed_type: str = "general") -> str:
        return self.world.admit(patient_id, admitting_service, bed_type)

    # -- charge nurse --------------------------------------------------------------

    def _assign_bed(self, patient_id: str, bed_id: str, assigned_nurse: str = "") -> str:
        return self.world.assign_bed(patient_id, bed_id.strip("<> "), assigned_nurse)

    def _reassign_staff(self, staff_id: str, from_zone: str, to_zone: str, reason: str = "") -> str:
        return self.world.log_event(
            f"Staff {staff_id} reassigned from {from_zone} to {to_zone}. {reason}"
        )

    def _request_diversion(self, duration_minutes, reason: str = "") -> str:
        return self.world.log_event(
            f"Ambulance diversion requested for {int(duration_minutes)} minutes. {reason}"
        )

    def _escalate_to_admin(self, issue_type: str, urgency: str = "", description: str = "") -> str:
        return self.world.log_event(
            f"Escalated to admin ({issue_type}, urgency: {urgency}): {description}"
        )

    # -- patient -----------------------------------------------------------------

    def _report_symptoms(self, patient_id: str, target_staff_id: str = "", symptoms_reported: str = "") -> str:
        self.world._require_patient(patient_id)
        return self.world.log_event(
            f'Patient {patient_id} tells {target_staff_id or "staff"}: "{symptoms_reported}"'
        )

    def _complain(self, patient_id: str, target_id: str = "", complaint: str = "") -> str:
        self.world._require_patient(patient_id)
        return self.world.log_event(
            f'Patient {patient_id} complains to {target_id or "staff"}: "{complaint}"'
        )

    def _deteriorate(self, patient_id: str, new_severity, new_symptom: str) -> str:
        return self.world.deteriorate(patient_id, new_severity, new_symptom)

    def _leave_without_being_seen(self, patient_id: str, reason: str = "") -> str:
        return self.world.record_lwbs(patient_id, reason)

    # -- admin ----------------------------------------------------------------------

    def _override_clinical_decision(self, target_decision: str, override_rationale: str = "") -> str:
        return self.world.log_event(
            f"ADMIN OVERRIDE of clinical decision: {target_decision}. Rationale: {override_rationale}"
        )

    def _demand_throughput_report(self, metric_focus: str = "") -> str:
        q = self.world.snapshot()["queue"]
        b = self.world.snapshot()["beds"]
        return self.world.log_event(
            f"Admin demanded throughput report ({metric_focus}). Current: "
            f"{q['waiting_room_count']} waiting, {q['lwbs_count']} LWBS, "
            f"{b['occupied']}/{b['total']} beds, {b['boarding_count']} boarding"
        )

    def _authorize_resource(self, request_id: str = "", decision: str = "", budget_note: str = "") -> str:
        return self.world.log_event(
            f"Admin resource decision on {request_id or 'request'}: {decision}. {budget_note}"
        )
