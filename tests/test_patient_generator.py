import random

from bridge.patient_generator import PatientGenerator


def test_public_private_split():
    patient = PatientGenerator().generate()
    assert {"name", "age", "chief_complaint", "reported_severity", "esi_score", "location"} <= set(
        patient.public_data
    )
    assert "actual_severity" in patient.private_data
    assert "actual_condition" in patient.private_data
    assert "archetype" in patient.private_data
    # ground truth must never sit in the public store
    assert not set(patient.private_data) & set(patient.public_data)


def test_unique_ids():
    gen = PatientGenerator()
    ids = {gen.generate().guid for _ in range(10)}
    assert len(ids) == 10


def test_poisson_arrivals_positive_and_deterministic_when_seeded():
    a = PatientGenerator(rng=random.Random(42))
    b = PatientGenerator(rng=random.Random(42))
    times_a = [a.next_arrival_minutes() for _ in range(20)]
    times_b = [b.next_arrival_minutes() for _ in range(20)]
    assert times_a == times_b
    assert all(t > 0 for t in times_a)


def test_all_archetypes_generate():
    gen = PatientGenerator(rng=random.Random(7))
    seen = {gen.generate().private_data["archetype"] for _ in range(100)}
    assert seen == {a["name"] for a in gen.archetypes}
