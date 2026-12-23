"""Verify one-use grant codes issued by Karitas."""

import base64
import json
import time
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def _decode(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _encode(value):
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def verify_code(code, public_key, *, office_id, payer_id=None, now=None):
    try:
        prefix, payload, signature = code.strip().split(".")
        if prefix != "KPC1":
            raise ValueError
        raw = _decode(payload)
        signature_bytes = _decode(signature)
        public_bytes = _decode(public_key)
        if _encode(raw) != payload or _encode(signature_bytes) != signature or _encode(public_bytes) != public_key:
            raise ValueError
        Ed25519PublicKey.from_public_bytes(public_bytes).verify(signature_bytes, raw)
        claims = json.loads(raw)
        if json.dumps(claims, sort_keys=True, separators=(",", ":")).encode() != raw:
            raise ValueError
        UUID(claims["id"])
        UUID(claims["office_id"])
        if claims.get("payer_id") is not None:
            UUID(claims["payer_id"])
        if claims["v"] != 1 or claims["office_id"] != office_id or claims.get("payer_id") != payer_id:
            raise ValueError
        if claims["grant_type"] not in ("credit", "quota"):
            raise ValueError
        if claims["purpose"] not in ("general", "test", "courtesy"):
            raise ValueError
        if claims.get("general_use") is not (claims["purpose"] == "general"):
            raise ValueError
        if type(claims["amount"]) is not int or claims["amount"] <= 0:
            raise ValueError
        if claims["expires_at"] <= (int(time.time()) if now is None else now):
            raise ValueError
        if claims["grant_type"] == "credit" and claims["purpose"] == "general" and not claims.get("funding_reference"):
            raise ValueError
        return claims
    except (InvalidSignature, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        raise ValueError("pilot_code_invalid") from exc
