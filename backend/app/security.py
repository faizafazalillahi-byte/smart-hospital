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
# bcrypt jitna zyada "rounds", utna mazboot (aur slow) hash. Asli server par 12; sirf tests me kam kiya jata hai.
BCRYPT_ROUNDS = int(os.getenv("BCRYPT_ROUNDS", "12"))
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))


def hash_password(password: str) -> str:
    """Password ko bcrypt se hash karta hai (asli password kabhi save nahi hota)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Login ke waqt password ko saved hash se match karta hai."""
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(user_id: int, role: str) -> str:
    """JWT token banata hai jis me user id, role aur expiry hoti hai."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": str(user_id), "role": role, "exp": expire}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Token verify karta hai. Galat ya expired ho to jwt.PyJWTError aata hai."""
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
