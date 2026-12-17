from app.database import engine
from app import models  # required: this registers the tables
from app.migrate import ensure_schema

result = ensure_schema(engine)          # creates tables and adds new columns to an old database
print("Tables create ho gayi!")
if result["added_columns"]:
    print("Purane database me nayi columns jorin:", ", ".join(result["added_columns"]))
if result["backfilled"]:
    print("Old data was linked to the default hospital.")
