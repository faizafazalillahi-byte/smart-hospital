"""Daska ke hospitals demo ke liye database me daalta hai (data/daska_hospitals.json se).

Pehle JSON file me har entry check karein. include: false wali entries nahi daali jayengi.
Chalane ka tareeqa (backend folder me, venv active):   python import_hospitals.py
Dobara chalane se hospital duplicate nahi banta.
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
print("Pehle se maujood:", ", ".join(result["existing"]) or "-")
print("Skip (include: false):", ", ".join(result["skipped"]) or "-")
if result["created"]:
    print("Demo logins: admin.<hospital>@demo.local / admin123, reception.<hospital>@demo.local / reception123,")
    print("             doctor.<hospital>@demo.local / doctor123  (<hospital> = naam ka slug, JSON ke notes dekhein)")
