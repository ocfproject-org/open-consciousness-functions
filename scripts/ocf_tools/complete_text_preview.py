"""Assemble one default session's exact localized text, never an audio plan."""

from __future__ import annotations

import argparse
import json
from collections import Counter

from .complete_session import build_complete_session_plan
from .cue_templates import scan, validate_contract
from .function_text_preview import preview_function
from .paths import REPO_ROOT
from .shared_state_text_preview import _STATE_FILE, _WITHHELD, _preview_state_text
from .shared_text_preview import _CONTROL, _document, _preview_shared
from .utils import OCFError

_TEMPLATE = "OCF-TPL-SESSION-HPLUS-LOCKED-007"
_NATIVE_TEMPLATE = "OCF-TPL-SESSION-HPLUS-LOCKED-008"
_REVISION = "OCF-SHARED-SESSION-003"
_SHARED = {
    _STATE_FILE: _REVISION,
    "relaxation-long-002.yaml": _REVISION,
    "hplus-shared-session-002.yaml": None,
    "hplus-waking-return.yaml": None,
    "ordered-preparation-001.yaml": None,
    "relaxation-short-001.yaml": None,
    "optional-preparation-003.yaml": None,
}


_ENERGY_BALL_RETURN = frozenset(
    "hplus.function.ocf-exp-007." + suffix
    for suffix in (
        "waking-descent",
        "waking-ten",
        "waking-count-to-one",
        "waking-alert",
        "waking-reorient",
    )
)


def _supplemental_keys(function_id):
    return _ENERGY_BALL_RETURN if function_id == "OCF-EXP-007" else frozenset()


def _supplemental_text(locale, filename, function_id, selected):
    """Review the function-owned return only for a validated plan's exact keys."""
    locales = REPO_ROOT / "locales"
    _, original = _document(locales / "en-US" / filename, root=locales)
    _, draft = _document(locales / locale / filename, root=locales)
    if not selected <= _supplemental_keys(function_id):
        raise OCFError("unexpected supplemental function resource")
    if (
        original.get("function_id") != function_id
        or draft.get("function_id") != function_id
        or original.get("locale") != "en-US"
        or draft.get("locale") != locale
        or original.get("domain") != "function"
        or draft.get("domain") != "function"
    ):
        raise OCFError("supplemental function owner changed")
    result = {}
    for key in selected:
        source = original["entries"][key]
        candidate = draft["entries"].get(key, {})
        text = candidate.get("text")
        if (
            source.get("status") != "reviewed"
            or candidate != source | {"status": "draft", "text": text}
            or not isinstance(text, str)
            or not text.strip()
            or _CONTROL.search(text)
            or text == source["text"]
            or source.get("cue_template") is not None
            or source.get("variables")
        ):
            raise OCFError(f"{key}: invalid exact function supplement")
        result[key] = {"key": key, "text": text}
    return result


def _canonical_events(plan, template, function_id, function_file, own):
    """Bind a complete ordered plan to exact canonical resource owners."""
    canonical = plan["template_plan"]
    if (
        canonical.get("narration_revision") != _REVISION
        or plan["template"]["id"] != template
        or plan["function_id"] != function_id
        or plan["locale"] != "en-US"
    ):
        raise OCFError("the default preview template revision or source changed")
    resources = {row["id"]: row for row in plan["narration_resources"]}
    if len(resources) != len(plan["narration_resources"]):
        raise OCFError("canonical narration event IDs are ambiguous")

    locales = REPO_ROOT / "locales"
    canonical_root = locales / "en-US"
    _, manifest = _document(canonical_root / "manifest.yaml", root=locales)
    documents = {}
    selected = {}
    ordered = []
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
            if source.get("locale") != "en-US" or key in _WITHHELD:
                raise OCFError(f"{event_id}: unavailable or noncanonical selected narration")
            used.add(event_id)
            filename = source.get("resource_file")
            is_own = filename == function_file and key in (
                own.keys() | _supplemental_keys(function_id)
            )
            if event.get("slot_ref") and not is_own:
                raise OCFError(f"{event_id}: wrong function narration owner")
            if is_own:
                domain, revision = "function", None
            elif filename in _SHARED:
                domain, revision = "narration", _SHARED[filename]
            else:
                raise OCFError(f"{event_id}: no allowed exact draft resource")
            if filename not in documents:
                matches = [
                    row
                    for row in manifest["resources"]
                    if row["file"] == filename
                    and row["domain"] == domain
                    and row.get("revision") == revision
                ]
                if len(matches) != 1:
                    raise OCFError(f"{event_id}: wrong canonical resource revision or owner")
                _, document = _document(canonical_root / filename, root=locales)
                if (
                    document.get("locale") != "en-US"
                    or document.get("domain") != domain
                    or (is_own and document.get("function_id") != function_id)
                ):
                    raise OCFError(f"{event_id}: wrong canonical resource owner")
                documents[filename] = document
            original = documents[filename]["entries"].get(key)
            if not isinstance(original, dict) or original.get("version") != source.get("version"):
                raise OCFError(f"{event_id}: canonical narration version or key changed")
            if event.get("variables"):
                raise OCFError(f"{event_id}: unresolved narration variables")
            if not is_own:
                keys = selected.setdefault(filename, [])
                if key not in keys:
                    keys.append(key)
            ordered.append((event_id, section["id"], key, filename, is_own))

    if [row[0] for row in ordered] != list(resources):
        raise OCFError("preview did not cover all canonical narration events in order")
    return ordered, selected


def preview_complete_text(locale, function_id, *, template=_TEMPLATE):
    """Map canonical event identities to exact drafts; never return English speech.

    Only default plans are exposed. There is no caller-selectable resource/key
    subset or named affirmation option on this text-only review interface.
    """
    if template not in {_TEMPLATE, _NATIVE_TEMPLATE}:
        raise OCFError("unsupported complete text preview template")
    function = preview_function(locale, function_id)
    plan = build_complete_session_plan(function_id, locale="en-US", template=template)
    return _preview_complete_plan(locale, function_id, function, plan, template)


def _optional_symbols(locale, key, source, draft):
    """Resolve only the canonical optional preparation's external command identities."""
    contract = source["cue_template"]
    owner, identity = validate_contract(contract)
    if owner != "shared_resource" or identity != key or not contract.get("external_commands"):
        raise OCFError(f"{key}: invalid optional preparation cue authority")
    pieces = scan(draft["text"])
    symbols = Counter(row["symbol"] for row in pieces if "symbol" in row)
    canonical = Counter(row["symbol"] for row in scan(source["text"]) if "symbol" in row)
    if symbols != canonical or set(symbols) != set(contract["allowed"]):
        raise OCFError(f"{key}: changed optional preparation cue identities")
    output, references = [], []
    for piece in pieces:
        if "text" in piece:
            output.append(piece["text"])
            continue
        symbol = piece["symbol"]
        command_id = symbol.removeprefix("cue.id.")
        function_id = contract["external_commands"].get(command_id)
        if not symbol.startswith("cue.id.") or not function_id:
            raise OCFError(f"{key}: undeclared optional preparation command")
        function = preview_function(locale, function_id)
        matches = [row for row in function["guide"]["commands"] if row["id"] == command_id]
        if len(matches) != 1 or any(c in matches[0]["spoken_cue"] for c in "{}"):
            raise OCFError(f"{key}: ambiguous or unresolved optional preparation command")
        output.append(matches[0]["spoken_cue"])
        references.append({"symbol": symbol, "id": command_id})
    return "".join(output), references


def _preview_complete_plan(locale, function_id, function, plan, template):
    """Project a single validated canonical plan without rebuilding it per locale."""
    if template not in {_TEMPLATE, _NATIVE_TEMPLATE}:
        raise OCFError("unsupported complete text preview template")
    if function["function_id"] != function_id or function["locale"] != locale:
        raise OCFError("preview function identity or locale mismatch")
    own = {row["key"]: row for row in function["script_sections"]}
    ordered, selected = _canonical_events(
        plan, template, function_id, function["source"]["file"], own
    )
    supplemental = {key for _, _, key, _, is_own in ordered if is_own and key not in own}
    if supplemental:
        own.update(
            _supplemental_text(locale, function["source"]["file"], function_id, supplemental)
        )
    sources = {"function": function["source"]}
    shared_text = {}
    for filename, keys in selected.items():
        revision = _SHARED[filename]
        if filename == _STATE_FILE:
            preview = _preview_state_text(locale, filename, revision, selected_keys=tuple(keys))
        elif filename == "optional-preparation-003.yaml":
            preview = _preview_shared(
                locale,
                filename,
                revision=revision,
                selected_keys=tuple(keys),
                symbolic_resolver=lambda key, source, draft: _optional_symbols(
                    locale, key, source, draft
                ),
            )
        else:
            preview = _preview_shared(
                locale, filename, revision=revision, selected_keys=tuple(keys)
            )
        if (
            preview["locale"] != locale
            or preview["production_authorized"] is not False
            or preview["official_audio_available"] is not False
            or [row["key"] for row in preview["entries"]] != keys
        ):
            raise OCFError("preview reader returned a different resource selection")
        shared_text[filename] = {row["key"]: row for row in preview["entries"]}
        sources[filename] = preview["source"]

    events = []
    for event_id, section, key, filename, is_own in ordered:
        row = own.get(key) if is_own else shared_text[filename].get(key)
        if row is None or row.get("variables"):
            raise OCFError(f"{event_id}: missing draft text or unresolved variables")
        events.append(
            {
                "id": event_id,
                "section": section,
                "key": key,
                "source": "function" if is_own else filename,
                "text": row["text"],
                "state_cues": row.get("references", []),
            }
        )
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
