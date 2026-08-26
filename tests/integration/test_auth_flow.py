"""
Integration tests for SAARTHI Authentication Flow.

Tests the complete auth lifecycle:
- Login with valid/invalid credentials
- Token-based access to protected endpoints
- Current user info retrieval
- Role-based access control
- User creation (admin only)
"""

from tests.conftest import auth_header


class TestLogin:
    """Test login endpoint."""

    def test_login_success(self, client, admin_user):
        response = client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "admin-password"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["username"] == "admin"
        assert data["user"]["role"] == "ADMIN"

    def test_login_wrong_password(self, client, admin_user):
        response = client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "wrong"},
        )
        assert response.status_code == 401
        assert "access_token" not in response.json()

    def test_login_nonexistent_user(self, client):
        response = client.post(
            "/api/auth/login",
            json={"username": "nobody", "password": "password"},
        )
        assert response.status_code == 401

    def test_login_empty_username(self, client):
        response = client.post(
            "/api/auth/login",
            json={"username": "", "password": "password"},
        )
        assert response.status_code == 422  # Validation error

    def test_login_returns_user_info(self, client, regular_user):
        response = client.post(
            "/api/auth/login",
            json={"username": "testuser", "password": "test-password"},
        )
        data = response.json()
        assert data["user"]["id"] is not None
        assert data["user"]["username"] == "testuser"
        assert data["user"]["role"] == "USER"
        assert data["user"]["is_active"] is True


class TestRegistration:
    """Test public registration endpoint."""

    def test_register_success(self, client):
        response = client.post(
            "/api/auth/register",
            json={"username": "new_public_user", "password": "secure_password"},
        )
        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["username"] == "new_public_user"
        assert data["user"]["role"] == "USER"

    def test_register_duplicate_username(self, client, regular_user):
        # regular_user fixture creates "testuser"
        response = client.post(
            "/api/auth/register",
            json={"username": "testuser", "password": "another_password"},
        )
        assert response.status_code == 409


class TestProtectedEndpoints:
    """Test that protected endpoints require authentication."""

    def test_no_token_returns_401(self, client):
        response = client.get("/api/auth/me")
        assert response.status_code == 401

    def test_invalid_token_returns_401(self, client):
        response = client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer fake-token-here"},
        )
        assert response.status_code == 401

    def test_valid_token_accepted(self, client, admin_token):
        response = client.get(
            "/api/auth/me",
            headers=auth_header(admin_token),
        )
        assert response.status_code == 200

    def test_tasks_require_auth(self, client):
        response = client.get("/api/tasks")
        assert response.status_code == 401

    def test_tasks_accessible_with_token(self, client, user_token):
        response = client.get(
            "/api/tasks",
            headers=auth_header(user_token),
        )
        assert response.status_code == 200


class TestCurrentUser:
    """Test /auth/me endpoint."""

    def test_me_returns_admin_info(self, client, admin_token):
        response = client.get("/api/auth/me", headers=auth_header(admin_token))
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "admin"
        assert data["role"] == "ADMIN"
        assert "password_hash" not in data  # Must not expose hash

    def test_me_returns_user_info(self, client, user_token):
        response = client.get("/api/auth/me", headers=auth_header(user_token))
        data = response.json()
        assert data["username"] == "testuser"
        assert data["role"] == "USER"


class TestRoleBasedAccess:
    """Test role-based authorization."""

    def test_admin_can_access_status(self, client, admin_token):
        response = client.get("/api/status", headers=auth_header(admin_token))
        assert response.status_code == 200

    def test_user_cannot_access_status(self, client, user_token):
        response = client.get("/api/status", headers=auth_header(user_token))
        assert response.status_code == 403

    def test_admin_can_create_user(self, client, admin_token):
        response = client.post(
            "/api/auth/users",
            json={"username": "newguy", "password": "newpassword", "role": "USER"},
            headers=auth_header(admin_token),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["username"] == "newguy"
        assert data["role"] == "USER"

    def test_user_cannot_create_user(self, client, user_token):
        response = client.post(
            "/api/auth/users",
            json={"username": "sneaky", "password": "password", "role": "USER"},
            headers=auth_header(user_token),
        )
        assert response.status_code == 403

    def test_duplicate_user_creation_returns_409(self, client, admin_token):
        # Create first
        client.post(
            "/api/auth/users",
            json={"username": "dupe", "password": "password", "role": "USER"},
            headers=auth_header(admin_token),
        )
        # Try duplicate
        response = client.post(
            "/api/auth/users",
            json={"username": "dupe", "password": "password2", "role": "USER"},
            headers=auth_header(admin_token),
        )
        assert response.status_code == 409


class TestLogout:
    """Test logout endpoint."""

    def test_logout_success(self, client, admin_token):
        response = client.post(
            "/api/auth/logout",
            headers=auth_header(admin_token),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    def test_logout_requires_auth(self, client):
        response = client.post("/api/auth/logout")
        assert response.status_code == 401
