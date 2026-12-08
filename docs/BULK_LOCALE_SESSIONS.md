# Bulk session translation previews

The worklist reads the canonical English locale manifest. It includes
all 59 function files and 18 shared narration resources, including
named revisions. The initial inventory includes 399 narration entries
and 943 guide, cue and procedure fields. A resource can be shared by
many sessions; translate its original entry once. Worklists are
temporary authoring files, never a second content authority.

## Batch process

1. Before translating anything in a locale, record its chosen prefix and
   pronunciation, verify complete example phrases across command roles,
   and check that increase, decrease, release and cancel sound distinct.
   Record the decision in the batch input with `--cue-prefix` and
   `--terminology-note`. The tool accepts inventory-only exports without
   this decision, but rejects translated work until it is supplied. It
   never appends a default English word or constructs cue phrases.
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
   branch. For functions, update the complete locale function YAML,
   not an app-maintained cue table. Preserve revision associations and
   register complete drafts once their dependencies validate. Do not
   overwrite an established translation or fake a human review.
4. Check target validation, compare exact English index and session-plan
   outputs, and run app/site compatibility and playback tests for any
   affected paths. Merge technically verified preview text without
   waiting for a native speaker, label it visibly, and link issue
   reporting. The strict speech pipeline and official distribution
   gates remain separate. See [localization](LOCALIZATION.md).

From the core checkout (run with its development environment):

```bash
PYTHONPATH=scripts python -m ocf_tools.locale_session_worklist export es \
  --root . --cue-prefix Activa --terminology-note "Spanish pilot role check" \
  > /tmp/ocf-sessions-es.json
PYTHONPATH=scripts python -m ocf_tools.locale_session_worklist check es \
  --root . --cue-prefix Activa --terminology-note "Spanish pilot role check" \
  --input /tmp/ocf-sessions-es-translated.json
PYTHONPATH=scripts python -m ocf_tools.locale_session_worklist materialize-narration es \
  --root . --cue-prefix Activa --terminology-note "Spanish pilot role check" \
  --input /tmp/ocf-sessions-es-translated.json \
  --file relaxation-short-001.yaml > /tmp/ocf-relaxation-short-es.yaml
```

For a revisioned resource, supply the exact `--revision` value. The tool
does not send any text to a service, create a locale manifest, run speech
synthesis, publish audio, or claim that the wording is accurate. No
transcript timing is carried over to a newly recorded local-language mix.
