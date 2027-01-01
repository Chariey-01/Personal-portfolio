import re
from urllib.parse import urlparse

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
INQUIRY_TYPES = {
    "Job Opportunity",
    "Freelance / Project Proposal",
    "Collaboration",
    "Internship Opportunity",
    "Technical Discussion",
    "Mentorship / Networking",
    "Other",
}

MAX_CONTACT_NAME = 120
MAX_CONTACT_EMAIL = 255
MAX_CONTACT_MESSAGE = 5000


def validate_contact_payload(payload):
    name = str(payload.get("name", "")).strip()
    email = str(payload.get("email", "")).strip()
    inquiry_type = str(payload.get("inquiryType", "Other")).strip() or "Other"
    message = str(payload.get("message", "")).strip()

    if len(name) < 2:
        return None, "Name must be at least 2 characters."
    if len(name) > MAX_CONTACT_NAME:
        return None, "Name is too long."
    if not EMAIL_PATTERN.match(email):
        return None, "Email address is invalid."
    if len(email) > MAX_CONTACT_EMAIL:
        return None, "Email address is too long."
    if len(message) < 20:
        return None, "Message must be at least 20 characters."
    if len(message) > MAX_CONTACT_MESSAGE:
        return None, "Message is too long."
    if inquiry_type not in INQUIRY_TYPES:
        return None, "Inquiry type is invalid."

    return {"name": name, "email": email, "inquiry_type": inquiry_type, "message": message}, None


def is_safe_public_url(value: str | None) -> bool:
    """Allow site-relative paths and http(s) URLs. Reject javascript: and data: values."""
    if value is None:
        return True
    text = str(value).strip()
    if not text:
        return True
    if text.startswith("/") and not text.startswith("//"):
        return "\\" not in text and ".." not in text.split("/")
    parsed = urlparse(text)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def require_safe_url(value, field_name: str) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if not is_safe_public_url(text):
        raise ValueError(f"{field_name} must be a site path or an http(s) URL.")
    return text
