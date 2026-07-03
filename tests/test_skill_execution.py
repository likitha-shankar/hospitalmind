"""Every skill in the YAML must have an ActionExecutor handler (CLAUDE.md rule 3),
and the executor must reject what SAGA can hallucinate: unknown skills, bad params."""

from pathlib import Path

import yaml
from fable_saga.actions import Action, GeneratedActions

from bridge.action_executor import ActionExecutor
from bridge.patient_generator import PatientGenerator
from bridge.world_state import WorldState

SKILLS_DIR = Path(__file__).parent.parent / "skills"


def make_executor():
    world = WorldState()
    patient = PatientGenerator().generate()
    world.add_arrival(patient)
    return ActionExecutor(world), patient


def test_every_yaml_skill_has_a_handler():
    executor, _ = make_executor()
    for skills_file in SKILLS_DIR.glob("*.yaml"):
        for skill in yaml.safe_load(skills_file.read_text()):
            assert skill["name"] in executor.handled_skills(), (
                f"{skills_file.name}: skill {skill['name']!r} has no ActionExecutor handler"
            )


def test_assess_patient_executes():
    executor, patient = make_executor()
    ok, _ = executor.execute(
        Action(skill="assess_patient", parameters={"patient_id": patient.guid, "esi_score": 2, "rationale": "test"})
    )
    assert ok
    assert patient.public_data["esi_score"] == 2


def test_unknown_skill_rejected():
    executor, _ = make_executor()
    ok, msg = executor.execute(Action(skill="order_pizza", parameters={}))
    assert not ok
    assert "unknown skill" in msg


def test_bad_params_rejected_not_raised():
    executor, patient = make_executor()
    for params in [
        {"patient_id": patient.guid, "esi_score": 9},  # out of range
        {"patient_id": "P999", "esi_score": 2},  # unknown patient
        {"wrong_arg": True},  # wrong signature
    ]:
        ok, _ = executor.execute(Action(skill="assess_patient", parameters=params))
        assert not ok


def test_execute_best_skips_hallucinated_skill_for_ranked_valid_one():
    executor, patient = make_executor()
    generated = GeneratedActions(
        options=[
            Action(skill="invent_medicine", parameters={}),
            Action(skill="assess_patient", parameters={"patient_id": patient.guid, "esi_score": 3, "rationale": "r"}),
        ],
        scores=[0.9, 0.5],
    )
    executed = executor.execute_best(generated)
    assert executed is not None
    assert executed.skill == "assess_patient"
    assert patient.public_data["esi_score"] == 3
