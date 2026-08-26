"""
Integration tests for SAARTHI Health endpoints.
"""

from tests.conftest import auth_header


class TestHealthEndpoint:
    """Test the public health check endpoint."""

    def test_health_returns_200(self, client):
        response = client.get("/api/health")
        assert response.status_code == 200

    def test_health_response_structure(self, client):
        response = client.get("/api/health")
        data = response.json()

        assert "status" in data
        assert "version" in data
        assert "server_time" in data
        assert "database" in data
        assert "external_api_enabled" in data
        assert "components" in data

    def test_health_shows_healthy(self, client):
        response = client.get("/api/health")
        data = response.json()
        assert data["status"] == "healthy"
        assert data["database"] == "connected"

    def test_health_external_api_disabled(self, client):
        response = client.get("/api/health")
        data = response.json()
        assert data["external_api_enabled"] is False

    def test_health_components_present(self, client):
        response = client.get("/api/health")
        data = response.json()
        components = data["components"]

        assert "auth" in components
        assert "database" in components
        assert "models" in components
        assert "knowledge" in components
        assert components["auth"] == "operational"
        assert components["models"] == "not_configured"

    def test_health_no_auth_required(self, client):
        """Health endpoint must be accessible without authentication."""
        response = client.get("/api/health")
        assert response.status_code == 200


class TestStatusEndpoint:
    """Test the admin-only status endpoint."""

    def test_status_requires_auth(self, client):
        response = client.get("/api/status")
        assert response.status_code == 401

    def test_status_requires_admin(self, client, user_token):
        response = client.get("/api/status", headers=auth_header(user_token))
        assert response.status_code == 403

    def test_status_accessible_by_admin(self, client, admin_token):
        response = client.get("/api/status", headers=auth_header(admin_token))
        assert response.status_code == 200

    def test_status_response_structure(self, client, admin_token):
        response = client.get("/api/status", headers=auth_header(admin_token))
        data = response.json()

        assert "environment" in data
        assert "platform" in data
        assert "python_version" in data
        assert "user_count" in data
        assert data["user_count"] >= 1  # At least the admin
