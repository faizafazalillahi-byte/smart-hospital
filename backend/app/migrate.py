"""Purane database ko naye schema par laata hai (bina data mitaye).

SQLAlchemy ka create_all sirf NAYI tables banata hai, purani tables me nayi column nahi jorta.
Is liye jo columns baad me jore gaye unhein yahan se "ALTER TABLE ... ADD COLUMN" se jora jata hai.
Server shuru hone par aur create_tables.py me ye chalta hai, aur dobara chalane se kuch nahi bigarta.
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
    """Missing tables/columns banata hai aur purane data ko ek default hospital se jorta hai."""
    Base.metadata.create_all(bind=engine)          # nayi tables (jaise hospitals)
    added = []
    with engine.begin() as conn:
        inspector = inspect(conn)
        tables = set(inspector.get_table_names())
        for table, column, ddl in ADDED_COLUMNS:
            if table in tables and column not in {c["name"] for c in inspector.get_columns(table)}:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
                added.append(f"{table}.{column}")

    # Purane data (bina hospital wale doctors, rooms, staff) ko ek default hospital de dein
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
