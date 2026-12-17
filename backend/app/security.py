import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY was not found in the .env file. Add SECRET_KEY=... to backend/.env.")

ALGORITHM = "HS256"
# More bcrypt "rounds" means a stronger (and slower) hash. 12 on a real server; lowered only in tests.
BCRYPT_ROUNDS = int(os.getenv("BCRYPT_ROUNDS", "12"))
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))


def hash_password(password: str) -> str:
    """Hashes the password with bcrypt (the real password is never saved)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Checks the password against the saved hash at login."""
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(user_id: int, role: str) -> str:
    """Creates a JWT token containing the user id, role and expiry."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": str(user_id), "role": role, "exp": expire}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Verifies the token. A wrong or expired token raises jwt.PyJWTError."""
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
