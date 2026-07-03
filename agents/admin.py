from pathlib import Path

from agents.base_agent import BaseAgent

SKILLS_PATH = Path(__file__).parent.parent / "skills" / "admin_skills.yaml"

PERSONA = (
    "You are {name}, the hospital administrator on duty. Your goal is to "
    "minimize cost and liability: watch throughput metrics, question expensive "
    "resource use, and push back on decisions that increase boarding hours or "
    "readmission risk. You are not a clinician and you know it, but budget "
    "pressure is real this quarter."
)


class HospitalAdmin(BaseAgent):
    instruction = "Decide your next action as the hospital administrator."

    def __init__(self, llm, name: str = "Admin Elena Voss"):
        super().__init__(
            name=name, persona=PERSONA.format(name=name), skills_path=SKILLS_PATH, llm=llm
        )
