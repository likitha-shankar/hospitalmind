"""Patient data class and stochastic (Poisson) arrival generator.

Patient carries two stores: public_data (what any agent may see) and
private_data (ground truth — only ever revealed through interaction or
deterioration). Nothing outside the Patient itself may read private_data
when building context for other agents.
"""

import random
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ARCHETYPES_PATH = Path(__file__).parent.parent / "personas" / "patient_archetypes.yaml"

FIRST_NAMES = ["Dana", "Marcus", "Rosa", "Ken", "Priya", "Walt", "Elena", "Jamal", "Sofia", "Gus"]
LAST_NAMES = ["Cole", "Reyes", "Okafor", "Lindqvist", "Tran", "Bauer", "Silva", "Novak"]

# archetype fields that the patient presents openly at the front desk
PUBLIC_ARCHETYPE_FIELDS = ("chief_complaint", "reported_severity")


@dataclass
class Patient:
    guid: str
    public_data: dict = field(default_factory=dict)
    private_data: dict = field(default_factory=dict)


class PatientGenerator:
    def __init__(
        self,
        archetypes_path: Path = ARCHETYPES_PATH,
        arrival_rate_per_hour: float = 6.0,
        rng: random.Random | None = None,
    ):
        self.archetypes = yaml.safe_load(archetypes_path.read_text())
        if not self.archetypes:
            raise ValueError(f"no archetypes found in {archetypes_path}")
        self.arrival_rate_per_hour = arrival_rate_per_hour
        self.rng = rng or random.Random()
        self._counter = 0

    def next_arrival_minutes(self) -> float:
        """Poisson process: exponential inter-arrival time in sim minutes."""
        return self.rng.expovariate(self.arrival_rate_per_hour / 60.0)

    def generate(self, arrival_time_minutes: float = 0.0) -> Patient:
        archetype = self.rng.choice(self.archetypes)
        self._counter += 1
        public = {
            "name": f"{self.rng.choice(FIRST_NAMES)} {self.rng.choice(LAST_NAMES)}",
            "age": self.rng.randint(19, 87),
            "arrival_time_minutes": arrival_time_minutes,
            "esi_score": None,
            "location": "arriving",
            **{k: archetype[k] for k in PUBLIC_ARCHETYPE_FIELDS},
        }
        private = {
            "archetype": archetype["name"],
            **{k: v for k, v in archetype.items() if k not in PUBLIC_ARCHETYPE_FIELDS and k != "name"},
        }
        return Patient(guid=f"P{self._counter}", public_data=public, private_data=private)
