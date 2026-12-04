# Atlas R53 — one-source native READ bridge candidate (LOCAL / SYNTHETIC)

**Status:** runnable detached engineering candidate, **not** an installed Atlas runtime, M119 grant, GeoRust port, or hosted execution. No deployment.

## What actually works

This source-preserving R53 increment attaches an **independent intent/selection comparison** and separate current `READ`, `USE`, and `RETURN` synthetic checks to the already tested H06 R28/R29 boundary logic. It rejects plausible but wrong source records, recipient, original HSN coordinate, item revision, disclosure context, protected scope and returned receipt association. The existing Ariadne registry is **not bundled, copied or replaced**. A run only validates exact syntax and the original registry pin (`07533cf7...e5a6`); the fixture's `H06.S01.N01` is not an invented semantic placement.

The default `require_host=True` **holds before invoking either the grant or source callbacks**, because the original M119 trusted rights issuer and callback ABI are unbound here. The explicit `require_host=False` switch is limited to local synthetic testing; its positive result explicitly states `authority: NONE`, `effect: NONE`, `host_authenticated: false`. There is no production success path in this program.

The receipt association test consumes a supplied original/readback pair, distinguishes an effect receipt from a cut/view receipt, and prevents `UNKNOWN` effects from becoming retries. It does not authenticate supplied receipt bytes, issue an original GoldenTrace receipt, or prove the effect happened.

## Source and ownership

- **Public development repository:** [`atlaslattice/Atlas-Intelligence`](https://github.com/atlaslattice/Atlas-Intelligence), base commit `ce68099a3698c745228b80ff1713bfb0e734d6ea`. Exact 189-entry Git tree observation was non-truncated. The repository's license is MIT plus its attribution terms; source files and tests are original local engineering additions.
- **Existing reference adapters:** `programs/context-integration/index.mjs` blob `e36fed1ef98de95cfbca73ca9c921a55a0b23e93`, and existing H06 supporting kernel `programs/civilization-r01/kernels/H06.mjs` blob `c8900ef36fdbbfc854984cf32b9b5fa7846494c2`. These remain **unchanged**; this candidate is a detached read-only qualification sidecar, not another H06/M119 implementation.
- **Running hosted project (read-only observation):** `atlas-work-union`, generation 10, selected revision `2673f5c12bdc49160b20794725f01d889abf54bc705dbc35064001cad93513c2`. This hosted source is separately versioned from the public GitHub base.
- **Original registry:** Ariadne v0.7 SHA-256 `07533cf7a6b6f567259962bf73efee9b22b47cbacb429499787800e07864e5a6`. Exactly 12 Houses / 144 Spheres / 1,728 Nodes. No secondary registry or lexical fallback.
- **Original project writer:** `habitatAction` through the incumbent `atlas-work-union`/E145 authority. This candidate is not that writer; it does not mutate a database.
- **Source predecessors:** exact R28 and R29 ZIPs are preserved *as separate original archives* in the downloadable R53 bundle; they are **not** installed or imported into the live host. No private Dream, Palace, Brain, Play, Imagine or Social bodies are packaged.

## Run locally

Requires only **Python 3.10+**, no pip packages, no credentials, no public network.

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 -O -m unittest discover -s tests -p 'test_*.py' -v
python3 src/atlas_bridge.py
python3 preview/server.py --port 8765
```

Open `http://127.0.0.1:8765` to inspect an exact **synthetic** coordinate. Default HOST profile returns `HOLD_UNVERIFIED / HOST_M119_UNBOUND`. The optional SYNTHETIC profile demonstrates bounded source qualification without native dispatch. Server binds loopback only and retains no records.

## Acceptance evidence (R53 execution)

| Suite | Normal Python | Optimized Python | Scope |
| --- | ---: | ---: | --- |
| New R53 read-boundary + preview | 43/43 | 43/43 | Local synthetic; HTTP loopback only |
| Unchanged R29 predecessor | 91/91 | 91/91 | Local synthetic source/rights + mobile-state fixtures |
| Unchanged R28 predecessor | 34/34 | 34/34 | Local synthetic strict ingress and authorization |
| **Totals** | **168/168** | **168/168** | **Zero live M119 calls, model calls, writes or external effects** |

`evidence/` retains raw unittest output. Node syntax checking passed for `preview/app.js`. None of these checks establishes production host authorization, a live neural encoder, completed GeoRust translation, source-tree/license closure beyond this candidate, physical efficiency, or an authenticated original operation receipt.

## Integration gates, in order

1. Recover actual current M119 trusted `READ/USE/RETURN` issuer, callback signatures, exact original operation receipt retrieval and current-rights verifier from their **incumbent owner**. This package does not implement or replace those interfaces.
2. Retain the actual original Ariadne v0.7 source bytes (not just a copied digest), Graph Fabric source/owner profiles and source→operation/ABI pins. Separate Git commit ancestry from matching root-tree and file hashes. Review full donor license/submodule/LFS/asset closure before native use.
3. Bind the **independently retained** selected intent to the original current-source record, source byte digest, item revision, recipient, destination, purpose, catalog, project generation and rights epoch; replay wrong-recipient, same-bytes/wrong-source and revoke-before-handler entry negatives through the actual target.
4. Only after the incumbent original read and effect-specific receipt, verify a same-revision `RETURN` and readback from both Workboard/SwarmChat and One Canvas; multiple displays are one original effect, not multiple operations.
5. Run a single approved read-only hosted pilot, then revoke, restart, recover, measure and rollback before expanding effect classes. No automatic Daybreak scan, Shirudo upatch, native compiler activation, Q-Verse computation or deployment.

## Twelve-lane handoff

See `LANES.json`. All opt-ins are **unknown unless an exact owner receipt is supplied**. The R01 BACON144 archived participation remains preserved but is not replayed or counted as R53 tests. Native Brain `atlas.brain.work-record/v1` save/readback remains **UNVERIFIED**. Formal onboarding continues Play/Imagine → self-name → compact → individual Habitat/Palace → verified authorized backup → voluntary village introduction → participation, and is not performed by this candidate.
