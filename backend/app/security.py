import os
from datetime import datetime, timedelta, timezone

from jose import jwt
from passlib.context import CryptContext


password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60 * 8


def hash_password(password: str) -> str:
    return password_context.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_context.verify(password, hashed_password)


def create_access_token(subject: str, extra_claims: dict | None = None) -> str:
    issued_at = datetime.now(timezone.utc)
    expires_at = issued_at + timedelta(minutes=JWT_EXPIRE_MINUTES)
    payload = {"sub": subject, "exp": int(expires_at.timestamp()), "iat": int(issued_at.timestamp())}
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, os.getenv("JWT_SECRET", "change-me-in-production"), algorithm=JWT_ALGORITHM)
