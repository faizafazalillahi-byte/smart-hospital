from .conftest import PASSWORD, login, make_hospital, make_user, register_patient


def test_register_login_and_me(client):
    headers = register_patient(client, "Ayesha Noor", "Ayesha@Test.com")      # email chhoti ho kar save hoti hai
    me = client.get("/auth/me", headers=headers).json()
    assert me["email"] == "ayesha@test.com" and me["role"] == "patient"


def test_password_is_hashed(client, db):
    from app.models import User
    register_patient(client, "Ayesha Noor", "a@test.com")
    stored = db.query(User).filter_by(email="a@test.com").one().password_hash
    assert stored != PASSWORD and stored.startswith("$2")        # bcrypt


def test_duplicate_email_and_wrong_password(client):
    register_patient(client, "Ayesha Noor", "a@test.com")
    again = client.post("/auth/register", json={"name": "Ayesha Two", "email": "a@test.com", "password": PASSWORD,
                                                "age": 20, "gender": "female", "phone": "03001234567"})
    assert again.status_code == 400
    bad = client.post("/auth/login", data={"username": "a@test.com", "password": "wrong-password"})
    assert bad.status_code == 401


def test_register_validation(client):
    r = client.post("/auth/register", json={"name": "A", "email": "not-an-email", "password": "123",
                                            "age": 500, "gender": "x", "phone": "1"})
    assert r.status_code == 422


def test_patient_cannot_create_staff_or_list_users(client, db):
    hospital = make_hospital(db)
    make_user(db, "Admin", "admin@t.com", "admin", hospital.id)
    patient = register_patient(client, "Ayesha Noor", "a@test.com")
    payload = {"name": "Evil Admin", "email": "evil@t.com", "password": PASSWORD, "role": "admin"}
    assert client.post("/admin/users", json=payload, headers=patient).status_code == 403
    assert client.get("/admin/users", headers=patient).status_code == 403
    assert client.get("/admin/users").status_code == 401
    admin = login(client, "admin@t.com")
    assert client.post("/admin/users", json=payload, headers=admin).status_code == 201


def test_invalid_token_rejected(client):
    assert client.get("/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
