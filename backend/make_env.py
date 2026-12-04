"""backend/.env banata hai (agar pehle se na ho): .env.example copy karke SECRET_KEY khud random bana deta hai.

Chalane ka tareeqa (backend folder me):   python make_env.py
"""
import secrets
from pathlib import Path

here = Path(__file__).parent
env, example = here / ".env", here / ".env.example"

if env.exists():
    print(".env pehle se maujood hai, kuch nahi badla.")
    raise SystemExit

text = example.read_text(encoding="utf-8").replace(
    "yahan-lamba-random-text-likhein-kam-az-kam-32-harf", secrets.token_hex(32))
env.write_text(text, encoding="utf-8")
print(".env ban gayi (SECRET_KEY khud random bana di gayi).")
print("ZAROORI: backend/.env kholein aur YOUR_PASSWORD ki jagah apna PostgreSQL password likhein.")
