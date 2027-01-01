import pytest

from app import create_app
from app.config import DEV_SECRET_KEY, resolve_secret_key
from app.extensions import db
from app.routes.contact import recent_submissions
from app.services.rate_limit import recent_login_attempts
from werkzeug.security import generate_password_hash


class TestConfig:
    TESTING = True
    SECRET_KEY = "test-secret-key-for-security-cases"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    FRONTEND_ORIGINS = ["http://localhost:5173"]
    CONTACT_RATE_LIMIT_SECONDS = 60
    LOGIN_RATE_LIMIT_SECONDS = 60
    LOGIN_RATE_LIMIT_ATTEMPTS = 5
    ADMIN_USERNAME = "admin"
    ADMIN_PASSWORD_HASH = generate_password_hash("secret-password")
    ADMIN_TOKEN_MAX_AGE_SECONDS = 43200
    MAX_RESUME_BYTES = 1024
    MAX_IMAGE_BYTES = 1024
    STORAGE_BACKEND = "local"
    UPLOAD_FOLDER = "/tmp/portfolio-test-uploads"
    SMTP_HOST = ""
    SMTP_PORT = 587
    SMTP_USERNAME = ""
    SMTP_PASSWORD = ""
    SMTP_USE_TLS = True
    CONTACT_NOTIFICATION_TO = ""
    CONTACT_NOTIFICATION_FROM = ""


def make_client():
    recent_submissions.clear()
    recent_login_attempts.clear()
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
    return app.test_client()


def test_development_keeps_fallback_secret_when_unset():
    assert resolve_secret_key("", production=False) == DEV_SECRET_KEY
    assert resolve_secret_key("local-dev-secret", production=False) == "local-dev-secret"


def test_production_refuses_missing_fallback_and_weak_secrets():
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        resolve_secret_key("", production=True)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        resolve_secret_key(DEV_SECRET_KEY, production=True)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        resolve_secret_key("too-short", production=True)
    strong = "a" * 32
    assert resolve_secret_key(strong, production=True) == strong


def test_security_headers_are_set_on_api_responses():
    client = make_client()
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in response.headers["Permissions-Policy"]


def test_contact_rejects_oversized_fields():
    client = make_client()
    response = client.post(
        "/api/contact",
        json={
            "name": "R" * 121,
            "email": "recruiter@example.com",
            "inquiryType": "Job Opportunity",
            "message": "I would like to discuss a full-stack engineering opportunity.",
        },
    )
    assert response.status_code == 400
    assert "too long" in response.get_json()["error"].lower()


def test_admin_login_is_rate_limited():
    client = make_client()
    for _ in range(5):
        response = client.post("/api/admin/login", json={"username": "admin", "password": "wrong"})
        assert response.status_code == 401
    blocked = client.post("/api/admin/login", json={"username": "admin", "password": "wrong"})
    assert blocked.status_code == 429


def test_admin_project_urls_reject_javascript_scheme():
    client = make_client()
    login = client.post("/api/admin/login", json={"username": "admin", "password": "secret-password"})
    headers = {"Authorization": f"Bearer {login.get_json()['token']}"}
    response = client.post(
        "/api/admin/projects",
        headers=headers,
        json={
            "title": "Unsafe Link",
            "shortDescription": "Should reject a javascript URL.",
            "githubUrl": "javascript:alert(1)",
        },
    )
    assert response.status_code == 400
    assert "http(s)" in response.get_json()["error"]
