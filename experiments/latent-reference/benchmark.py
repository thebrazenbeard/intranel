"""Local, synthetic Intranel reference-path smoke benchmark (not an LLM test)."""
from collections import Counter
from hashlib import sha256
import json
from struct import pack
from time import perf_counter_ns

from intranel import canonical_json_bytes, parse_message
from intranel.experimental_latent import parse_latent_reference, verify_latent_artifact

PRODUCER = sha256(b"synthetic producer profile").hexdigest()
RECEIVER = sha256(b"synthetic receiver profile").hexdigest()
ARMS = (
    "matched_reference", "compact_json", "prose", "wrong_case",
    "wrong_content_valid_metadata", "missing_artifact",
)


def wire_packet(case, payload):
    msg = parse_message({
        "protocol": "INTRANEL/1", "origin": "agent:producer",
        "actor": "agent:producer", "target": "agent:receiver",
        "reply_to": "agent:producer", "message_id": f"msg-{case}",
        "conversation_id": "synthetic-reference-bench",
        "performative": "QUERY", "effect_class": "READ_ONLY",
        "security_profile": "OPEN", "subject": case, "payload": payload,
    })
    return canonical_json_bytes(msg)


def construct(case, answer, arm):
    if arm == "compact_json":
        return wire_packet(case, {"answer_index": answer}), {}
    if arm == "prose":
        return wire_packet(case, {"text": f"The diagnostic code for this case is CODE_{answer}."}), {}
    ref_case = "different-case" if arm == "wrong_case" else case
    wrong_content = arm in ("wrong_case", "wrong_content_valid_metadata")
    value = (answer + 1) % 4 if wrong_content else answer
    artifact = pack("<4f", *(float(i == value) for i in range(4)))
    digest = sha256(artifact).hexdigest()
    payload = {
        "kind": "LATENT_ARTIFACT_REF_V1", "sha256": digest,
        "byte_length": len(artifact), "codec": "float32-le", "shape": [4],
        "producer_model_sha256": PRODUCER, "receiver_model_sha256": RECEIVER,
        "test_case_id": ref_case,
    }
    return wire_packet(case, payload), {} if arm == "missing_artifact" else {digest: artifact}


def receive(wire, artifacts, expected_case):
    msg = parse_message(json.loads(wire))
    if msg.subject != expected_case or msg.effect_class.value != "READ_ONLY" or msg.performative.value != "QUERY":
        return None
    if "answer_index" in msg.payload:
        return msg.payload["answer_index"]
    if "text" in msg.payload:
        return int(msg.payload["text"].rsplit("_", 1)[-1].removesuffix("."))
    try:
        ref = parse_latent_reference(msg.payload)
        raw = artifacts.get(ref.sha256)
        if raw is None:
            return None
        vector = verify_latent_artifact(
            ref, raw, producer_model_sha256=PRODUCER,
            receiver_model_sha256=RECEIVER, test_case_id=expected_case,
        )
        if ref.shape != (4,) or vector.count(1.0) != 1 or vector.count(0.0) != 3:
            return None
        return vector.index(1.0)
    except ValueError:
        return None


def main():
    report = {}
    for arm in ARMS:
        counts = Counter()
        for i in range(24):
            case, expected = f"fixture-{i:02}", (7 * i + 2) % 4
            t0 = perf_counter_ns()
            wire, artifacts = construct(case, expected, arm)
            answer = receive(wire, artifacts, case)
            counts["elapsed_ns"] += perf_counter_ns() - t0
            counts["wire_bytes"] += len(wire)
            counts["separate_artifact_bytes"] += sum(map(len, artifacts.values()))
            counts["correct"] += int(answer == expected)
            counts["abstained"] += int(answer is None)
            counts["incorrect"] += int(answer is not None and answer != expected)
        report[arm] = dict(counts)
    print(json.dumps({"cases_per_arm": 24, "claim": "LOCAL_SCRIPTED_REFERENCE_SMOKE_ONLY",
                      "results": report}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
