# Locale packs

New translator? Start with [Help translate OCF](../docs/TRANSLATION_CONTRIBUTING.md)
for the no-code correction form, file map, complete workflow and AI prompt.

Each locale is one directory holding a manifest and one or more resource files:

```text
locales/
  en-US/
    manifest.yaml
    ui.yaml            operator- and player-facing strings
    narration.yaml     listener-facing spoken narration
    functions.yaml     shared generic function narration templates, when present
    OCF-XXX-000-Name.yaml
                       one complete function definition (domain: function)
  es/
    ...
```

`en-US` is the canonical locale: new narration keys are authored there first,
and every other pack is filled from it. That is why English is *data* here too,
not a special case baked into the code.

Listener resources follow [the narration standard](../docs/NARRATION_STANDARD.md).
Translations preserve intent, autonomy, cue associations and pacing, using
natural target-language phrasing rather than word-for-word English syntax.
Canonical commands remain metadata and are never automatically translated.

Complete function resources (`domain: function`) own a function's localized
title, description, cues, ordered instructions, lifecycle, classification,
narration sequence and readable narration together. They are discovered from the
manifest and validated against the canonical en-US structural contract. A
partial locale reports missing sections; it never inherits English speech. See
[per-locale function authority](../docs/PER_LOCALE_FUNCTION_AUTHORITY.md).

## Adding a language

1. Decide and document a natural native-language cue prefix and its
   pronunciation before translating. See the [cue-prefix convention](../docs/LOCALE_PREVIEW_WORKFLOW.md#choosing-a-consistent-cue-prefix).
2. Create a locale manifest with its BCP-47 tag, language name, draft
   status, en-US source locale/version, and pinned source commit in the
   authoring record. Preserve IDs, roles, narration order, and symbolic
   references when creating localized resources.
3. Translate the whole batch: full display and spoken cues, guides,
   complete sessions, shared sections, and affirmations. Record missing
   translations honestly; never copy English into an untranslated spoken
   entry or change existing English wording to suit a translation.
4. Once the batch is complete, run `ocf locale validate --locale <tag>`,
   `ocf locale coverage --locale <tag>`, and the structural and regression
   checks. Check unchanged English wording and behavior and the absence
   of spoken fallback. See the [translation preview workflow](../docs/LOCALE_PREVIEW_WORKFLOW.md).
5. Keep the locale marked as a draft until review requirements are met.
   A translated guide or valid session plan does not publish a recording.

## Manifest

| Field                              | Meaning                                                   |
| ---------------------------------- | --------------------------------------------------------- |
| `locale`                           | BCP-47 tag, e.g. `en-US`, `es`, `zh-Hans-CN`               |
| `language_name`                    | Endonym shown to operators                                |
| `direction`                        | `ltr` or `rtl`                                            |
| `status`                           | `canonical`, `draft`, `machine`, `reviewed`               |
| `semantic_version`                 | Semver for the *meaning* of the keys (see below)          |
| `translation`                      | Source locale/version, translator, review date, notes     |
| `resources[]`                      | `file`, `domain` (`ui`, `narration`, or `function`), `description` |
| `plural_rules`                     | Optional CLDR-style overrides for this language           |

## Entries

An entry is either a plain string (when the message has no variables, status, or
pronunciation to record) or a mapping:

```yaml
entries:
  session.focus-cycle.opener: "Welcome to the Open Consciousness attention function."

  function.repetition.count:
    text: "{count, plural, one {# repetition} other {# repetitions}}"
    variables: [count]
    status: machine
    version: "1.0.0"
    pronunciation:
      repetition:
        espeak-ng: "[[r E p @ t I S @ n]]"
    notes: "Translator: check the stress on the second syllable."
```

Keys are lowercase dotted kebab-case. Author them for what the line *does*, not
for what it says — `session.focus-cycle.tenth-state.enter`, not
`now-we-enter-the-tenth-state`.

### Message syntax

A documented subset of ICU MessageFormat:

| Syntax                             | Use                                       |
| ---------------------------------- | ----------------------------------------- |
| `{name}`                           | Substitute a variable                     |
| `{n, plural, one {…} other {…}}`   | Select a whole branch by plural category  |
| `{n, selectordinal, one {…} other {…}}` | Ordinals (1st, 2nd, 3rd)             |
| `{n, select, female {…} other {…}}`| Select a branch by an exact value         |
| `#`                                | The plural value, minus `offset:`        |
| `'{'`                              | Quote a literal brace                     |
| `\#`                               | A literal `#`                             |

Branches are always whole sentences. Word order, punctuation, and gender all
come from the message; the runtime never assembles a sentence from fragments,
because that is how languages with different word order get mangled.

Optional `requires_events` lists semantic identities needed by the resource.
Optional `required_pronunciation` lists tokens (or variable names resolving to
tokens) whose pronunciation metadata must be usable by the chosen backend.
Translations preserve these contracts. Hints replace tokens in **TTS input
only**; visible text and activation command metadata are never rewritten.
Pronunciation comes from the resource that actually supplied the text, including
regional-parent and explicitly allowed fallback resources.

For testing a translated composition, resolve it strictly, choose an appropriate
voice/model, render, then export subtitles with the generated render manifest.
End-dependent anchors follow actual localized duration; fixed conflicts fail
instead of truncating speech. See [semantic sessions](../docs/SEMANTIC_SESSIONS.md).

`variables` must list exactly what the message uses. A mismatch is an error, not
a warning: it is the difference between a translated line and a line with a
stray `{count}` still in it.

## Versioning

- **Cosmetic** rewording (punctuation, capitalisation, a word that means the
  same thing): keep `semantic_version` unchanged and update the entry
  `version`. No translation goes stale.
- **Semantic** change — the meaning of a key changes, or a variable is added or
  removed: bump the major entry and pack `semantic_version`. Packs built from an older source major are
  reported as stale by `ocf locale validate` until they record the new version.

## Fallback

Resolution walks the BCP-47 chain: `es-MX` → `es` → `en-US`.

- **UI text** may fall all the way to `en-US`. A missing label is not worth
  blocking a release.
- **Spoken narration** never falls back to `en-US` unless you pass the explicit
  override (`--no-strict`, `--allow-fallback`). A missing spoken line is a
  pre-render error, because the alternative is a translated session with an
  English sentence in the middle of it.

The `es`, `pt-BR`, `fr`, `zh-Hans` and `hi` manifests each contain the same
59 canonical function identities as `en-US`, with provisional guide, cue and
function script text. Their locale status is `machine`, not native-speaker-reviewed.
See the [localization status and cue conventions](../docs/LOCALIZATION.md) and
[translation contribution guide](../docs/TRANSLATION_CONTRIBUTING.md).
The Spanish illustrative UI and shared narration fixtures remain separately
labeled in its manifest. A full authored function inventory does not establish
shared spoken-resource admission, native-speaker review or translated audio.
See [bulk session previews](../docs/BULK_LOCALE_SESSIONS.md) for shared-resource
coverage and draft inspection.

## Generated locales

`ocf locale pseudo --from en-US` builds an accented pseudo-locale. It is
generated in memory or written to a scratch directory and is never committed:
its job is to make untranslated strings and truncation problems obvious during
review.
