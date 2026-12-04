import pytest

from app.services import triage as triage_service
from app.services.triage_rules import abnormal_findings, rule_floor

from .conftest import CRITICAL, NORMAL, walk_in


def order(client, headers):
    return [(e["token_no"], e["priority"]) for e in client.get("/queue/today", headers=headers).json()
            if e["status"] == "waiting"]


def test_rules_unit():
    vitals = dict(heart_rate=88, bp_systolic=120, bp_diastolic=80, temperature=36.8, spo2=98, pain_level=2)
    assert rule_floor(35, vitals, [])[0] == 4                                         # koi rule nahi
    assert rule_floor(35, {**vitals, "spo2": 82}, [])[0] == 1                         # bohat kam oxygen
    assert rule_floor(35, {**vitals, "spo2": 90}, [])[0] == 2
    assert rule_floor(50, vitals, ["chest_pain"])[0] == 2
    assert rule_floor(5, {**vitals, "heart_rate": 150}, [])[0] == 4                   # bachche ke liye normal
    assert rule_floor(35, {**vitals, "heart_rate": 155}, [])[0] == 1                  # bade ke liye khatarnak
    reasons = rule_floor(30, {**vitals, "spo2": 82}, [])[1]
    assert len([r for r in reasons if "Oxygen" in r]) == 1                            # ek vital ki ek hi wajah
    assert "Oxygen kam (91%)" in abnormal_findings(35, {**vitals, "spo2": 91})


def test_critical_patient_jumps_the_queue(client, world):
    first, second, third = (walk_in(client, world, f"Pat {i}") for i in range(3))
    r = client.post("/triage", json={"appointment_id": third["id"], **CRITICAL}, headers=world["rec"])
    assert r.status_code == 200
    body = r.json()
    assert body["priority"] == 1 and body["label"] == "Critical" and body["rule_label"] == "Critical"
    assert body["method"] == "rules"                                                  # test me AI model band hai
    assert order(client, world["doc1"])[0] == (third["token_no"], 1)
    assert client.post("/queue/call-next", headers=world["doc1"]).json()["token_no"] == third["token_no"]


def test_without_model_untriaged_default_is_medium_and_normal_stays_medium(client, world):
    appt = walk_in(client, world)
    r = client.post("/triage", json={"appointment_id": appt["id"], **NORMAL}, headers=world["rec"]).json()
    assert r["priority"] == 3 and r["model_priority"] is None                         # bina buniyad ke Low nahi


@pytest.mark.parametrize("change", [
    {"bp_systolic": 70, "bp_diastolic": 90},          # neeche wala BP zyada
    {"spo2": 120}, {"heart_rate": 5}, {"pain_level": 11}, {"temperature": 60}, {"symptoms": ["not_a_symptom"]},
])
def test_triage_input_validation(client, world, change):
    appt = walk_in(client, world)
    r = client.post("/triage", json={"appointment_id": appt["id"], **{**NORMAL, **change}}, headers=world["rec"])
    assert r.status_code == 422


def test_triage_permissions_and_state(client, world):
    appt = walk_in(client, world)
    body = {"appointment_id": appt["id"], **NORMAL}
    assert client.post("/triage", json=body, headers=world["patient"]).status_code == 403
    assert client.post("/triage", json=body).status_code == 401
    assert client.post("/triage", json=body, headers=world["doc2"]).status_code == 403    # dusre doctor ka patient
    assert client.post("/triage", json={**body, "appointment_id": 9999}, headers=world["rec"]).status_code == 404
    client.post("/queue/call-next", headers=world["doc1"])
    client.post(f"/queue/{appt['id']}/complete", headers=world["doc1"])
    assert client.post("/triage", json=body, headers=world["rec"]).status_code == 400    # complete ho chuka


def test_override_needs_reason_and_is_audited(client, world):
    a, b = walk_in(client, world, "First"), walk_in(client, world, "Second")
    path = f"/triage/{b['id']}/override"
    assert client.post(path, json={"priority": 2, "reason": "x"}, headers=world["doc1"]).status_code == 422
    assert client.post(path, json={"priority": 2, "reason": "Seene me bechaini"}, headers=world["doc1"]).status_code == 200
    assert order(client, world["doc1"])[0][0] == b["token_no"]                         # High pehle aa gaya
    history = client.get(f"/triage/{b['id']}", headers=world["rec"]).json()["history"]
    assert history[-1]["kind"] == "override" and history[-1]["by"] == "Dr One" and "bechaini" in history[-1]["note"]
    assert client.post(f"/triage/{a['id']}/override", json={"priority": 1, "reason": "test test"},
                       headers=world["doc2"]).status_code == 403


def test_assessment_is_saved_with_vitals(client, world):
    appt = walk_in(client, world)
    client.post("/triage", json={"appointment_id": appt["id"], **CRITICAL}, headers=world["rec"])
    detail = client.get(f"/triage/{appt['id']}", headers=world["doc1"]).json()
    assert detail["triaged"] and detail["vitals"]["spo2"] == 82 and detail["symptoms"] == ["shortness_of_breath"]
    assert client.get("/triage/symptoms").json()[0]["key"] == "chest_pain"


def test_corrupt_model_falls_back_to_rules(tmp_path, monkeypatch):
    bad = tmp_path / "broken.joblib"
    bad.write_bytes(b"not a model")
    monkeypatch.setattr(triage_service, "MODEL_PATH", bad)
    triage_service.reset()
    vitals = {k: v for k, v in CRITICAL.items() if k != "symptoms"}
    result = triage_service.assess(30, vitals, [])
    assert result["method"] == "rules" and result["priority"] == 1
    triage_service.reset()
