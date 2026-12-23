import base64
import json
import time
import unittest
from uuid import uuid4

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from kalkulisto_br.pilot_code import verify_code


def b64(value):
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


class PilotCodeTests(unittest.TestCase):
    def setUp(self):
        self.private = Ed25519PrivateKey.generate()
        public = self.private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        self.public = b64(public)
        self.office = str(uuid4())
        self.payer = str(uuid4())
        self.claims = {
            "v": 1,
            "id": str(uuid4()),
            "office_id": self.office,
            "payer_id": self.payer,
            "grant_type": "credit",
            "amount": 2500,
            "purpose": "general",
            "general_use": True,
            "funding_reference": "receipt-1",
            "issued_at": int(time.time()),
            "expires_at": int(time.time()) + 600,
        }
        self.code = self.sign(self.claims)

    def sign(self, claims):
        raw = json.dumps(claims, sort_keys=True, separators=(",", ":")).encode()
        return "KPC1." + b64(raw) + "." + b64(self.private.sign(raw))

    def test_accepts_scoped_karitas_code(self):
        result = verify_code(
            self.code, self.public, office_id=self.office, payer_id=self.payer
        )
        self.assertEqual(result["id"], self.claims["id"])
        self.assertEqual(result["amount"], 2500)

    def test_rejects_scope_tampering_expiry_and_forged_signature(self):
        self.assertRaises(
            ValueError,
            verify_code,
            self.code,
            self.public,
            office_id=str(uuid4()),
            payer_id=self.payer,
        )
        expired = {**self.claims, "expires_at": int(time.time()) - 1}
        self.assertRaises(
            ValueError,
            verify_code,
            self.sign(expired),
            self.public,
            office_id=self.office,
            payer_id=self.payer,
        )
        self.assertRaises(
            ValueError,
            verify_code,
            "KPC1." + b64(json.dumps(
                {**self.claims, "amount": self.claims["amount"] + 1},
                sort_keys=True, separators=(",", ":"),
            ).encode()) + "." + self.code.split(".")[2],
            self.public,
            office_id=self.office,
            payer_id=self.payer,
        )


if __name__ == "__main__":
    unittest.main()
