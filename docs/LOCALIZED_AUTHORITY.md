# Per-locale function authority — completed migration

The approved single-source migration is implemented. Each supported locale has
at most one complete function YAML per stable function ID; the current en-US
catalog has 59. Canonical resources are manifest-listed under
`locales/<tag>/OCF-*.yaml`.

Each resource owns its localized function words, stable command identifiers,
command controls and procedures, lifecycle, narration text/order/repetitions,
classification, safety, tags/uses, relationships, editorial state, provenance
metadata and function-specific content metadata. `FunctionRecord`, discovery,
CLI/API/MCP/LSP views, plans and reader guides are derived read-only projections.

The `content` object preserves evidence, analysis, decisions and binding semantics
without maintaining a second file for each function. Evidence retains hashes,
authentication labels, locators and review notes; it does not copy referenced
source or transcript text. Narration order is read only from `narration.sequence`;
an API compatibility view may expose a derived binding `narration_plan`, but it
is not stored independently. Shared procedures and reusable session/audio
templates remain separate only when they serve multiple functions.

## Completeness and speech

Locale completeness is `complete`, `partial`, `missing` or `needs-review`.
Missing translations are reported, never fabricated. Spanish and Brazilian
Portuguese each have provisional text for all 59 function identities; their
shared spoken-resource admission and language review remain separate.
There is no English spoken-cue or narration inheritance. Cue-template raw and
resolved text are computed by LocaleCatalog when needed for rendering and cache
identity. Those fingerprints are derived metadata, not source checksums for
editors to maintain.

## Reader outputs

Command and function indexes link to the canonical en-US YAML resource. Detailed
function sheets are available on demand through `ocf commands describe`; they
are not tracked as separate generated copies. Portable listener-guide editions are
generated as self-contained release artifacts in new output paths and are not
overwritten. Guide generation is not listening approval or release approval.

## History and recovery

Previous versions are recoverable from ordinary Git history. Current runtime
function loading does not consult prior function YAML or archived locale copies.
Old migration/review files are not current function authorities. Inspect prior
wording with ordinary Git history (`git show COMMIT:path`) when a review needs it;
do not create or maintain checksum sidecars to make ordinary source edits valid.
