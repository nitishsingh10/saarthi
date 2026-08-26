"""
SAARTHI Authentication API Routes.

Endpoints for login, logout, user info, and user management.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend.auth.dependencies import get_current_user, require_role
from backend.auth.models import User
from backend.auth.schemas import (
    LoginRequest,
    TokenResponse,
    UserResponse,
    UserCreate,
    StatusMessage,
)
from backend.auth.service import authenticate_user, create_access_token, create_user
from backend.audit.service import log_event
from backend.database import get_db

logger = logging.getLogger("saarthi.auth")

router = APIRouter(prefix="/auth", tags=["authentication"])


def _get_client_ip(request: Request) -> str:
    """Extract client IP from request."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Authenticate a user and return a JWT access token.

    The token must be included in subsequent requests as:
        Authorization: Bearer <access_token>
    """
    client_ip = _get_client_ip(request)

    user = authenticate_user(db, body.username, body.password)
    if user is None:
        # Log failed attempt
        log_event(
            db,
            action="USER_LOGIN_FAILED",
            resource_type="auth",
            details={"username": body.username, "reason": "invalid_credentials"},
            ip_address=client_ip,
            success=False,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Create JWT
    access_token = create_access_token(user.id, user.role)

    # Log successful login
    log_event(
        db,
        action="USER_LOGIN",
        resource_type="auth",
        user_id=user.id,
        details={"username": user.username},
        ip_address=client_ip,
        success=True,
    )

    logger.info(f"TASK RECEIVED: User '{user.username}' logged in from {client_ip}")

    return TokenResponse(
        access_token=access_token,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout", response_model=StatusMessage)
async def logout(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """
    Log out the current user.

    With stateless JWT, the actual token invalidation happens client-side
    (removing the token from storage). This endpoint records the logout
    event in the audit log.
    """
    client_ip = _get_client_ip(request)

    log_event(
        db,
        action="USER_LOGOUT",
        resource_type="auth",
        user_id=current_user.id,
        details={"username": current_user.username},
        ip_address=client_ip,
        success=True,
    )

    return StatusMessage(message="Logged out successfully")


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Return the current authenticated user's information."""
    return UserResponse.model_validate(current_user)


@router.post("/users", response_model=UserResponse, status_code=201)
async def create_new_user(
    body: UserCreate,
    request: Request,
    current_user: Annotated[User, Depends(require_role("ADMIN"))],
    db: Session = Depends(get_db),
):
    """
    Create a new user (admin only).
    """
    client_ip = _get_client_ip(request)

    try:
        user = create_user(db, body.username, body.password, body.role)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        )

    log_event(
        db,
        action="USER_CREATED",
        resource_type="auth",
        user_id=current_user.id,
        resource_id=user.id,
        details={"new_username": user.username, "role": user.role},
        ip_address=client_ip,
        success=True,
    )

    return UserResponse.model_validate(user)


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(
    body: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Register a new user and automatically log them in.
    """
    client_ip = _get_client_ip(request)

    try:
        # Default to standard USER role
        user = create_user(db, body.username, body.password, "USER")
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        )

    log_event(
        db,
        action="USER_REGISTERED",
        resource_type="auth",
        user_id=user.id,
        resource_id=user.id,
        details={"username": user.username},
        ip_address=client_ip,
        success=True,
    )

    # Automatically log in the new user
    access_token = create_access_token(user.id, user.role)

    return TokenResponse(
        access_token=access_token,
        user=UserResponse.model_validate(user),
    )
