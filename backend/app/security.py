import base64
import hashlib
import hmac
import json
import os
import secrets
import time


SECRET_KEY = os.getenv("APP_SECRET_KEY", "dev-only-change-this-secret-before-production")
DEVICE_MASTER_KEY = os.getenv("DEVICE_MASTER_KEY", "dev-only-device-master-key-change-before-production")
TOKEN_TTL_SECONDS = int(os.getenv("ACCESS_TOKEN_TTL_SECONDS", "28800"))


def _encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 390_000)
    return f"pbkdf2_sha256$390000${_encode(salt)}${_encode(digest)}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt, expected = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), _decode(salt), int(rounds))
        return hmac.compare_digest(_encode(digest), expected)
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: int, organization_id: int) -> str:
    payload = {"sub": user_id, "org": organization_id, "exp": int(time.time()) + TOKEN_TTL_SECONDS}
    body = _encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = _encode(hmac.new(SECRET_KEY.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{signature}"


def decode_access_token(token: str) -> dict | None:
    try:
        body, signature = token.split(".", 1)
        expected = _encode(hmac.new(SECRET_KEY.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            return None
        payload = json.loads(_decode(body))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except (ValueError, TypeError, json.JSONDecodeError):
        return None


def invitation_token() -> str:
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def derive_device_key(hardware_id: str, key_version: int) -> str:
    material = f"specagro-device:{hardware_id}:v{key_version}".encode("utf-8")
    return hmac.new(DEVICE_MASTER_KEY.encode("utf-8"), material, hashlib.sha256).hexdigest()


def device_key_fingerprint(device_key: str) -> str:
    return hashlib.sha256(device_key.encode("ascii")).hexdigest()


def decode_device_body(body: str) -> bytes:
    return _decode(body)


def verify_device_signature(body: str, signature: str, device_key: str) -> bool:
    expected = hmac.new(device_key.encode("ascii"), body.encode("ascii"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature.lower(), expected)
