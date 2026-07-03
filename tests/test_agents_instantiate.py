"""Phase 2 done criterion: all 5 agent types instantiate without error."""

from langchain_community.chat_models.fake import FakeListChatModel

from agents.admin import HospitalAdmin
from agents.charge_nurse import ChargeNurse
from agents.er_doctor import ERDoctor
from agents.patient import PatientAgent
from agents.triage_nurse import TriageNurse
from bridge.patient_generator import PatientGenerator

FAKE_LLM = FakeListChatModel(responses=["{}"])


def test_all_five_agent_types_instantiate():
    patient = PatientGenerator().generate()
    agents = [
        TriageNurse(llm=FAKE_LLM),
        ChargeNurse(llm=FAKE_LLM),
        ERDoctor(llm=FAKE_LLM),
        HospitalAdmin(llm=FAKE_LLM),
        PatientAgent(llm=FAKE_LLM, patient=patient),
    ]
    for agent in agents:
        assert agent.skills, f"{type(agent).__name__} loaded no skills"
        assert agent.persona


def test_patient_agent_context_contains_private_data_staff_context_does_not():
    patient = PatientGenerator().generate()
    p_agent = PatientAgent(llm=FAKE_LLM, patient=patient)
    assert patient.private_data["actual_condition"] in p_agent.persona
    for staff in (TriageNurse(llm=FAKE_LLM), ERDoctor(llm=FAKE_LLM)):
        assert patient.private_data["actual_condition"] not in staff.persona


def test_notify_lands_in_context_then_inbox_drains():
    nurse = TriageNurse(llm=FAKE_LLM)
    from bridge.world_state import WorldState

    world = WorldState()
    nurse.notify("Patient P1 arrived")
    context = nurse.build_context(world)
    assert "Patient P1 arrived" in context
    assert nurse.inbox == []
    assert "Patient P1 arrived" not in nurse.build_context(world).split("=== ER WORLD STATE ===")[0]
