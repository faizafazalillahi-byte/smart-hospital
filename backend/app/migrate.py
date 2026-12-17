"""Brings an old database up to the new schema (without deleting data).

SQLAlchemy's create_all only creates NEW tables; it does not add new columns to existing tables.
So columns added later are added here with "ALTER TABLE ... ADD COLUMN".
This runs when the server starts and in create_tables.py. Running it again does not break anything.
"""
from sqlalchemy import inspect, select, text, update
from sqlalchemy.orm import Session

from .database import Base
from .models import Doctor, Hospital, Resource, User

# (table, column, SQL type). Naya column jorna ho to yahan ek line barhayein.
ADDED_COLUMNS = [
    ("users", "hospital_id", "INTEGER REFERENCES hospitals(id)"),
    ("doctors", "hospital_id", "INTEGER REFERENCES hospitals(id)"),
    ("resources", "hospital_id", "INTEGER REFERENCES hospitals(id)"),
    ("doctors", "notice", "VARCHAR(200)"),
    ("doctors", "notice_at", "TIMESTAMP"),
    ("doctors", "specialization", "VARCHAR(120)"),
    ("appointments", "late_eta_minutes", "INTEGER"),
]

DEFAULT_HOSPITAL = "Main Hospital"
STAFF_ROLES = ["admin", "reception", "doctor"]


def ensure_schema(engine) -> dict:
    """Creates missing tables and columns, and links old data to a default hospital."""
    Base.metadata.create_all(bind=engine)          # nayi tables (jaise hospitals)
    added = []
    with engine.begin() as conn:
        inspector = inspect(conn)
        tables = set(inspector.get_table_names())
        for table, column, ddl in ADDED_COLUMNS:
            if table in tables and column not in {c["name"] for c in inspector.get_columns(table)}:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
                added.append(f"{table}.{column}")

    # Give old data (doctors, rooms and staff without a hospital) a default hospital
    with Session(engine) as db:
        orphans = (
            db.scalar(select(User.id).where(User.hospital_id.is_(None), User.role.in_(STAFF_ROLES)).limit(1))
            or db.scalar(select(Doctor.id).where(Doctor.hospital_id.is_(None)).limit(1))
            or db.scalar(select(Resource.id).where(Resource.hospital_id.is_(None)).limit(1))
        )
        if orphans:
            hospital = db.scalar(select(Hospital).order_by(Hospital.id).limit(1))
            if hospital is None:
                hospital = Hospital(name=DEFAULT_HOSPITAL, city="Daska")
                db.add(hospital)
                db.flush()
            db.execute(update(Doctor).where(Doctor.hospital_id.is_(None)).values(hospital_id=hospital.id))
            db.execute(update(Resource).where(Resource.hospital_id.is_(None)).values(hospital_id=hospital.id))
            db.execute(update(User).where(User.hospital_id.is_(None), User.role.in_(STAFF_ROLES))
                       .values(hospital_id=hospital.id))
        db.commit()
    return {"added_columns": added, "backfilled": bool(orphans)}
