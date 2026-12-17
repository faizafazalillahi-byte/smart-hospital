"""Adds the Daska hospitals to the database for the demo (from data/daska_hospitals.json).

Check each entry in the JSON file first. Entries with include: false are not added.
How to run (in the backend folder, venv active):   python import_hospitals.py
Running it again does not create duplicate hospitals.
"""
import json
from pathlib import Path

from app.database import SessionLocal, engine
from app.migrate import ensure_schema
from app.services.hospital_import import import_entries

ensure_schema(engine)
entries = json.loads((Path(__file__).parent / "data" / "daska_hospitals.json").read_text(encoding="utf-8"))
db = SessionLocal()
try:
    result = import_entries(db, entries)
finally:
    db.close()
print("Naye hospitals:", ", ".join(result["created"]) or "-")
print("Already existing:", ", ".join(result["existing"]) or "-")
print("Skip (include: false):", ", ".join(result["skipped"]) or "-")
if result["created"]:
    print("Demo logins: admin.<hospital>@demo.local / admin123, reception.<hospital>@demo.local / reception123,")
    print("             doctor.<hospital>@demo.local / doctor123  (<hospital> = the name slug, see the notes in the JSON)")
