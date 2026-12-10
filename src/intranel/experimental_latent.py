"""Opt-in validation of references to explicitly exported research artifacts.

The caller must separately authorize artifact access. Validation is not
admission or authorization. This module fetches nothing and has no side effects.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite, prod
import re
from struct import iter_unpack

KIND = "LATENT_ARTIFACT_REF_V1"
CODEC = "float32-le"
MAX_ARTIFACT_BYTES = 1_048_576
_FIELDS = frozenset({
    "kind", "sha256", "byte_length", "codec", "shape",
    "producer_model_sha256", "receiver_model_sha256", "test_case_id",
})
_SHA256 = re.compile(r"[0-9a-f]{64}")
_CASE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def _check_digest(value: object, field: str) -> None:
    if type(value) is not str or not _SHA256.fullmatch(value):
        raise ValueError(f"{field} must be 64 lowercase hexadecimal characters")


def _check_case(value: object) -> None:
    if type(value) is not str or not _CASE_ID.fullmatch(value):
        raise ValueError("test_case_id must be a bounded ASCII identifier")


@dataclass(frozen=True, slots=True)
class LatentArtifactRef:
    """Immutable metadata only; no inline state or mutable locator."""

    kind: str
    sha256: str
    byte_length: int
    codec: str
    shape: tuple[int, ...]
    producer_model_sha256: str
    receiver_model_sha256: str
    test_case_id: str

    def __post_init__(self) -> None:
        if type(self.kind) is not str or self.kind != KIND:
            raise ValueError("unsupported latent artifact reference kind")
        if type(self.codec) is not str or self.codec != CODEC:
            raise ValueError("unsupported latent artifact codec")
        if type(self.byte_length) is not int or not 1 <= self.byte_length <= MAX_ARTIFACT_BYTES:
            raise ValueError("latent artifact byte_length is out of bounds")
        if (
            type(self.shape) is not tuple
            or not 1 <= len(self.shape) <= 4
            or any(type(dim) is not int or not 1 <= dim <= MAX_ARTIFACT_BYTES // 4
                   for dim in self.shape)
        ):
            raise ValueError("shape must have one to four bounded positive integer dimensions")
        if 4 * prod(self.shape) != self.byte_length:
            raise ValueError("shape does not match float32 byte_length")
        _check_digest(self.sha256, "sha256")
        _check_digest(self.producer_model_sha256, "producer_model_sha256")
        _check_digest(self.receiver_model_sha256, "receiver_model_sha256")
        _check_case(self.test_case_id)


def parse_latent_reference(payload: object) -> LatentArtifactRef:
    """Validate an exact JSON object or an already-frozen Intranel value."""
    if not isinstance(payload, Mapping) or len(payload) != len(_FIELDS) or set(payload) != _FIELDS:
        raise ValueError("latent reference must have exactly the documented fields")
    shape = payload["shape"]
    if type(shape) not in (list, tuple) or not 1 <= len(shape) <= 4:
        raise ValueError("shape must be a bounded JSON array")
    return LatentArtifactRef(
        kind=payload["kind"], sha256=payload["sha256"],
        byte_length=payload["byte_length"], codec=payload["codec"],
        shape=tuple(shape), producer_model_sha256=payload["producer_model_sha256"],
        receiver_model_sha256=payload["receiver_model_sha256"],
        test_case_id=payload["test_case_id"],
    )


def verify_latent_artifact(
    ref: LatentArtifactRef,
    artifact: bytes,
    *,
    producer_model_sha256: str,
    receiver_model_sha256: str,
    test_case_id: str,
) -> tuple[float, ...]:
    """Validate caller-supplied bytes and return finite values in wire order.

    Supply expected model digests and case ID from independent local context,
    not from the reference. Matching metadata does not authenticate origin,
    establish model compatibility, or authorize artifact use.
    """
    if type(ref) is not LatentArtifactRef:
        raise ValueError("reference must be a validated LatentArtifactRef")
    _check_digest(producer_model_sha256, "producer_model_sha256")
    _check_digest(receiver_model_sha256, "receiver_model_sha256")
    _check_case(test_case_id)
    if producer_model_sha256 != ref.producer_model_sha256:
        raise ValueError("producer model mismatch")
    if receiver_model_sha256 != ref.receiver_model_sha256:
        raise ValueError("receiver model mismatch")
    if test_case_id != ref.test_case_id:
        raise ValueError("test case mismatch")
    if type(artifact) is not bytes or len(artifact) != ref.byte_length:
        raise ValueError("artifact must be immutable bytes of the declared size")
    if sha256(artifact).hexdigest() != ref.sha256:
        raise ValueError("artifact digest mismatch")
    values = []
    for (value,) in iter_unpack("<f", artifact):
        if not isfinite(value):
            raise ValueError("artifact contains a non-finite float32 value")
        values.append(value)
    return tuple(values)
