from fable_saga.actions import Action

from bridge.action_executor import ActionExecutor
from bridge.event_bus import EventBus
from bridge.patient_generator import PatientGenerator
from bridge.world_state import WorldState


def test_publish_routes_only_to_subscribed_type():
    bus = EventBus()
    got_a, got_b = [], []
    bus.subscribe("a", got_a.append)
    bus.subscribe("b", got_b.append)
    bus.publish("a", "hello")
    assert got_a == ["hello"]
    assert got_b == []


def test_multiple_handlers_all_notified():
    bus = EventBus()
    got1, got2 = [], []
    bus.subscribe("x", got1.append)
    bus.subscribe("x", got2.append)
    bus.publish("x", "msg")
    assert got1 == got2 == ["msg"]


def test_executor_publishes_on_success_not_on_failure():
    world = WorldState()
    patient = PatientGenerator().generate()
    world.add_arrival(patient)
    bus = EventBus()
    received = []
    bus.subscribe("assess_patient", received.append)
    executor = ActionExecutor(world, bus=bus)

    ok, _ = executor.execute(
        Action(skill="assess_patient", parameters={"patient_id": "P999", "esi_score": 2})
    )
    assert not ok
    assert received == []

    ok, msg = executor.execute(
        Action(
            skill="assess_patient",
            parameters={"patient_id": patient.guid, "esi_score": 2, "rationale": "r"},
        )
    )
    assert ok
    assert received == [msg]
    assert "ESI 2" in received[0]
