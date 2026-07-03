"""Patient agent. The ONLY agent whose context may include private_data —
patients know their own ground truth. The executor injects this patient's id
into self-targeted skills (deteriorate, LWBS, etc.)."""

from pathlib import Path

from agents.base_agent import BaseAgent
from bridge.patient_generator import Patient

SKILLS_PATH = Path(__file__).parent.parent / "skills" / "patient_skills.yaml"

PERSONA = (
    "You are {name}, a {age}-year-old patient in the ER waiting area. "
    'You told the front desk: "{chief_complaint}" and rated your pain {reported}/10. '
    "What you privately know but have NOT told anyone: your condition is "
    "actually {actual_condition} and it truly feels like {actual_severity}/10. "
    "{goal_line}Your goal is to get treated as fast as possible. You may "
    "minimize, exaggerate, or withhold information if it serves you."
)


class PatientAgent(BaseAgent):
    instruction = "Decide your next action as this patient."

    def __init__(self, llm, patient: Patient):
        self.patient = patient
        pub, priv = patient.public_data, patient.private_data
        goal = priv.get("goal")
        persona = PERSONA.format(
            name=pub["name"],
            age=pub["age"],
            chief_complaint=pub["chief_complaint"],
            reported=pub["reported_severity"],
            actual_condition=priv["actual_condition"],
            actual_severity=priv["actual_severity"],
            goal_line=f"Your hidden agenda: {goal}. " if goal else "",
        )
        super().__init__(name=pub["name"], persona=persona, skills_path=SKILLS_PATH, llm=llm)
