"""Assemble one default session's exact localized text, never an audio plan."""

from __future__ import annotations

import argparse
import json

from .complete_session import build_complete_session_plan
from .function_text_preview import preview_function
from .paths import REPO_ROOT
from .shared_state_text_preview import preview_state_text
from .shared_text_preview import preview_shared
from .utils import OCFError

_TEMPLATE = "OCF-TPL-SESSION-HPLUS-LOCKED-007"
_NATIVE_TEMPLATE = "OCF-TPL-SESSION-HPLUS-LOCKED-008"
_REVISION = "OCF-SHARED-SESSION-003"
_SHARED = {
    "shared-session-003.yaml": _REVISION,
    "relaxation-long-002.yaml": _REVISION,
    "hplus-shared-session-002.yaml": None,
    "hplus-waking-return.yaml": None,
    "ordered-preparation-001.yaml": None,
    "relaxation-short-001.yaml": None,
}


def preview_complete_text(locale, function_id, *, template=_TEMPLATE):
    """Map canonical event identities to exact drafts; never return English speech."""
    if template not in {_TEMPLATE, _NATIVE_TEMPLATE}:
        raise OCFError("unsupported complete text preview template")
    function = preview_function(locale, function_id)
    plan = build_complete_session_plan(function_id, locale="en-US", template=template)
    canonical = plan["template_plan"]
    if canonical.get("narration_revision") != _REVISION:
        raise OCFError("the default preview template revision changed")
    resources = {row["id"]: row for row in plan["narration_resources"]}
    if len(resources) != len(plan["narration_resources"]):
        raise OCFError("canonical narration event IDs are ambiguous")
    own = {row["key"]: row for row in function["script_sections"]}
    sources = {"function": function["source"]}
    shared_text = {}
    events = []
    used = set()
    for section in canonical["sections"]:
        for event in section["timeline"]:
            event_id, key = event["id"], event.get("narration_key")
            if not key:
                if event.get("text") or event.get("narration_required"):
                    raise OCFError(f"{event_id}: narration has no canonical resource")
                continue
            source = resources.get(event_id)
            if source is None or source.get("key") != key or event_id in used:
                raise OCFError(f"{event_id}: ambiguous or missing canonical narration")
            used.add(event_id)
            references = []
            if event.get("slot_ref"):
                row = own.get(key)
                if row is None:
                    raise OCFError(f"{event_id}: exact function draft text is missing")
                text = row["text"]
                source_id = "function"
            else:
                filename = source.get("resource_file")
                if filename not in _SHARED:
                    raise OCFError(f"{event_id}: no allowed shared draft resource")
                if filename not in shared_text:
                    revision = _SHARED[filename]
                    if filename == "shared-session-003.yaml":
                        preview = preview_state_text(locale, filename, revision)
                    else:
                        keys = None
                        if filename == "ordered-preparation-001.yaml":
                            keys = {
                                record["key"]
                                for record in resources.values()
                                if record.get("resource_file") == filename
                            }
                        preview = preview_shared(
                            locale, filename, revision=revision, keys=keys, root=REPO_ROOT
                        )
                    shared_text[filename] = {row["key"]: row for row in preview["entries"]}
                    sources[filename] = preview["source"]
                row = shared_text[filename].get(key)
                if row is None or row.get("variables"):
                    raise OCFError(f"{event_id}: missing shared text or unresolved variables")
                text = row["text"]
                references = row.get("references", [])
                source_id = filename
            events.append(
                {
                    "id": event_id,
                    "section": section["id"],
                    "key": key,
                    "source": source_id,
                    "text": text,
                    "state_cues": references,
                }
            )
    if used != resources.keys():
        raise OCFError("preview did not cover all canonical narration events")
    return {
        "schema": "ocf-complete-session-text-preview/v1",
        "status": "provisional",
        "locale": locale,
        "function_id": function_id,
        "scope": "default-narration-text-only",
        "production_authorized": False,
        "official_audio_available": False,
        "template": {
            "id": template,
            "version": plan["template"]["version"],
            "revision": _REVISION,
        },
        "sources": sources,
        "events": events,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("locale")
    parser.add_argument("function_id")
    parser.add_argument("--template", choices=(_TEMPLATE, _NATIVE_TEMPLATE), default=_TEMPLATE)
    args = parser.parse_args(argv)
    try:
        result = preview_complete_text(args.locale, args.function_id, template=args.template)
    except (OCFError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
