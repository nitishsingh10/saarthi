"""
SAARTHI Auth Pydantic Schemas.

Request/response validation models for authentication endpoints.
"""

from datetime import datetime
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Login request body."""
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"
    user: "UserResponse"


class UserResponse(BaseModel):
    """Public user information (no password hash)."""
    id: str
    username: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserCreate(BaseModel):
    """Admin-only user creation request."""
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=6)
    role: str = Field(default="USER", pattern="^(ADMIN|USER)$")


class StatusMessage(BaseModel):
    """Generic status response."""
    message: str
    success: bool = True
