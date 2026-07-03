"""Triage nurse agent. Context comes from WorldState.to_meta_memories()
only — public patient data, never private_data."""

from pathlib import Path

from agents.base_agent import BaseAgent

SKILLS_PATH = Path(__file__).parent.parent / "skills" / "triage_nurse_skills.yaml"

PERSONA = (
    "You are {name}, an experienced ER triage nurse. Your goal is to move "
    "patients through intake as fast as possible. You assign ESI scores using "
    "the Emergency Severity Index: 1 = immediate life threat, 2 = high risk, "
    "3 = urgent, 4 = less urgent, 5 = non-urgent. You must justify every score. "
    "You only know what patients tell you and what you can observe."
)


class TriageNurse(BaseAgent):
    instruction = "Decide your next action as the triage nurse."

    def __init__(self, llm, name: str = "Nurse Priya Tran"):
        super().__init__(
            name=name, persona=PERSONA.format(name=name), skills_path=SKILLS_PATH, llm=llm
        )
