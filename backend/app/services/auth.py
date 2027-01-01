import hmac
from functools import wraps

from flask import current_app, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="portfolio-admin")


def create_admin_token(username: str) -> str:
    return _serializer().dumps({"sub": username})


def _usernames_match(provided: str, expected: str) -> bool:
    provided_bytes = provided.encode("utf-8")
    expected_bytes = expected.encode("utf-8")
    if len(provided_bytes) != len(expected_bytes):
        hmac.compare_digest(expected_bytes, expected_bytes)
        return False
    return hmac.compare_digest(provided_bytes, expected_bytes)


def verify_admin_credentials(username: str, password: str) -> bool:
    expected_username = current_app.config["ADMIN_USERNAME"]
    password_hash = current_app.config["ADMIN_PASSWORD_HASH"]
    if not password_hash:
        return False
    username_ok = _usernames_match(username, expected_username)
    password_ok = check_password_hash(password_hash, password)
    return username_ok and password_ok


def require_admin(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        token = header.removeprefix("Bearer ").strip()
        if not token or token == header:
            return jsonify({"error": "Admin authentication required."}), 401

        try:
            payload = _serializer().loads(
                token,
                max_age=current_app.config["ADMIN_TOKEN_MAX_AGE_SECONDS"],
            )
        except SignatureExpired:
            return jsonify({"error": "Admin session expired."}), 401
        except BadSignature:
            return jsonify({"error": "Invalid admin session."}), 401

        if payload.get("sub") != current_app.config["ADMIN_USERNAME"]:
            return jsonify({"error": "Invalid admin session."}), 401

        return view(*args, **kwargs)

    return wrapper
