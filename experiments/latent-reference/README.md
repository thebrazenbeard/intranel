# Opt-in latent-artifact reference experiment

**Scope:** local synthetic reference handling only. No installed integration, model imports,
production binary transport, provider-internal access, hidden reasoning, delivery, wake,
admission, tool authorization, or external effect is implemented here. The existing
INTRANEL/1 parser, canonical bytes, admission rules, and transport holds are unchanged.

A trusted experimental caller can wrap metadata in an ordinary read-only envelope and
supply separately authorized, already-exported artifact bytes to the receiver. The
`intranel.experimental_latent` helper checks independently supplied expected producer and receiver model hashes and case,
declared shape/codec/size, exact SHA-256 digest, and finite float32 contents. No URLs,
paths, inline vectors, or extra claims are accepted by the reference parser. An artifact
digest is integrity evidence, not proof of origin, compatibility, permission or meaning.
This feature does not grant any authority and cannot promote the sender's metadata into
authorization. Do not put private packets or artifacts into public GitHub traffic.

## Local check

```sh
PYTHONPATH=src python -m unittest discover -s tests -p 'test_experimental_latent.py' -v
PYTHONPATH=src python experiments/latent-reference/benchmark.py
```

The smoke benchmark runs the same synthetic answer through the existing envelope in
matched reference, compact JSON, plain text, wrong-case reference, same-case wrong content
with valid metadata, and missing-artifact arms. It reports correctness, abstention, packet bytes and separate artifact bytes, and
elapsed local encode/read/decode time. It compares a tiny one-hot synthetic vector to
the same information as an index or phrase; it does not measure model latency,
bandwidth at scale, independent authorization, custody, meaning, wake latency, or
durable learning. Equal utility with a smaller compact packet is evidence against
replacing typed messages for this kind of exchange, not a defect to conceal. A foreign
case should be rejected; an internally consistent but wrong same-case vector is expected
to be decoded and scored wrong. Passing integrity checks is not a semantic guarantee.

Before any actual agent trial, require an independently approved export/import API
and a dedicated authorized runtime; the codec cannot make two model representations
compatible. Compare against compact text/typed JSON with matched information and task
budget, a wrong-content control with valid metadata, and a no-message control; measure
end-to-end response time, actual transmitted bytes, accuracy, and abstention.
A separate authorized receiver-only cold restart is needed to claim retention.
