"""
Unit tests for SAARTHI Auth Service.

Tests password hashing, JWT creation/validation, and user management.
"""

import time

import pytest

from backend.auth.service import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
    authenticate_user,
    create_user,
    get_user_by_id,
)


class TestPasswordHashing:
    """Test bcrypt password hashing."""

    def test_hash_password_returns_hash(self):
        hashed = hash_password("my-secret-password")
        assert hashed is not None
        assert hashed != "my-secret-password"
        assert hashed.startswith("$2b$")  # bcrypt prefix

    def test_verify_correct_password(self):
        hashed = hash_password("my-secret-password")
        assert verify_password("my-secret-password", hashed) is True

    def test_verify_wrong_password(self):
        hashed = hash_password("my-secret-password")
        assert verify_password("wrong-password", hashed) is False

    def test_different_passwords_produce_different_hashes(self):
        hash1 = hash_password("password1")
        hash2 = hash_password("password2")
        assert hash1 != hash2

    def test_same_password_produces_different_hashes(self):
        """bcrypt uses a random salt, so same input produces different hashes."""
        hash1 = hash_password("same-password")
        hash2 = hash_password("same-password")
        assert hash1 != hash2
        # But both should verify
        assert verify_password("same-password", hash1)
        assert verify_password("same-password", hash2)


class TestJWT:
    """Test JWT token creation and validation."""

    def test_create_and_decode_token(self):
        token = create_access_token("user-123", "ADMIN")
        payload = decode_access_token(token)

        assert payload is not None
        assert payload["sub"] == "user-123"
        assert payload["role"] == "ADMIN"
        assert "exp" in payload
        assert "iat" in payload

    def test_decode_invalid_token(self):
        payload = decode_access_token("not-a-real-token")
        assert payload is None

    def test_decode_tampered_token(self):
        token = create_access_token("user-123", "USER")
        # Tamper with the token
        tampered = token[:-5] + "XXXXX"
        payload = decode_access_token(tampered)
        assert payload is None

    def test_token_contains_role(self):
        token = create_access_token("user-456", "USER")
        payload = decode_access_token(token)
        assert payload["role"] == "USER"


class TestUserManagement:
    """Test user creation and authentication."""

    def test_create_user(self, test_db):
        user = create_user(test_db, "newuser", "password123", "USER")
        assert user.username == "newuser"
        assert user.role == "USER"
        assert user.is_active is True
        assert user.password_hash != "password123"  # Hashed

    def test_create_duplicate_user_raises(self, test_db):
        create_user(test_db, "duplicate", "password123")
        with pytest.raises(ValueError, match="already exists"):
            create_user(test_db, "duplicate", "password456")

    def test_authenticate_user_success(self, test_db):
        create_user(test_db, "authuser", "correct-password")
        user = authenticate_user(test_db, "authuser", "correct-password")
        assert user is not None
        assert user.username == "authuser"

    def test_authenticate_user_wrong_password(self, test_db):
        create_user(test_db, "authuser2", "correct-password")
        user = authenticate_user(test_db, "authuser2", "wrong-password")
        assert user is None

    def test_authenticate_nonexistent_user(self, test_db):
        user = authenticate_user(test_db, "nobody", "password")
        assert user is None

    def test_authenticate_inactive_user(self, test_db):
        user = create_user(test_db, "inactive", "password")
        user.is_active = False
        test_db.commit()
        result = authenticate_user(test_db, "inactive", "password")
        assert result is None

    def test_get_user_by_id(self, test_db):
        created = create_user(test_db, "findme", "password")
        found = get_user_by_id(test_db, created.id)
        assert found is not None
        assert found.username == "findme"

    def test_get_user_by_id_not_found(self, test_db):
        found = get_user_by_id(test_db, "nonexistent-id")
        assert found is None
