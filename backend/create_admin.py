"""Creates the first admin account (run only once)."""
from getpass import getpass
from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from app.security import hash_password

name = input("Admin name: ").strip()
email = input("Admin email: ").strip().lower()
password = getpass("Password (kam az kam 6 characters): ")

if len(name) < 2 or len(password) < 6 or len(password) > 64:
    raise SystemExit("Name must be at least 2 characters, and the password 6 to 64 characters.")

db = SessionLocal()
if db.scalar(select(User).where(User.email == email)):
    raise SystemExit("This email is already registered.")

db.add(User(name=name, email=email, password_hash=hash_password(password), role="admin"))
db.commit()
print("Admin account ban gaya!")
