"""
SAARTHI Auth Service.

Business logic for password hashing, JWT token management,
and user authentication. Separated from HTTP concerns.
"""

import logging
from datetime import datetime, timedelta, timezone

import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from backend.auth.models import User
from backend.config import get_settings

logger = logging.getLogger("saarthi.auth")

# Password hashing context using bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a plain-text password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(user_id: str, role: str) -> str:
    """
    Create a signed JWT access token.

    Payload contains:
        sub: user ID
        role: user role
        exp: expiration timestamp
        iat: issued-at timestamp
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.access_token_expire_minutes)

    payload = {
        "sub": user_id,
        "role": role,
        "exp": expire,
        "iat": now,
    }

    token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    return token


def decode_access_token(token: str) -> dict | None:
    """
    Decode and validate a JWT access token.

    Returns the payload dict if valid, None if invalid/expired.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("Token expired")
        return None
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token: {e}")
        return None


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    """
    Authenticate a user by username and password.

    Returns the User object if credentials are valid, None otherwise.
    """
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        logger.info(f"Authentication failed: user '{username}' not found")
        return None
    if not user.is_active:
        logger.info(f"Authentication failed: user '{username}' is deactivated")
        return None
    if not verify_password(password, user.password_hash):
        logger.info(f"Authentication failed: wrong password for '{username}'")
        return None

    logger.info(f"User '{username}' authenticated successfully")
    return user


def create_user(db: Session, username: str, password: str, role: str = "USER") -> User:
    """
    Create a new user with hashed password.

    Raises ValueError if username already exists.
    """
    existing = db.query(User).filter(User.username == username).first()
    if existing:
        raise ValueError(f"Username '{username}' already exists")

    user = User(
        username=username,
        password_hash=hash_password(password),
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    logger.info(f"Created user '{username}' with role '{role}'")
    return user


def get_user_by_id(db: Session, user_id: str) -> User | None:
    """Fetch a user by their ID."""
    return db.query(User).filter(User.id == user_id).first()
