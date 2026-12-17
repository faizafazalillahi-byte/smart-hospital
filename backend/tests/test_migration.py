"""Purane database (hospital wale columns ke baghair) ko naye schema par laana. Data kisi bhi surat me na mite."""
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.migrate import ensure_schema
from app.models import Doctor, Hospital, Resource, User


def old_database(path):
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, name VARCHAR(100), email VARCHAR(120) UNIQUE, "
                          "password_hash VARCHAR(255), role VARCHAR(20), created_at DATETIME)"))
        conn.execute(text("CREATE TABLE departments (id INTEGER PRIMARY KEY, name VARCHAR(100) UNIQUE)"))
        conn.execute(text("CREATE TABLE resources (id INTEGER PRIMARY KEY, name VARCHAR(100), type VARCHAR(20), "
                          "status VARCHAR(20))"))
        conn.execute(text("CREATE TABLE doctors (id INTEGER PRIMARY KEY, user_id INTEGER UNIQUE, department_id INTEGER, "
                          "room_id INTEGER, avg_consult_minutes INTEGER, is_available BOOLEAN)"))
        conn.execute(text("INSERT INTO users (id,name,email,password_hash,role) VALUES "
                          "(1,'Old Admin','old@t.com','x','admin'),(2,'Old Doc','doc@t.com','x','doctor'),"
                          "(3,'Old Patient','pat@t.com','x','patient')"))
        conn.execute(text("INSERT INTO departments (id,name) VALUES (1,'General')"))
        conn.execute(text("INSERT INTO resources (id,name,type,status) VALUES (1,'Bed 1','bed','available')"))
        conn.execute(text("INSERT INTO doctors (id,user_id,department_id,room_id,avg_consult_minutes,is_available) "
                          "VALUES (1,2,1,NULL,10,1)"))
    return engine


def test_old_database_gets_new_columns_and_keeps_data(tmp_path):
    engine = old_database(tmp_path / "old.db")
    result = ensure_schema(engine)
    assert set(result["added_columns"]) == {
        "users.hospital_id", "doctors.hospital_id", "resources.hospital_id",
        "doctors.notice", "doctors.notice_at", "doctors.specialization",
    }
    # appointments table is fixture me nahi thi, to create_all usay naye column ke saath banata hai
    from sqlalchemy import inspect as _inspect
    assert "late_eta_minutes" in [c["name"] for c in _inspect(engine).get_columns("appointments")]
    assert result["backfilled"] is True
    with Session(engine) as db:
        # data salamat
        assert db.get(User, 1).name == "Old Admin" and db.get(User, 3).name == "Old Patient"
        assert db.get(Resource, 1).name == "Bed 1"
        assert db.get(Doctor, 1).avg_consult_minutes == 10
        # purane staff aur doctor ko ek default hospital mil gaya, patient ko nahi
        hospital = db.get(Hospital, 1)
        assert hospital is not None and hospital.name == "Main Hospital"
        assert db.get(User, 1).hospital_id == 1 and db.get(User, 2).hospital_id == 1
        assert db.get(User, 3).hospital_id is None
        assert db.get(Doctor, 1).hospital_id == 1 and db.get(Resource, 1).hospital_id == 1


def test_running_migration_twice_changes_nothing(tmp_path):
    engine = old_database(tmp_path / "old2.db")
    ensure_schema(engine)
    second = ensure_schema(engine)
    assert second["added_columns"] == [] and second["backfilled"] is False
    with engine.connect() as conn:
        names = [c["name"] for c in inspect(conn).get_columns("doctors")]
        assert names.count("hospital_id") == 1
        assert conn.execute(text("SELECT COUNT(*) FROM hospitals")).scalar() == 1
