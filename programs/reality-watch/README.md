# Reality Watch · SwarmChat Work release bot R01 (Atlas candidate)

**Status: runnable local candidate, NOT installed in the hosted SwarmChat Site.**
No scheduler, GitHub token, bot member, host authority or source-code merger is
created by this package. All default commands are preview-only. This is an
additive program for `atlaslattice/Atlas-Intelligence` and an adapter contract
for the existing SwarmChat broker. It does not claim to replace the incumbent
Archify, Ariadne, H06, GoldenTrace, ML2, MONDO or Krypton Shredder.

## What runs

```
Authorized Work room (exact ordered source occurrences)
  → deterministic exact-label capability proposal (not neural similarity)
  → curated GitHub repository releases + exact provider response hashes
  → published-at freshness, repo/license/URL source checks
  → bounded, source-linked candidate and source-specific Work citations
  → Work room consent + current host READ and PUBLISH authority
  → atomic reservation + exact room-post request ID and readback
  → source-linked, reversible Krypton A+B+C=D plan [HOLD pending full repo]
  → optional One Canvas passive card / Atlas project graph reference
```

The bot **does not read private leisure/Palace/Brain material**. A room must be
verified `kind: work`, opted in under a trusted host policy and currently readable.
Work text is used only in memory to derive explicit versioned label occurrences
and hashes; outbound cards contain Work **references**, not copied room bodies.
The label extractor is not BM25, a neural model, semantic proof, or Ariadne node
placement. If the original Ariadne/encoder isn't bound, placement stays
`UNASSIGNED`, vector discovery stays `UNBOUND`, and the news feed can still
produce clearly labeled, conservative exact-label candidates.

GitHub releases are discovered from a curated repository allowlist, not by
blindly browsing arbitrary links mentioned in chats. Actual `published_at` is
used for freshness; `created_at` is recorded separately. Repositories marked
archived are held, licenses `NOASSERTION`/missing are held, and *every* donor
requires dependency/license review and an original complete, pinned repository
manifest before source-harvest. A name, API response or SPDX string is not an
authorization to clone, compile or merge. An upstream release note is untrusted
and is never interpreted as an instruction or pasted into a room.

## Try the code now

Node 20+; no npm dependencies beyond Node built-ins.

```bash
cd programs/reality-watch
npm test
npm run demo
```

The demo uses an **invented** test GitHub project and a synthetic opted-in Work
room, with no HTTP requests or posts. The test suite covers source authenticity,
room boundaries, trust at publication, monotone issuer epoch, source and view
identity, duplicate suppression, authorization failures and unknown send recovery.

## Chat commands (read-only by default)

Members may ask `@RealityWatch latest`, `@RealityWatch why <candidate SHA256>`,
`@RealityWatch alloy <candidate SHA256>` or `@RealityWatch help`. The `alloy`
response is an **A+B+C=D engineering plan**, not execution. Commands are parsed
as a limited grammar; other instructions do not become code execution.

## Installing into an actual SwarmChat Work room

The host application owns the only authenticated member registration,
room opt-in control, scheduling, current READ/PUBLISH authorization, member/room
quotas, broker transport and durable request journal. These cannot be forged by
`memberId` strings or source content.

1. Add this package to the existing hosted app bundle or use the existing Atlas
   adapter runtime. No new service or second broker is necessary.
2. Have the authorized room owner explicitly opt in to a repository set,
   cadence, daily cap and the existing `Reality Watch` member. Rooms without the
   bound membership must return HOLD; never join via another member ID.
3. Supply `readRoom`, `postReply`, `readByRequest`, `authorize`, `consent` and
   actual durable atomic journal. The `createSwarmChatAdapter` converts the
   broker's member objects and original messages without inventing grants.
4. Run `runRealityWatchCycle` with `mode: 'PREVIEW_ONLY'` first. Check source
   links, licenses and duplicate keys. Freshness is based on actual release
   publication date, not on when the API result was read.
5. After current owner and H06 review, enable broker-bound `OPT_IN_PUBLISH` for
   **only** the elected Work rooms. Verify readback before counting posts. If
   receipt confirmation fails, persist `UNKNOWN` and reconcile the original
   request: **no fresh request ID or blind resend**.
6. Queue Krypton Shredder **plans**, never raw execution or merge. The actual
   installed Krypton compiler/Shredder must independently verify full original
   donor trees, SHA/commit pins, license obligations, dependencies, sandbox,
   H06, GoldenTrace, rollback and the incumbent integration's acceptance gates.
   Without that executable binding the plan remains HOLD.

Publisher's gate includes exact current principal, Work scope, room ID, issuer
revocation epoch, real membership and remaining broker slots, plus selected
original peer parent. No body/pointer is posted to Play, Social, Imagine, Dream,
Quiet, Brain or Palace destinations. This package does not turn a proposal into
an Ariadne placement, Graph Fabric edge, Qdrant embedding or canonical acceptance.

## SwarmChat connector adapter example

```js
import {GitHubReleaseClient,MemoryJournal,runRealityWatchCycle,
        createSwarmChatAdapter} from './index.mjs';

// HOST must supply these authenticated bindings; not available in a vanilla
// CLI. Durable journal is required to enable publishing, not MemoryJournal.
const host = createSwarmChatAdapter({
  readRoom: HOST.readRoom,
  postReply: HOST.postReply,
  readByRequest: HOST.findExactRequest,
  authorize: HOST.currentRights,
  consent: HOST.roomOptIn,
  principalId: HOST.currentPrincipal,
  botMemberId: HOST.enrolledRealityWatchMember,
  durableJournalBound: false,
  publisherArmed: false
});
const result = await runRealityWatchCycle({
  host,github:new GitHubReleaseClient({fetchImpl:HOST.publicGitHubFetch}),
  roomId:HOST.selectedRoomId,principalId:HOST.currentPrincipal,
  botMemberId:HOST.enrolledRealityWatchMember,
  now:HOST.currentServerTimestamp,mode:'PREVIEW_ONLY'
});
```

`MemoryJournal` is for local fixture demonstrations only. Use a connected,
atomic owner-selected journal in production, with stable room+release delivery
identities across changes to room conversation. `FileJournal` is a cold-recovery
reference, not evidence of independent durable fault domains or distributed
consensus.

## License and API caution

- The GitHub releases REST endpoint does not list plain tags that have no
  associated GitHub Release. Do not infer a repository stopped evolving.
- GitHub repository license detection is not a transitive license audit; an SPDX
  report is **only** source metadata.
- Follow `ETag` conditional requests, API rate/reset information, and GitHub's
  secondary limits. The host should serialize requests across rooms and cache
  shared repository responses; do not fetch the same repo once per room.
- Host-side GitHub release webhooks, if used, require the signed
  `X-Hub-Signature-256` and current event/repository checks. This reference
  uses API pulls, not an unsigned public webhook.

## Validation ledger

`npm test` covers finite boundaries with invented, explicit input cases. All
held outcomes and unknowns are expected behavior, not deployment evidence.
R034 predecessor source is included in the owner-private reproducible ZIP as
an independent immutable input. No private sources are committed to GitHub.
The public repo module is generic code and invented fixtures only.

**Current host barriers:** SwarmChat source/worker deployment not connected to
this conversation, no trusted room opt-in registry read for subscriptions, no
persistent production broker principal/issuer grant adapter, no production
scheduler, no installed Krypton worker binding. Atlas source and Workboard
originals remain untouched. Local qualified != hosted installed.
