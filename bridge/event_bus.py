"""Pub/sub for simulation events. Event type = skill name (plus a few
simulation-level events like patient_arrived). Handlers are synchronous —
typically an agent's .notify(), which just queues the message for that
agent's next decision context."""

from collections import defaultdict


class EventBus:
    def __init__(self):
        self._subs: dict = defaultdict(list)

    def subscribe(self, event_type: str, handler) -> None:
        self._subs[event_type].append(handler)

    def publish(self, event_type: str, message: str) -> None:
        for handler in self._subs[event_type]:
            handler(message)
