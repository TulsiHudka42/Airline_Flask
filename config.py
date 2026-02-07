import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")
DATABASE = BASE_DIR / "instance" / "airline.db"
