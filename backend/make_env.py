"""Creates backend/.env (if it does not exist) by copying .env.example and generating a random SECRET_KEY.

How to run (in the backend folder):   python make_env.py
"""
import secrets
from pathlib import Path

here = Path(__file__).parent
env, example = here / ".env", here / ".env.example"

if env.exists():
    print(".env already exists, nothing was changed.")
    raise SystemExit

text = example.read_text(encoding="utf-8").replace(
    "put-a-long-random-text-here-at-least-32-characters", secrets.token_hex(32))
env.write_text(text, encoding="utf-8")
print(".env created (SECRET_KEY generated randomly).")
print("IMPORTANT: open backend/.env and replace YOUR_PASSWORD with your PostgreSQL password.")
