# Private all-locale app source review

No official download feed is enabled by this module. The Core source-review
envelope is not an App descriptor, a release manifest or Audio evidence.
It is safe to inspect against app PR #360's **unwired** v1 reader. Its three
candidate payloads use that reader's exact keys, limits and stable ID ordering.
The input Core commit must match a clean checkout; generation includes every
current canonical function ID, not a hard-coded 59-record allowance. A missing
locale or a reader-limit violation fails closed instead of omitting content.

Source commands use the canonical function YAML's active command identities;
historical inactive aliases are not presented as active. English and foreign
default session events are derived from the identical canonical native
template plan (OCF-TPL-SESSION-HPLUS-LOCKED-008). English is resolved using
strict canonical resource lookup; Spanish and Brazilian Portuguese use the
existing provisional exact-locale preview validator. Every event retains its
ordered identity, canonical owner and version in the separate review evidence.
Shared v1 identifiers are deterministic from canonical owner filename and
narration key, with collision checks. No command references are guessed by
searching prose. V1 cannot represent the canonical shared state-cue IDs or
every cue provenance field; these are supplied separately for review only.

Run from a clean isolated Core checkout:

```bash
PYTHONPATH=scripts python -m ocf_tools.locale_pack_source_review \
  --source-commit "$(git rev-parse HEAD)" \
  --audio-revision "<exact proposed independent Audio revision>" \
  --sequence 1 --output /tmp/ocf-locale-source-review.json
```

The proposed Audio revision is only a staging identity. Every v1 audio list
is empty because this producer does not verify an Audio inventory. The
envelope explicitly marks production unauthorized and Audio evidence absent.
The candidate hash is over the canonical compact JSON encoding (UTF-8,
sorted keys, no whitespace separators, final LF), not the envelope. No URLs,
deployment, signatures, or application admission are produced.

## Companion contract needed before runtime enablement

The separately versioned source-review evidence is **not** an agreed public
reader schema. It includes actual English public-guide projection and
foreign provisional function guides (command procedure steps, usage,
explanations, lifecycle conditions, safety notes, related functions), and
ordered source events with source receipt, template revision, canonical
resource owner and version. Preparation Learning RC1 and v3 YAML inventories
retain exact per-locale source file hash, stable keys, raw resource text,
variables, cue template and declared timing. These are source resources,
not a resolved learning session or localized recording time. Variables
and cues still need canonical template composition; no inferred timing.
No Core-owned affirmation catalog exists in this tree. The separate Audio
repository owns the current website affirmation dataset and locale drafts.

An agreed v2 companion needs one immutable generation with:

- Per locale guide detail indexed by stable function and command IDs;
  title/description, labels/usage/procedure step IDs/text, lifecycle,
  category/tag/use and relationship evidence, with source and review state.
- Ordered default/shared and separate Preparation Learning plan identities,
  source resource hash/version, exact resolved text, command/state-cue
  references, and explicit source-owned timing/canonical template metadata.
  Distinguish a linguistic draft from a verified personal recording snippet
  schedule and actual measured duration. Missing verified timing remains null
  and cannot enter the timing-dependent recorder.
- Separate stable affirmation IDs, ordered categories/text, exact Audio
  source revision and language-specific status/provenance. Do not re-author
  from website HTML or infer a locale entry from position or translated text.
- Independently verified Audio inventory and asset manifest proofs bound
  to the same reviewed Audio revision; optional recording refs match stable
  function/locale/edition/asset identities. No recording if not verified.
- An authenticated publisher descriptor for every supported locale and
  companion, all matching exact Core and Audio revisions, generation and
  schema/min-reader, immutable first-party path, bytes and digest.

The private `review_core_audio_generation` adapter joins exact serialized Core
candidate, guide/event and raw Preparation inventories to separately supplied
Audio affirmation and historical-cue bytes/receipts. It requires the same
locale, sequence, source revisions, stable identity inventories and separately
pinned English hashes for all 15 components. Its result is a private source
receipt: it cannot authorize a recording, timing or a publisher descriptor.
The current App main revision `fbbf421eabcedaee35792e995be8178409c0be37`
retains all five original registered English asset blobs and the registration
manifest byte-for-byte. The English comparator accepts this exact clean
revision and the earlier reviewed revision; an unrelated or dirty checkout
is rejected. These existing App pins are distinct from private component-byte
pins required for a new coherent generation.

The ordinary regression tests exercise exact real Nutricia/Preparation Core
projection joined to explicitly synthetic Audio receipts. Actual independent
Audio affirmation/historical data, source-authenticated asset receipts and
real full-generation native App admission remain separate integration gates.

Before enabling any runtime endpoint, App and Audio maintainers must agree
on the companion schema and atomic read/accept rules, verify actual source
coverage, and run installed offline A-to-B/reject-C tests with existing
English exact and no saved-data changes. A source review can be valuable
without being a publication claim.
