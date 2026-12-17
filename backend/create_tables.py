from app.database import engine
from app import models  # zaroori: isse tables register hoti hain
from app.migrate import ensure_schema

result = ensure_schema(engine)          # tables banata hai, purane database me nayi columns jorta hai
print("Tables create ho gayi!")
if result["added_columns"]:
    print("Purane database me nayi columns jorin:", ", ".join(result["added_columns"]))
if result["backfilled"]:
    print("Purane data ko default hospital se jora gaya.")
