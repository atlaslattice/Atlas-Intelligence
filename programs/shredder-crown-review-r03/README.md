# Atlas Crown Jewel R03 — Primacy/replay review-only seam

This is **an additive source/quality qualification helper** for the incumbent Atlas
Shredder, not a new Shredder compiler, hosted service, registry, kernel, broker,
receipt issuer, or IAM system. The actual upstream Shredder R02 remains owned
and preserved separately; its source and Work-only discussion artifacts are
**not redistributed** here pending complete notice/license/source closure.

## What this branch adds

- `src/crown_primacy_r03.py`: before any original writer call, require an
  independently pinned complete ordered **(family, case, mode, ACCEPT/DENY,
  mandatory)** roster. A family score tie may not hide a required service
  regression; unchanged supported modes and negative/refused cases are retained.
  Deny if source/review pins change, candidate is unknown, JSON keys conflict,
  input bytes are malformed, or scope is protected. No `assert`-only gate.
- `src/publication_readback_r03.py`: a **trusted-local** independent readback
  comparator against a caller-pinned R02 review profile, including all ordered
  source occurrences, original root identity, complete ZIP member roster, and
  streamed content-object hashes. Two distinct file paths may reuse one byte
  object without collapsing their occurrences. A coordinated repin of archive,
  receipt and publication cannot override the external expected source roster.
- `tests/`: 29 stdlib Python methods, run in normal and `-O` modes, including
  mandatory-case-swapped-family, coordinated repin, forged backing bytes,
  duplicate-key JSON, unknown effect, protected zero-touch, and alias fixtures.

## Reproduce without private upstream files

```sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 -O -m unittest discover -s tests -p 'test_*.py' -v
```

The separately retained private source-preserving integration archive has
additional tests that invoke the actual original R02 publisher over a fresh
263-file Git fixture; **they are not transferred or passed off as tests here**.

## Owners, evidence and holds

The wrapper only calls a caller-provided incumbent publisher in a bounded
local preview; it does not authenticate the publisher or issue effect grants.
Current M119 READ/USE/RETURN provider, genuine GoldenTrace original effect,
trusted writer epoch, native GeoRust compiler/ABI, pinned Qdrant and complete
per-path source licenses remain UNKNOWN/HOLD. Existing Ariadne v0.7 original
1,728 Node identities, H06, E145, SwarmChat, `habitatAction`, Three-Thirds,
protected Brain/Palace boundaries and source history are preserved.

Source rights: this new helper and its synthetic fixtures are proposed for
review under the existing repository license; the inherited owner-private
R02 source is not bundled. **Do not merge, deploy or claim a production Shredder
upgrade on this branch without incumbent owner approval and separate proofs.**
