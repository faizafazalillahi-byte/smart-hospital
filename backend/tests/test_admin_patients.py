from .conftest import login, make_hospital, make_user, walk_in


def test_admin_sees_only_own_hospital_patients(client, db, world):
    walk_in(client, world, "Walk Alpha", doctor="d1")
    walk_in(client, world, "Walk Beta", doctor="d2")
    rows = client.get("/admin/patients", headers=world["admin"]).json()
    assert sorted(r["name"] for r in rows) == ["Walk Alpha", "Walk Beta"]
    assert all(r["visits"] == 1 and "phone" in r for r in rows)
    h2 = make_hospital(db, name="Other Clinic")
    make_user(db, "Admin Other", "adminy@t.com", "admin", h2.id)
    assert client.get("/admin/patients", headers=login(client, "adminy@t.com")).json() == []
    assert client.get("/admin/patients", headers=world["rec"]).status_code == 403


def test_walkin_visits_are_separate_records(client, world):
    """Walk-in ka account nahi hota: har token naya patient record banata hai. Ye known limitation hai."""
    walk_in(client, world, "Same Name", doctor="d1")
    walk_in(client, world, "Same Name", doctor="d1")
    rows = client.get("/admin/patients", headers=world["admin"]).json()
    assert len(rows) == 2 and all(r["visits"] == 1 for r in rows)
