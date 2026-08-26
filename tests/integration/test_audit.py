"""
Integration tests for SAARTHI Audit Logging.

Verifies that audit records are created for significant events.
"""

from tests.conftest import auth_header


class TestAuditLogging:
    """Test that audit events are recorded."""

    def test_login_creates_audit_record(self, client, admin_user, admin_token):
        """Successful login should create an audit record."""
        # The admin_token fixture already performed a login.
        # Now check the audit log.
        response = client.get("/api/audit", headers=auth_header(admin_token))
        assert response.status_code == 200
        data = response.json()

        assert data["total"] >= 1
        actions = [item["action"] for item in data["items"]]
        assert "USER_LOGIN" in actions

    def test_failed_login_creates_audit_record(self, client, admin_user, admin_token):
        """Failed login should create an audit record."""
        # Attempt a bad login
        client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "wrong"},
        )

        # Check audit log
        response = client.get("/api/audit", headers=auth_header(admin_token))
        data = response.json()

        failed_entries = [
            item for item in data["items"]
            if item["action"] == "USER_LOGIN_FAILED"
        ]
        assert len(failed_entries) >= 1
        assert failed_entries[0]["success"] is False

    def test_audit_log_requires_admin(self, client, user_token, admin_user):
        """Only admins can view the audit log."""
        response = client.get("/api/audit", headers=auth_header(user_token))
        assert response.status_code == 403

    def test_task_creation_creates_audit_record(self, client, admin_token):
        """Creating a task should produce an audit record."""
        # Create a task
        client.post(
            "/api/tasks",
            json={"title": "Audit test task"},
            headers=auth_header(admin_token),
        )

        # Check audit log
        response = client.get("/api/audit", headers=auth_header(admin_token))
        data = response.json()

        task_events = [
            item for item in data["items"]
            if item["action"] == "TASK_CREATED"
        ]
        assert len(task_events) >= 1

    def test_audit_entry_has_metadata(self, client, admin_user, admin_token):
        """Audit entries should contain proper metadata."""
        response = client.get("/api/audit", headers=auth_header(admin_token))
        data = response.json()

        if data["total"] > 0:
            entry = data["items"][0]
            assert "id" in entry
            assert "timestamp" in entry
            assert "action" in entry
            assert "resource_type" in entry
            assert "success" in entry
