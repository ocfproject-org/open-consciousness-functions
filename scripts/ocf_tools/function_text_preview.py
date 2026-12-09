"""Opt-in localized text for human review and personal voice recording only."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from .cue_templates import CueTemplateError, expand, value
from .function_catalog import completeness, structural_contract
from .locale import CANONICAL_LOCALE, LocaleCatalog, normalize_tag
from .utils import OCFError


def _complete_draft(function_id, locale, pack, canonical):
    source = canonical.localized_functions.get(function_id)
    draft = pack.localized_functions.get(function_id)
    if (
        not source
        or not draft
        or draft["locale"] != locale
        or draft["function_id"] != function_id
        or source["function_id"] != function_id
    ):
        raise OCFError(f"{function_id}: exact {locale} function draft is missing")
    if (
        draft["localization"]["status"] != "needs-review"
        or draft["audio"]["script_status"] != "draft"
        or completeness(draft, source) != {"status": "needs-review", "missing": []}
        or structural_contract(draft) != structural_contract(source)
    ):
        raise OCFError(f"{function_id}: a complete compatible draft is required")
    return draft


def preview_function(locale, function_id, *, catalog=None):
    """Return no media, timeline, timing or renderer input; never fall back."""
    if locale == CANONICAL_LOCALE or locale != normalize_tag(locale):
        raise OCFError("an exact non-English locale tag is required")
    catalog = catalog or LocaleCatalog()
    if catalog.problems:
        raise OCFError("locale catalog contains validation problems")
    pack = catalog.require(locale)
    canonical = catalog.require(CANONICAL_LOCALE)
    draft = _complete_draft(function_id, locale, pack, canonical)

    def preview_value(owner, selector):
        # expand() validates both contracts and pins the canonical symbol target
        # before this resolver can inspect a separate exact-locale function draft.
        target = _complete_draft(owner.id, locale, pack, canonical)
        if selector != "function.title":
            text, provenance = value(owner, selector, locale, catalog, draft_review=True)
            return text, provenance | {"function_id": owner.id}
        key = owner.documentation.get("title_key")
        if not key:
            raise CueTemplateError(f"{owner.id}: missing localized title binding")
        entry, resolution = catalog.raw_resource(key, locale, domain="ui", fallback=False)
        if (
            resolution.origin_locale != locale
            or entry.locale != locale
            or entry.status != "draft"
            or target["title"]["status"] != "draft"
            or entry.text != target["title"]["text"]
            or entry.cue_template is not None
            or entry.variables
        ):
            raise CueTemplateError(f"{owner.id}: invalid exact localized draft title")
        return entry.text, {
            "key": key,
            "locale": locale,
            "function_id": owner.id,
            "status": "draft",
            "production_authorized": False,
        }

    commands = []
    for row in [draft["activation"], *draft.get("secondary_commands", [])]:
        if (
            row["control"].get("availability", "active") != "active"
            or row["role"] == "legacy-alias"
        ):
            continue
        display = row.get("display_cue", {}).get("text")
        spoken = row.get("spoken_cue", {}).get("text")
        if not display or not spoken:
            raise OCFError(
                f"{row['command_id']}: explicit non-empty display and spoken cues required"
            )
        commands.append(
            {
                "id": row["command_id"],
                "role": row["role"],
                "display_cue": display,
                "spoken_cue": spoken,
                "label": row["label"]["text"],
                "explanation": row["explanation"]["text"],
                "usage": row["usage"]["text"],
                "steps": [
                    {"id": step["id"], "text": step["instruction"]["text"]}
                    for step in row["procedure_steps"]
                ],
            }
        )

    sections = []
    for binding in draft["narration"]["sequence"]:
        key, role = binding["key"], binding["role"]
        entry = pack.get(key)
        if entry is None or entry.locale != locale or entry.status != "draft":
            raise OCFError(f"{key}: exact localized draft narration is required")
        if entry.variables:
            raise OCFError(f"{key}: preview cannot resolve runtime variables")
        if entry.cue_template is None:
            text = entry.text
        else:
            text, references = expand(
                entry, locale, catalog, draft_review=True,
                _function_text_preview_value=preview_value,
            )
            if any(
                (row["provenance"].get("spoken_locale") or row["provenance"].get("locale"))
                != locale
                or row["provenance"].get("production_authorized")
                or (
                    row["provenance"].get("external")
                    and row["provenance"].get("production_authorized") is not False
                )
                for row in references
            ):
                raise OCFError(f"{key}: preview requires exact-locale function-owned wording")
        if not text.strip():
            raise OCFError(f"{key}: empty narration")
        sections.append(
            {"key": key, "role": role, "repetitions": binding["repetitions"], "text": text}
        )

    filename = pack.localized_function_files[function_id]
    return {
        "schema": "ocf-function-text-preview/v1",
        "status": "provisional",
        "scope": "function-sections-only",
        "production_authorized": False,
        "official_audio_available": False,
        "locale": locale,
        "function_id": function_id,
        "source": {
            "file": filename,
            "sha256": hashlib.sha256((Path(pack.path) / filename).read_bytes()).hexdigest(),
        },
        "guide": {
            "title": draft["title"]["text"],
            "description": draft["description"]["text"],
            "commands": commands,
            "uses": [row["text"] for row in draft.get("common_uses", [])],
            "trigger_conditions": draft["lifecycle"]["trigger_conditions"],
            "safety_notes": draft["safety"]["notes"],
            "related_functions": [
                {"id": row["function_id"], "text": row["description"]["text"]}
                for group in draft["relationships"].values()
                for row in group
            ],
        },
        "script_sections": sections,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("locale")
    parser.add_argument("function_id")
    args = parser.parse_args(argv)
    try:
        result = preview_function(args.locale, args.function_id)
    except (OCFError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
