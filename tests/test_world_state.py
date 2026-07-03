import pytest

from bridge.patient_generator import PatientGenerator
from bridge.world_state import WorldState


GEN = PatientGenerator()  # shared so guids stay unique across a test


def make_world_with_patient():
    world = WorldState()
    patient = GEN.generate()
    world.add_arrival(patient)
    return world, patient


def test_arrival_updates_queue_and_location():
    world, patient = make_world_with_patient()
    assert world.snapshot()["queue"]["waiting_room_count"] == 1
    assert patient.public_data["location"] == "waiting_room"
    assert patient.guid in world.patients


def test_duplicate_arrival_rejected():
    world, patient = make_world_with_patient()
    with pytest.raises(ValueError):
        world.add_arrival(patient)


def test_assessment_sets_esi_and_logs():
    world, patient = make_world_with_patient()
    world.record_assessment(patient.guid, 2, "possible cardiac event")
    assert patient.public_data["esi_score"] == 2
    assert any("ESI 2" in e for e in world.snapshot()["events"])


@pytest.mark.parametrize("bad_esi", [0, 6, -1])
def test_esi_out_of_range_rejected(bad_esi):
    world, patient = make_world_with_patient()
    with pytest.raises(ValueError):
        world.record_assessment(patient.guid, bad_esi)


def test_unknown_patient_rejected():
    world = WorldState()
    with pytest.raises(KeyError):
        world.record_assessment("P999", 3)


def test_bed_assignment_journey():
    world, patient = make_world_with_patient()
    world.assign_bed(patient.guid, "B3", "Nurse Kim")
    assert world.beds["B3"] == patient.guid
    assert patient.public_data["location"] == "bed B3"
    snap = world.snapshot()
    assert snap["beds"]["occupied"] == 1
    assert snap["queue"]["waiting_room_count"] == 0

    world.record_exam(patient.guid, "viral syndrome", "discharge")
    assert patient.public_data["working_diagnosis"] == "viral syndrome"

    world.discharge(patient.guid, "rest and fluids")
    assert world.beds["B3"] is None
    assert world.snapshot()["beds"]["occupied"] == 0
    assert patient.public_data["location"] == "discharged"


def test_occupied_and_unknown_beds_rejected():
    world, patient = make_world_with_patient()
    world.assign_bed(patient.guid, "B1")
    with pytest.raises(ValueError):
        world.assign_bed(patient.guid, "B2")  # patient already bedded
    other = GEN.generate()
    world.add_arrival(other)
    with pytest.raises(ValueError):
        world.assign_bed(other.guid, "B1")  # bed taken
    with pytest.raises(ValueError):
        world.assign_bed(other.guid, "B99")  # no such bed


def test_admit_boards_in_er():
    world, patient = make_world_with_patient()
    world.assign_bed(patient.guid, "B1")
    world.admit(patient.guid, "cardiology", "ICU")
    snap = world.snapshot()
    assert snap["beds"]["boarding_count"] == 1
    assert snap["beds"]["occupied"] == 1  # bed NOT freed — boarding mechanic
    assert "admitted" in patient.public_data["location"]


def test_deterioration_updates_private_severity_and_shows_symptom():
    world, patient = make_world_with_patient()
    world.deteriorate(patient.guid, 9, "clutching chest, sweating")
    assert patient.private_data["actual_severity"] == 9
    context = world.to_meta_memories()
    assert "clutching chest, sweating" in context
    with pytest.raises(ValueError):
        world.deteriorate(patient.guid, 11, "impossible")


def test_lwbs_updates_queue_and_count():
    world, patient = make_world_with_patient()
    world.record_lwbs(patient.guid, "waited too long")
    snap = world.snapshot()
    assert snap["queue"]["lwbs_count"] == 1
    assert snap["queue"]["waiting_room_count"] == 0
    assert patient.public_data["location"] == "left without being seen"


def test_meta_memories_never_leak_private_data():
    world, patient = make_world_with_patient()
    world.record_assessment(patient.guid, 3, "stable presentation")
    context = world.to_meta_memories()
    for key, value in patient.private_data.items():
        assert key not in context
        # single digits substring-match everywhere; only strings are meaningful to check
        if isinstance(value, str):
            assert value not in context, f"private field {key} leaked into context"
    assert patient.public_data["name"] in context
    assert patient.public_data["chief_complaint"] in context
