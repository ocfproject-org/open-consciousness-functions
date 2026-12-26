# Help translate OCF

You do not need to know programming to improve an OCF translation. If you
speak a language naturally, even one corrected word, a more natural sentence,
or a note about pronunciation helps. Submit what you know; maintainers can
use your feedback to update the relevant passages and, where useful, prepare
the remaining changes with AI.

## 1. Choose the right place

| I noticed… | Where to contribute |
| --- | --- |
| A function title, description, activation phrase, practice instruction, preparation or session script sounds wrong | [Core translation correction](https://github.com/ocfproject-org/open-consciousness-functions/issues/new?template=translation_correction.yml) |
| A button, menu, Settings label, app help, notification or app layout is wrong | [OCF App issues](https://github.com/ocfproject-org/ocf-app/issues) · [app translation guide](https://github.com/ocfproject-org/ocf-app/blob/main/localization/CONTRIBUTING.md) |
| Website navigation, Learn, FAQ, Glossary, My Morning, or a public affirmation is wrong | [Audio/website issues](https://github.com/ocfproject-org/open-consciousness-functions-audio/issues) · [website localization guide](https://github.com/ocfproject-org/open-consciousness-functions-audio/blob/main/docs/localization/README.md) |
| An existing recording or its exact transcript has an error | [Audio/website issues](https://github.com/ocfproject-org/open-consciousness-functions-audio/issues) |

Not sure? Start with a Core translation correction and identify where you saw
the text. You can also use the [project contribution page](https://ocfproject.org/get-involved/)
to find the available feedback channels. You do not need to file the same
correction in three repositories.

A **translated guide or reading script is not a translated recording**. An
English recording still teaches its own English phrase. Changing the display
language does not alter the recording, its transcript, or a cue already learned
from it. Provisional translations are welcome to improve; official translated
audio and spoken-language approval are separate work.

## 2. Send a correction (no code required)

Open the correction issue above or copy this template into a contribution
message. Leave technical fields blank if you do not know them.

```text
Language / regional variety:
Where I saw it (page, app screen or public link):
Function or mode (if applicable):
Current word, phrase or sentence:
My suggested wording:
Why it is better / intended meaning:
Should this also change in other contexts? Which ones?
Optional: command ID, narration key, public version, pronunciation,
          related expressions, or a more natural alternative:
```

For example, a contributor may report: “In Brazilian Portuguese, use one form
when referring to a recording and a different form when referring to a live
recording action.” Give both words and one example sentence for each context.
This is more useful than a global find-and-replace rule, which can change a
command or reverse its meaning by accident.

For a cue, include the whole phrase if possible, not only the prefix. Distinguish
the command's purpose (activate, increase, decrease, release, recall, close or
cancel). On a two-mode function such as Nutricia, tell us which mode you mean.
A screenshot of public text can help identify the location; redact private
information first. Never attach personal recordings, logs, backups, journal
entries, private practice history or third-party transcripts.

## 3. Find the source files (for contributors editing code or text)

The English source is `en-US`. Each language has its own BCP-47 locale directory;
`es` is neutral Spanish, `pt-BR` is Brazilian Portuguese, `fr` is French,
`zh-Hans` is Simplified Chinese, and `hi` is Hindi.
All five have provisional Core function text; check the actual manifest and
locale list for their current status. A Core source merge, planned locale or
draft is not automatically available in a released app or website.

| Source location in Core | What to change |
| --- | --- |
| [`locales/en-US/`](../locales/en-US/manifest.yaml) | Canonical comparison source. Read it; do not alter it to accommodate a translation. |
| [`locales/es/`](../locales/es/manifest.yaml), [`locales/pt-BR/`](../locales/pt-BR/manifest.yaml), [`locales/fr/`](../locales/fr/manifest.yaml), [`locales/zh-Hans/`](../locales/zh-Hans/manifest.yaml), [`locales/hi/`](../locales/hi/manifest.yaml), or `locales/<tag>/` | Target-language canonical resources and locale manifest. |
| `locales/<tag>/OCF-*.yaml` | One complete function resource: title, description, display cue, spoken cue, command roles, guidance, ordered procedures, lifecycle, function narration and related metadata. |
| `locales/<tag>/narration.yaml`, `functions.yaml` | Shared or generic spoken narration keys, not a duplicate function definition. |
| `locales/<tag>/shared-commands.yaml`, `shared-ui.yaml` and `ui.yaml` where present | Shared command/UI text and Core operator-facing messages. |
| `locales/<tag>/preparation-learning*.yaml`, `ordered-preparation-*.yaml`, `optional-preparation-*.yaml`, `relaxation-*.yaml`, `hplus-*.yaml`, `shared-session-*.yaml` | Shared preparation, relaxation, Focus-state, waking/return and revision-specific narration. Edit the owning resource, once. |
| `docs/locale-conventions/` ([Spanish](locale-conventions/es.yaml), [Brazilian Portuguese](locale-conventions/pt-BR.yaml), [French](locale-conventions/fr.yaml), [Simplified Chinese](locale-conventions/zh-Hans.yaml), [Hindi](locale-conventions/hi.yaml)) | Document the native-language cue-prefix and pronunciation convention, complete example phrases and approved exceptions by command ID. |
| `locales/<tag>/manifest.yaml` | Resource membership, language tag, status, source provenance and selected revisions; not a substitute for translated content. |

For instance, the English Comfort resource is
[`locales/en-US/OCF-BOD-003-Comfort.yaml`](../locales/en-US/OCF-BOD-003-Comfort.yaml).
Find its counterpart by the same function ID in the destination locale.
Each function has explicit `activation.display_cue` and
`activation.spoken_cue` fields, plus any secondary commands. A cue belongs to
its command ID; do not derive it from the title or an English prefix. Refer to
the [locale authoring reference](../locales/README.md) and
[per-locale format contract](PER_LOCALE_FUNCTION_AUTHORITY.md) for field rules.

The reusable public affirmation library belongs to the
[Audio/website repository](https://github.com/ocfproject-org/open-consciousness-functions-audio/blob/main/docs/localization/README.md);
Core owns the session-specific affirmation narration and symbolic references
that occur in its own resources. The native App owns its UI translations and
consumes derived Core and Audio text. Correct the source rather than editing
a generated app, site index, export, or second cue dictionary by hand.

## 4. Submit a translation or correction through a pull request

1. Start from a clean checkout of the appropriate repository and create a
   feature branch. Record the exact English source revision, destination
   locale, and affected files/IDs. For an existing translation, review the
   surrounding wording and the current command's role before editing.
2. Update only the requested target locale's authoritative resource. For a
   terminology correction, identify all relevant occurrences across the
   function guides, narration, shared text and client-specific wording; review
   context rather than blindly replacing every matching string. Preserve
   function, command, narration and resource IDs, variables/placeholders,
   template bindings, scope, ordering, deliberate repeats, and explicit
   negation. Do not reinterpret or add steps, claims or behaviors.
3. Keep source provenance accurate. Record the suggested correction and why,
   unresolved wording, and exactly which files or resources were checked. A
   machine-assisted draft stays provisional (`draft` or `machine` as
   applicable); do not change reviewed status just to pass a test. Established
   learned cues and approved English wording require separate review before
   any change. A target-language correction is not authority to edit English.
4. For a new locale, **first** document a natural native cue prefix and how to
   pronounce it in `docs/locale-conventions/<tag>.yaml`. Test the whole phrases
   across command roles; Spanish `Activa` (ac-TI-va), Brazilian Portuguese
   `Ative` (a-TI-ve), French `Active` (/ak.tiv/, ahk-teev, final e silent)
   Simplified Chinese `启动` (Mandarin qǐ dòng), and Hindi `सक्रिय करें`
   (sakriy karẽ) are existing provisional conventions, not universal rules.
   Then author the complete translation batch: all function titles/guides,
   display and spoken cues, all session text, shared preparation and closing
   sections, and the related public affirmation and client copy in their owning
   repositories. Do not fill missing spoken entries with English. Use the
   [bulk translation worklist and materializer](BULK_LOCALE_SESSIONS.md) to
   preserve all identifiers, exact sources and translation coverage.
5. After the relevant batch is complete, validate the locale and run the
   appropriate regression tests. Regenerate derived source projections where
   applicable using their established tools; do not modify their hashes or
   manifests just to conceal a mismatch. Open the PR with the issue link,
   source revision, locale, corrected passages/IDs, review status, tests passed
   and anything not verified. Review the actual diff before submitting.

### Validation commands

From the Core repository root, using the development environment documented
in [Contributing](../CONTRIBUTING.md), run the following (replace `es` with
your target locale):

```bash
python scripts/ocf.py locale list
python scripts/ocf.py locale validate --locale es
python scripts/ocf.py locale coverage --locale es
python scripts/ocf.py validate --all
python scripts/ocf.py build-index --check
python scripts/ocf.py audio plan --all --locale en-US --check
```

If target-locale edits affect generated artifacts, follow
[canonical editing](CANONICAL_EDITING.md) to regenerate them and rerun their
freshness checks. Compare English resources, generated English outputs and
session-plan behavior against the clean baseline; equality only inside a
translation file is not sufficient. Run the targeted locale/authority tests
and the normal CI requirements; for example:

```bash
python -m pytest tests/test_locale.py tests/test_locale_pack_contracts.py tests/test_locale_session_worklist.py
```

The coverage output may distinguish authored drafts from effective spoken
manifest resources. Do not register an unreviewed spoken resource just to
remove a coverage warning. Validation checks structure, references and
completeness, not natural language accuracy.

The [text preview workflow](LOCALE_PREVIEW_WORKFLOW.md#text-preview-export-for-app-and-website-contributors)
produces exact provisional, non-audio previews; downstream app and site
projection and compatibility tests must also pass. A correction for a
published recording must retain the recording's original language and exact
identity. A technically valid provisional text improvement can be considered
for a preview after the established gates without claiming native-speaker
review. Marking content reviewed, admitting it to strict speech, releasing
audio, and publishing or enabling client content all require their own
applicable checks and approvals.

## 5. Copyable AI prompt for word fixes

AI is optional. You can write a correction by hand, or copy the prompt below
into a coding assistant that has access to the public OCF repositories. Fill
in the fields you know. A maintainer can use the same prompt after receiving
a correction list from a fluent speaker.

```text
Help me prepare an OCF translation-only correction.

Target language and locale tag: [e.g. Portuguese, pt-BR]
Public English source / revision: [URL or commit, if known]
Affected surface/function/mode: [page, app, function ID or name]
Known command ID / narration key / file path: [optional]

Corrections (repeat for each term or phrase):
- Current wording: [...]
- Proposed wording: [...]
- Intended meaning and context: [...]
- When NOT to substitute it: [...]
- Pronunciation or regional alternative: [optional]

Read the repository contribution and locale conventions first. Locate the
authoritative target-locale files by stable function/command/resource IDs and
compare the surrounding passages against the existing English source.
Keep the English words and behavior unchanged.

Find other contextually related occurrences, including full guides,
spoken/display cues, sessions and shared preparation/return text. Distinguish
a cue taught in an existing recording from a new provisional practice text.
Propose complete natural target-language phrases and explain each affected
context; do not perform a mechanical global replacement. If adding a new
locale, settle its cue prefix and pronunciation first, then finish the whole
translation batch, including shared sections and the public affirmation and
client text in their owning repositories.

Preserve structure, IDs, variables, symbolic references, exact command roles,
ordering, repetitions and meaning. Preserve original recording metadata,
learned cues, user text and published audio; do not generate audio or mark
a draft reviewed. Do not add unsupported claims or material from private or
copyrighted reference recordings. List uncertain cases explicitly.

Return:
1. Exact proposed changes, with repo/file/ID and before/after wording.
2. Other affected occurrences and any cases intentionally left unchanged.
3. Validation/regression commands and results if you ran them; distinguish
   source validation from language review and actual client testing.
4. Anything still missing or needing review.

Do not merge, publish, or enable a locale without the applicable project
gates. Keep all machine-generated or unverified wording provisional.
```

The prompt is intended to save effort, not replace a speaker's judgment.
A short correction report is just as welcome as a complete PR.
