import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets
from typing import Any, Dict, Optional

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using Argon2."""
    return password_hash.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against its stored hash."""
    return password_hash.verify(plain_password, hashed_password)


def create_access_token(
    subject: str,
    role: str,
    extra_claims: Optional[Dict[str, Any]] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a signed JWT access token."""
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role,
        "iat": now,
        "exp": expire,
        "type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and validate a signed JWT access token."""
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])


def normalize_aadhaar_digits(raw: str) -> str:
    """Strip spaces/hyphens and validate exact 12 numeric digits for optional Aadhaar."""
    cleaned = re.sub(r"[\s\-]", "", raw.strip())
    if not cleaned.isdigit() or len(cleaned) != 12:
        raise ValueError("Aadhaar number must contain exactly 12 numeric digits.")
    return cleaned


def mask_aadhaar_last4(last4: Optional[str]) -> Optional[str]:
    """Return masked display string such as 'XXXX XXXX 1234'."""
    if not last4 or len(last4) != 4 or not last4.isdigit():
        return None
    return f"XXXX XXXX {last4}"


def _derive_aadhaar_keys() -> tuple[bytes, bytes]:
    master = (settings.AADHAAR_ENCRYPTION_KEY or settings.SECRET_KEY).encode("utf-8")
    enc_key = hashlib.pbkdf2_hmac("sha256", master, b"king-elite-aadhaar-enc-v1", 10000, dklen=32)
    mac_key = hashlib.pbkdf2_hmac("sha256", master, b"king-elite-aadhaar-mac-v1", 10000, dklen=32)
    return enc_key, mac_key


def encrypt_aadhaar(digits: str) -> str:
    """Encrypt 12-digit Aadhaar using random nonce + HMAC-SHA256 stream + Encrypt-then-MAC."""
    normalized = normalize_aadhaar_digits(digits)
    enc_key, mac_key = _derive_aadhaar_keys()
    nonce = secrets.token_bytes(16)
    keystream = hmac.new(enc_key, nonce, hashlib.sha256).digest()
    pt = normalized.encode("utf-8")
    ct = bytes(b ^ keystream[i] for i, b in enumerate(pt))
    tag = hmac.new(mac_key, b"v1" + nonce + ct, hashlib.sha256).digest()
    return "v1:" + base64.urlsafe_b64encode(nonce + ct + tag).decode("ascii")


def decrypt_aadhaar(token: str) -> str:
    """Authenticate and decrypt stored Aadhaar ciphertext."""
    if not token.startswith("v1:"):
        raise ValueError("Unsupported Aadhaar ciphertext version.")
    raw = base64.urlsafe_b64decode(token[3:].encode("ascii"))
    if len(raw) < 16 + 12 + 32:
        raise ValueError("Malformed Aadhaar ciphertext.")
    nonce = raw[:16]
    tag = raw[-32:]
    ct = raw[16:-32]
    enc_key, mac_key = _derive_aadhaar_keys()
    expected_tag = hmac.new(mac_key, b"v1" + nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Aadhaar ciphertext integrity check failed.")
    keystream = hmac.new(enc_key, nonce, hashlib.sha256).digest()
    pt = bytes(b ^ keystream[i] for i, b in enumerate(ct))
    return pt.decode("utf-8")
