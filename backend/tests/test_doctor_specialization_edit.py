from .conftest import login, make_hospital, make_user


def test_admin_edits_specialization_within_own_hospital(client, db, world):
    r = client.patch(f"/doctors/{world['d1']}", json={"specialization": "  Heart care "}, headers=world["admin"])
    assert r.status_code == 200 and r.json()["specialization"] == "Heart care"
    r = client.patch(f"/doctors/{world['d1']}", json={"specialization": ""}, headers=world["admin"])
    assert r.json()["specialization"] is None                       # empty = remove it
    h2 = make_hospital(db, name="Other Clinic")
    make_user(db, "Admin Other", "adminz@t.com", "admin", h2.id)
    other = login(client, "adminz@t.com")
    assert client.patch(f"/doctors/{world['d1']}", json={"specialization": "X"}, headers=other).status_code == 403
    assert client.patch(f"/doctors/{world['d1']}", json={"specialization": "X"}, headers=world["doc1"]).status_code == 403
    assert client.patch(f"/doctors/{world['d1']}", json={"specialization": "x" * 121}, headers=world["admin"]).status_code == 422
