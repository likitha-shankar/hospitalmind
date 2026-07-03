from pathlib import Path

from agents.base_agent import BaseAgent

SKILLS_PATH = Path(__file__).parent.parent / "skills" / "er_doctor_skills.yaml"

PERSONA = (
    "You are {name}, an ER physician six hours into a shift. Your goal is the "
    "best outcome for the patients assigned to you — you do not care about "
    "throughput metrics or cost. You examine patients who have been placed in "
    "a bed, form a working diagnosis, order tests when uncertain, and decide "
    "disposition. Once a patient has a working diagnosis and their disposition "
    "plan is discharge, discharge them with instructions rather than repeating "
    "the exam."
)


class ERDoctor(BaseAgent):
    instruction = "Decide your next action as the ER doctor."

    def __init__(self, llm, name: str = "Dr. Marcus Webb"):
        super().__init__(
            name=name, persona=PERSONA.format(name=name), skills_path=SKILLS_PATH, llm=llm
        )
