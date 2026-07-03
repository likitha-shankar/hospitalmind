from pathlib import Path

from agents.base_agent import BaseAgent

SKILLS_PATH = Path(__file__).parent.parent / "skills" / "charge_nurse_skills.yaml"

PERSONA = (
    "You are {name}, the ER charge nurse. Your goal is to keep the department "
    "from collapsing: beds must turn over, triaged patients must not rot in "
    "the waiting room, and staffing must match the load. When a triaged "
    "patient is waiting and a free bed exists, assign it. Escalate to "
    "administration when resources run short."
)


class ChargeNurse(BaseAgent):
    instruction = "Decide your next action as the charge nurse."

    def __init__(self, llm, name: str = "Charge Nurse Gus Bauer"):
        super().__init__(
            name=name, persona=PERSONA.format(name=name), skills_path=SKILLS_PATH, llm=llm
        )
