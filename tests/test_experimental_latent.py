"""Strict validation tests for the opt-in latent artifact reference."""
import hashlib
import json
import struct
import unittest

from intranel import canonical_json_bytes, parse_message
from intranel.experimental_latent import parse_latent_reference, verify_latent_artifact


PRODUCER = "a" * 64
RECEIVER = "b" * 64
CASE = "case-01"


def payload_for(data, **changes):
    payload = {
        "kind": "LATENT_ARTIFACT_REF_V1",
        "sha256": hashlib.sha256(data).hexdigest(),
        "byte_length": len(data),
        "codec": "float32-le",
        "shape": [len(data) // 4],
        "producer_model_sha256": PRODUCER,
        "receiver_model_sha256": RECEIVER,
        "test_case_id": CASE,
    }
    payload.update(changes)
    return payload


class ExperimentalLatentTests(unittest.TestCase):
    def setUp(self):
        self.data = struct.pack("<4f", 1.25, -2.5, 0.0, 3.75)
        self.payload = payload_for(self.data, shape=[2, 2])
        self.ref = parse_latent_reference(self.payload)

    def check_artifact(self, data, *, receiver=RECEIVER, case=CASE, ref=None):
        return verify_latent_artifact(
            ref if ref is not None else self.ref, data,
            producer_model_sha256=PRODUCER, receiver_model_sha256=receiver,
            test_case_id=case,
        )

    def test_float32_little_endian_roundtrip(self):
        self.assertEqual(self.check_artifact(self.data), (1.25, -2.5, 0.0, 3.75))

    def test_frozen_intranel_payload_roundtrip(self):
        msg = parse_message({
            "protocol": "INTRANEL/1", "origin": "agent:producer",
            "actor": "agent:producer", "target": "agent:receiver",
            "reply_to": "agent:producer", "message_id": "latent-test-01",
            "conversation_id": "latent-tests", "performative": "QUERY",
            "effect_class": "READ_ONLY", "security_profile": "OPEN",
            "subject": "synthetic-fixture", "payload": self.payload,
        })
        decoded = parse_message(json.loads(canonical_json_bytes(msg)))
        ref = parse_latent_reference(decoded.payload)
        self.assertEqual(ref.shape, (2, 2))
        self.assertEqual(self.check_artifact(self.data, ref=ref), (1.25, -2.5, 0.0, 3.75))

    def test_missing_or_extra_fields_are_not_accepted(self):
        for field in self.payload:
            with self.subTest(missing=field):
                incomplete = dict(self.payload)
                del incomplete[field]
                with self.assertRaises(ValueError):
                    parse_latent_reference(incomplete)
        for extra in ("authority", "url", "inline_data"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                parse_latent_reference({**self.payload, extra: "not allowed"})

    def test_invalid_metadata_fails_closed(self):
        cases = (
            {"kind": "LATENT_ARTIFACT_REF_V2"},
            {"codec": "float32-be"},
            {"sha256": "a" * 63},
            {"sha256": "g" * 64},
            {"producer_model_sha256": "A" * 64},
            {"receiver_model_sha256": "b" * 63},
            {"byte_length": True},
            {"byte_length": 16.0},
            {"byte_length": 0},
            {"byte_length": 1_048_580, "shape": [262_145]},
            {"shape": []},
            {"shape": [1, 1, 1, 1, 4]},
            {"shape": [0, 4]},
            {"shape": [-1, 4]},
            {"shape": [True, 4]},
            {"shape": [2.0, 2]},
            {"shape": [3, 2]},
            {"test_case_id": ""},
            {"test_case_id": "bad\ncase"},
        )
        for changes in cases:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                parse_latent_reference({**self.payload, **changes})

    def test_exact_size_cap_is_permitted(self):
        parse_latent_reference({
            **self.payload, "byte_length": 1_048_576, "shape": [16, 16, 16, 64],
        })

    def test_wrong_receiver_or_case_is_rejected(self):
        with self.assertRaises(ValueError):
            self.check_artifact(self.data, receiver=PRODUCER)
        with self.assertRaises(ValueError):
            self.check_artifact(self.data, case="case-02")

    def test_valid_foreign_artifacts_do_not_verify_in_local_scope(self):
        local = {
            "producer_model_sha256": PRODUCER,
            "receiver_model_sha256": RECEIVER,
            "test_case_id": CASE,
        }
        for field, foreign_value in (
            ("producer_model_sha256", "3" * 64),
            ("test_case_id", "case-foreign"),
        ):
            with self.subTest(foreign_field=field):
                foreign = {**local, field: foreign_value}
                values = (1.25, -2.5)
                artifact = struct.pack("<2f", *values)
                ref = parse_latent_reference(payload_for(artifact, **foreign))
                self.assertEqual(verify_latent_artifact(ref, artifact, **foreign), values)
                with self.assertRaises(ValueError):
                    verify_latent_artifact(ref, artifact, **local)

    def test_truncated_extended_modified_and_mutable_bytes_are_rejected(self):
        bad = (self.data[:-1], self.data + b"\0", b"\xff" + self.data[1:], bytearray(self.data))
        for data in bad:
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                self.check_artifact(data)

    def test_nonfinite_values_rejected_even_with_correct_digest(self):
        for value in (float("nan"), float("inf"), -float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                data = struct.pack("<f", value)
                self.check_artifact(data, ref=parse_latent_reference(payload_for(data)))


if __name__ == "__main__":
    unittest.main()
