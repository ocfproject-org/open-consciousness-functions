# Brazilian Portuguese cue preflight

**Provisional authoring only, not native-speaker review or permission to render or release.**
The convention is the complete Brazilian Portuguese phrase beginning with the
word **Ative**. Display text may be uppercase; spoken text uses ordinary
Portuguese capitalization. The prefix identifies a cue, but does not identify
its function or action. Never activate or select from a prefix, partial match,
or a translated title alone.

**Why Ative:** “Ative” is a natural written instruction in the polite or neutral
`você` register. “Mais” alone signals addition and gives the wrong expectation
for less, close or cancel; “Ativar” reads more like a menu label. State what is
being activated, even when that action is a closing or cancellation routine.
Use distinct content words rather than a lone negation, a homophone, or only a
change in emphasis. Avoid combining an English prefix with Portuguese wording.

Stress **TI** in *a-TI-ve*; in much of Brazil it sounds approximately
/aˈtʃivi/, with other regional pronunciations also natural. Say the words
smoothly as one phrase. For the mirrored Nutricia commands, stress *mai-OR*
versus *me-NOR* and keep both nouns (*aproveitamento*, *retenção*) audible.
For Focus Eleven, say *ON-ze* as a word, not the digits separately. These are
reading notes, not pronunciation or speech-recognition evidence.

| Stable source identity | Role | Complete Brazilian Portuguese wording |
| --- | --- | --- |
| `OCF-CMD-FND-004-PRIMARY` | Ordinary activation | Ative o relaxamento |
| `OCF-CMD-BOD-010-PRIMARY` | Increase / principal mode | Ative o modo de maior aproveitamento |
| `OCF-CMD-BOD-010-FOOD-LESS` | Decrease / alternate mode | Ative o modo de menor retenção |
| `OCF-CMD-FND-006-PRIMARY` | Standalone Release | Ative a liberação |
| `OCF-CMD-EXP-002-RELEASE` | Place Insulate on hold | Ative a pausa do isolamento |
| `OCF-CMD-EXP-002-CANCEL` | End current Insulate adjustment | Ative o cancelamento do ajuste de isolamento |
| `OCF-CMD-COG-006-PRIMARY` | Standalone voluntary recall | Ative a lembrança |
| `OCF-CMD-COG-004-RECALL` | Retrieve information from Imprint | Ative a recuperação do registro |
| `OCF-CMD-COG-003-CLOSED` | Close Contemplation | Ative o encerramento da contemplação |
| `hplus.shared.state-cue.access-open` | Open the Focus Eleven channel | Ative a abertura do canal do Foco Onze |
| `hplus.shared.state-cue.access-close` | Close the Focus Eleven channel | Ative o fechamento do canal do Foco Onze |
| `OCF-CMD-FND-001-ACCESS-CLOSE` | Function-owned binding to the same channel-close action | Ative o fechamento do canal do Foco Onze |

The two Nutricia examples preserve the present Portuguese draft verbatim. The
Recall activation matches its accompanying Portuguese draft. Other examples
are proposed wording only and do not add or modify active bindings. The
function-owned channel-close cue and the shared channel-close cue intentionally
name the same action, but retain separate source identities. Neither closes
Contemplation and neither is a generic alertness or waking cue.

For human review, read each phrase aloud normally and quietly, then ask a
different Brazilian Portuguese speaker to match the complete phrase to the
intended action without seeing the table. Review paired contrasts especially:
major/minor mode, pause/cancel, general recall/Imprint retrieval, and channel
open/close. Flag ambiguous pairs and any unnatural spoken phrasing; revise whole
phrases under the same IDs. Leave missing cues unavailable in language-specific
previews rather than falling back to English. Keep legacy strings and IDs
separate from active localized commands.
