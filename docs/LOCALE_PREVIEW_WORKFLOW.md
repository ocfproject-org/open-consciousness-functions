# Function translation previews and personal recording

## For contributors

Use [the per-locale function authority](PER_LOCALE_FUNCTION_AUTHORITY.md)
and the [locale authoring guide](../locales/README.md). Start a feature branch
and PR instead of editing a generated index, app table or website export.

1. Identify the source function and command IDs, locale and source commit.
   Copy the function structure into the destination locale, register the
   file in that locale's manifest, and retain all command roles, procedure
   operations, related IDs, narration keys, order, repeats and symbolic
   references. Translate the complete words, not the IDs.
2. Translate the display and spoken cue separately and explicitly. Put
   each phrase in that function's destination-locale YAML. Translate title,
   description, command guidance, steps, labels, and the script together.
   Use existing [symbolic cues](SYMBOLIC_CUES.md); do not build the phrase
   from a translated title or the English prefix. Keep the mode distinction:
   Nutricia's Weight management chain selects
   `OCF-CMD-BOD-010-FOOD-LESS`, not the Food More primary command.
3. Preserve canonical provenance metadata. Leave absent translations
   missing, mark provisional values `draft`, and use the actual locale
   completeness: `partial` when missing, `needs-review` for the translated
   draft. Do not mark it reviewed or approve narration just to pass a build.
   Don't publish borrowed or unverified audio, timing or voice rights.
4. Run `ocf validate --all`, `ocf locale validate --locale <tag>`,
   `ocf locale coverage --locale <tag>`, and the focused structural and
   export tests. Check unchanged English output and strict no-spoken-
   fallback behavior. In the PR link the source and describe remaining gaps.
   The standard app/site compatibility and rollback checks still apply.
5. Preview copy may be committed and merged on reviewable branches before
   a native speaker reviews it. In a client that supports translation
   previews, label the translation as provisional and give a feedback link.
   A normal English build, strict spoken rendering and the public
   reviewed-only exporter do not acquire preview data automatically.
   Keep a later wording correction in the same locale file, review it
   with the surrounding narration, and regenerate derived views.

Nutricia is the first two-mode preview for Spanish and Brazilian Portuguese.
Neither draft is an approved scripted performance or a released recording.

## For users

Preview translations may have awkward wording. Report an issue with the
function name, mode, language, app version, the text you saw, and a
suggested edit if you have one. Do not attach your voice takes or other
private data. Use the [app issue tracker](https://github.com/ocfproject-org/ocf-app/issues)
for app behavior and the [core issue tracker](https://github.com/ocfproject-org/open-consciousness-functions/issues)
for translation and template wording.

An English recording still teaches its English phrase. Changing the
guide language doesn't remake that recording or change a cue you have
already learned.

### Record a session in your own voice

In a native app build that offers the localized template:

1. Open **Browse Official**, choose the function and check its language
   and mode. Use **Build an editable copy** when offered. Pick the
   translated template, not the English recording or an unmarked fallback.
2. In Personal Functions, review the displayed script and record the
   prompted sections one at a time. Audition the takes before accepting
   them. Keep the setup, body and ending in the template's order.
3. Choose or retain the session bed; audition the combined voice and bed
   at a comfortable level using stereo headphones. Save the personal
   session and export a backup before deleting or changing devices.
   Recording or exporting your session is not an official release.
4. If the app doesn't offer the localized template, do not interpret the
   English template as translated. In a build that supports personal
   narration, you can use the source draft as a reference while recording
   or importing your own takes and assembling them in the session builder.
   Check the wording and cue yourself. The current preview resources do
   not add an automatic translated-template button to a shipped app.

No cloud voice account or official translated recording is required to
make a personal session. Only share audio you have permission to share.

## Choosing a consistent cue prefix

Use one natural trigger word per locale for cues that take English
`Plus`. The prefix signals intent; it is not a literal instruction
to increase something. In this first preview, Spanish proposes
`Activa` and Brazilian Portuguese proposes `Ative`. For example, the
Spanish Nutricia modes are “Activa el modo de mayor aprovechamiento”
and “Activa el modo de menor retención.” English remains `Plus`.

Write the complete phrase in the function's display and spoken cue
fields. A consistent prefix is a terminology convention, not a
string-concatenation rule. Articles, word order, accent marks and
pronunciation belong to the locale. Test the prefix with primary,
increase/decrease, release, recall, close and cancel commands before
treating it as stable. A release phrase must still mean release; a
legacy or unbound command does not gain a new cue. Keep command IDs,
historical aliases, and existing recordings unchanged. Mention the
locale and specific phrase when reporting an awkward or ambiguous cue.

## Text preview export for app and website contributors

Generate an opt-in function preview from the canonical locale YAML:

```bash
PYTHONPATH=scripts python -m ocf_tools.function_text_preview es OCF-BOD-010
```

The distinct `ocf-function-text-preview/v1` schema includes the exact
locale, draft file hash, guide, command IDs and ordered function script
sections with authored repeat counts. The producer refuses missing or
incomplete drafts instead of substituting English. Consumers must show
that it is provisional and use it only as text or for an explicit
personal-recording choice. No official audio, download, renderer
timeline, or shared preparation/return sections are included. Do not
add it to the existing English catalog, replace an English taught
cue, or present this as a complete translated session pack. The app
and site must opt in separately; this command does not ship either.

### Preview a shared closing or return passage

Shared narration drafts live in their canonical locale YAML files, even
when deliberately kept out of the spoken locale manifest. Inspect one
complete source resource at a time:

```bash
PYTHONPATH=scripts python -m ocf_tools.shared_text_preview es hplus-waking-return.yaml
```

The separate `ocf-shared-text-preview/v1` format identifies the exact source
file and byte hash. For a named revision, pass its exact primary ID; the
v2 output adds that revision and the hash of the English comparison file
read during export. The comparison hash is not proof that the draft was
translated from those exact bytes; `translation_source_verified` is false.
Use the pinned repository commit and draft file when reporting wording.
Do not label a draft as translated against current English until a
generated authoring record establishes that relationship. For example:

```bash
PYTHONPATH=scripts python -m ocf_tools.shared_text_preview es relaxation-long-002.yaml --revision OCF-SHARED-SESSION-003
```

A missing locale, omitted revision, or alias will not substitute a
different resource. Each text entry has its original key and any declared
unresolved variables. Treat placeholders as guidance, not words to speak.
Missing entries, English substitutions, mismatched structure, and shared
symbolic cues that need external resolution are not exported. The preview
does not register a draft, resolve a playable session, or supply timing,
a backing track, or official audio. Apps and websites must opt in
explicitly and label this as provisional reference text.

### Compose a complete default narration preview

```bash
PYTHONPATH=scripts python -m ocf_tools.complete_text_preview es OCF-BOD-010
```

This uses the canonical Locked-007 session's default event order, including
shared preparation, long relaxation, Focus 11 open and close, all four
function-body passes, the sleep entry, waking return, and the function
closer. Every spoken event must have text from the exact locale and the
selected resource revision. The preview rejects a missing translation
rather than substituting English. The first verified reference is Spanish
Nutricia. It does not enable the template's optional stages, offer audio,
or set the app's default. This is the script only, not a renderer timeline
or a released recording.

To inspect the default native recording order, explicitly opt in to template
Locked-008:

```bash
PYTHONPATH=scripts python -m ocf_tools.complete_text_preview es OCF-BOD-010 --template OCF-TPL-SESSION-HPLUS-LOCKED-008
```

This default uses unnumbered relaxation and one separate Focus 10 count.
It covers all 43 spoken events for the exact Nutricia source. It does not
select optional tuning, Energy Ball, affirmation, or brief relaxation.
The app must match the selected template and event identities before
using previews for personal recording. Neither preview contains audio,
timing, or a replacement for the app's saved takes.
