"""Common SAGA interface for all agent types. Agents hold no shared world
state of their own — they see the world only through the context string
built here from WorldState meta-memories, plus EventBus notifications
queued in their inbox."""

from pathlib import Path

import yaml
from fable_saga.actions import ActionsAgent, GeneratedActions, Skill

# llama3.2 echoes placeholders unless told very explicitly not to
PARAM_RULES = (
    "Fill in EVERY parameter with a concrete value — ids exactly as shown in "
    "the world state (like P1 or B3), scores as integers, text fields as real "
    "sentences. Never output null, empty strings, or placeholder values."
)


class BaseAgent:
    instruction = "Decide your next action."

    def __init__(self, name: str, persona: str, skills_path: Path, llm):
        self.name = name
        self.persona = persona
        self.skills = [Skill(**s) for s in yaml.safe_load(skills_path.read_text())]
        self.inbox: list = []
        self._saga = ActionsAgent(llm=llm)

    def notify(self, message: str) -> None:
        """EventBus handler: queue a message for the next decision context."""
        self.inbox.append(message)

    def build_context(self, world) -> str:
        parts = [self.persona, world.to_meta_memories()]
        if self.inbox:
            parts.append(
                "New notifications for you:\n" + "\n".join(f"- {m}" for m in self.inbox)
            )
            self.inbox.clear()
        parts.append(f"{self.instruction} {PARAM_RULES}")
        return "\n\n".join(parts)

    def skills_for_turn(self, exclude: set = frozenset()) -> list:
        """Loop guard: the runner may withhold a skill this agent is spamming.
        Controlling what actions are AVAILABLE is allowed; choosing is SAGA's."""
        available = [s for s in self.skills if s.name not in exclude]
        return available or self.skills  # never hand SAGA an empty skill list

    async def choose_actions(self, context: str, exclude: set = frozenset()) -> GeneratedActions:
        return await self._saga.generate_actions(
            context=context, skills=self.skills_for_turn(exclude), max_tries=2
        )
