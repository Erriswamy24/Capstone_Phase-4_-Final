import os
from pathlib import Path
import secrets

from dotenv import load_dotenv

load_dotenv()


def signing_secret() -> str:
    configured = os.environ.get("JWT_SECRET_KEY")
    if configured:
        if len(configured) < 32:
            raise ValueError("JWT_SECRET_KEY must contain at least 32 characters.")
        return configured
    path = Path(".jwt_secret")
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        key = path.read_text(encoding="utf-8").strip()
    else:
        key = secrets.token_urlsafe(48)
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            file.write(key)
    if len(key) < 32:
        raise ValueError("Local JWT signing key is invalid.")
    return key


JWT_SECRET_KEY = signing_secret()
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 30
CORS_ORIGINS = [
    "http://localhost:5173", "http://127.0.0.1:5173",
    "http://localhost:5179", "http://127.0.0.1:5179",
]
