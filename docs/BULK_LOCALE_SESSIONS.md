# Bulk session translation previews

The worklist reads the canonical English locale manifest. It includes
all 59 function files and 18 shared narration resources, including
named revisions. The initial inventory includes 399 narration entries
and 1,753 guide, cue and procedure fields, including descriptions, uses,
relationships, lifecycle conditions, safety notes and the function changelog. A resource can be shared by
many sessions; translate its original entry once. Worklists are
temporary authoring files, never a second content authority.

## Batch process

1. Before translating anything in a locale, record its chosen prefix and
   pronunciation, verify complete example phrases across command roles,
   and check that increase, decrease, release and cancel sound distinct.
   Record one provisional decision per locale under
   `docs/locale-conventions/`, with pronunciation and any explicitly
   justified command-ID exceptions. The worklist pins the exact decision
   bytes; batches cannot choose their own prefix. Inventory-only export
   is possible before the decision exists, but translated inputs are not
   accepted until it does. Active cue fields must follow the convention;
   English carryover is rejected unless explicitly excepted. In lifecycle
   prose, refer to the selected command by role (for example, “primary
   command”) rather than duplicating its spoken phrase. The tool
   validates complete phrases without constructing them.
   Start with neutral Spanish, then Brazilian Portuguese. Export their
   worklists from a clean pinned source. Translate each whole group:
   preparation, induction, function opener/body/closer, and return;
   keep order and cue IDs. Work through complete resources instead of
   declaring coverage from a few examples. Next, reuse the ten planned
   language slots and extend toward twenty in later reviewed batches.
2. Put provisional wording only in a unit's `translation` field.
   Preserve identifiers, exact source text and hashes, every template
   reference and ICU variables. Do not put an English copy in a field
   just to make the progress count go up. Keep descriptions and spoken
   phrases distinct where the locale calls for it.
3. Verify the returned worklist against the pinned source. Materialize
   one complete shared narration resource to a disposable directory,
   then transfer it into its canonical locale file in the content
   branch. Use the function materializer to assemble complete canonical
   function YAML rather than writing an app-specific cue table.
   It refuses partial guides and removes English recording observations.
   Preserve revision associations and register complete drafts only when
   their dependencies validate. Do not
   overwrite an established translation or fake a human review.
4. Run `python scripts/ocf.py validate --all`, compare exact English index and session-plan
   outputs, and run app/site compatibility and playback tests for any
   affected paths. Merge technically verified preview text without
   waiting for a native speaker, label it visibly, and link issue
   reporting. The strict speech pipeline and official distribution
   gates remain separate. See [localization](LOCALIZATION.md).

From the core checkout (run with its development environment):

```bash
PYTHONPATH=scripts python -m ocf_tools.locale_session_worklist export es \
  --root . \
  > /tmp/ocf-sessions-es.json
PYTHONPATH=scripts python -m ocf_tools.locale_session_worklist check es \
  --root . \
  --input /tmp/ocf-sessions-es-translated.json
PYTHONPATH=scripts python -m ocf_tools.locale_session_worklist materialize-narration es \
  --root . \
  --input /tmp/ocf-sessions-es-translated.json \
  --file relaxation-short-001.yaml > /tmp/ocf-relaxation-short-es.yaml
PYTHONPATH=scripts python -m ocf_tools.locale_session_worklist materialize-function es \
  --root . \
  --input /tmp/ocf-sessions-es-translated.json \
  --file OCF-FND-004-Relax.yaml > /tmp/ocf-relax-es.yaml
```

Version 4 worklists mark the revisioned Focus 11 access open and close
literal phrases as active shared state cues, using their shared-state IDs.
Translate each with the locale prefix and keep the two meanings distinct.
Symbolic references still point to those same shared identities; the
legacy function-owned access-close variant is a separate record.
Re-export after an upgrade
or source change and transfer only translation values whose source text
and exact authoring path still match. Review the materialized draft
before moving it into the locale. Never write the report over canonical
source. For a revisioned resource, supply the exact `--revision` value. The tool
does not send any text to a service, create a locale manifest, run speech
synthesis, publish audio, or claim that the wording is accurate. No
transcript timing is carried over to a newly recorded local-language mix.


### Reviewing shared-state wording

With a complete draft of the exact shared-state revision, export text
and resolved state-intention phrases for review:

```bash
PYTHONPATH=scripts python -m ocf_tools.shared_state_text_preview es shared-session-003.yaml --revision OCF-SHARED-SESSION-003
```

The preview verifies the cue IDs, prefix, expected resources and draft
structure. It inserts only the exact locale's draft phrases and records
which shared cue each reference used. It rejects missing locales,
other revisions, and external function commands. The English comparison
hash is not authorship provenance. Nothing is registered for speech,
audio rendering, or installation. This is a shared resource, not the
complete function session or an official recording.
