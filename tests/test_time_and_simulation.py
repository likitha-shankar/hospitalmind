from bridge.time_manager import SimClock
from bridge.time_manager import test_duration as duration_for
from bridge.patient_generator import PatientGenerator
from bridge.world_state import WorldState

GEN = PatientGenerator()


def test_clock_hour_and_shift():
    clock = SimClock(start_hour=8)
    assert (clock.hour, clock.shift) == (8, "day")
    clock.advance(8 * 60)
    assert (clock.hour, clock.shift) == (16, "evening")
    clock.advance(8 * 60)
    assert clock.shift == "night"


def test_test_durations():
    assert duration_for("ECG") == 10
    assert duration_for("ct") == 45
    assert duration_for("MRI of the soul") == 30  # default


def test_order_test_schedules_and_delivers_with_condition_reveal():
    world = WorldState()
    patient = GEN.generate()
    world.add_arrival(patient)
    world.order_test(patient.guid, "ECG", "stat")
    assert len(world.pending_tests) == 1
    assert world.deliver_due_tests() == []  # not due yet
    world.advance_time(10)
    results = world.deliver_due_tests()
    assert len(results) == 1
    assert patient.private_data["actual_condition"] in results[0]
    assert world.pending_tests == []


def test_fatigue_rises_with_time():
    world = WorldState()
    world.register_staff("Dr. Webb")
    world.advance_time(120)  # 2 sim hours
    fatigue = world.snapshot()["staff"]["fatigue_levels"]["Dr. Webb"]
    assert fatigue == 5.0  # 2.0 base + 1.5/hr * 2


def test_wait_minutes_tracks_clock():
    world = WorldState()
    patient = GEN.generate()
    world.advance_time(10)
    world.add_arrival(patient)
    world.advance_time(25)
    assert world.wait_minutes(patient.guid) == 25


def test_skills_for_turn_loop_guard():
    from langchain_community.chat_models.fake import FakeListChatModel
    from agents.er_doctor import ERDoctor

    doctor = ERDoctor(llm=FakeListChatModel(responses=["{}"]))
    names = {s.name for s in doctor.skills_for_turn(exclude={"order_test"})}
    assert "order_test" not in names
    assert "examine_patient" in names
    # never hand SAGA an empty list
    assert doctor.skills_for_turn(exclude={s.name for s in doctor.skills}) == doctor.skills
