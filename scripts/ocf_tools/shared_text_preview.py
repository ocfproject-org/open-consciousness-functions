"""Export an exact-locale shared text draft, never a playable session."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

import yaml

from .locale import CANONICAL_LOCALE, message_variables, normalize_tag
from .paths import REPO_ROOT
from .utils import OCFError, yaml_safe_load

_NAME = re.compile(r"[a-z][a-z0-9-]{0,95}\.yaml")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")

# Exact French localization can legitimately spell the count "Six." like
# English; the older numeric-only source markers must also stay digits.
# Keep this exception bound to the four canonical text identities, never
# accept arbitrary unchanged source text or a different locale.
_EXACT_UNCHANGED_DRAFT_NUMBERS = frozenset(
    {
        ("fr", "relaxation-short-001.yaml", "hplus.shared.relaxation.short.six", "Six."),
        ("fr", "preparation-learning.yaml", "focus.count.six", "Six."),
        ("fr", "hplus-focus10.yaml", "hplus.shared.focus10.enter", "10"),
        ("fr", "hplus-focus11-open.yaml", "hplus.shared.focus11.open", "11"),
    }
)


def _document(path, *, root):
    if not path.is_file() or path.resolve() != path or not path.is_relative_to(root):
        raise OCFError(f"{path.name}: exact locale source file required")
    with path.open("rb") as source:
        raw = source.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024:
        raise OCFError(f"{path.name}: preview source is too large")
    try:
        data = yaml_safe_load(raw.decode("utf-8"))
    except (UnicodeError, yaml.YAMLError) as exc:
        raise OCFError(f"{path.name}: unsafe preview source document") from exc
    if not isinstance(data, dict):
        raise OCFError(f"{path.name}: invalid preview source document")
    return raw, data


def preview_shared(locale, filename, *, revision=None, root=REPO_ROOT):
    """Verify a complete shared resource against the canonical structure.

    Drafts may be absent from the localized spoken manifest. This reader
    does not register them, render them, or resolve external symbolic cues.
    """
    return _preview_shared(locale, filename, revision=revision, root=root)


def _preview_shared(
    locale, filename, *, revision=None, selected_keys=None, root=REPO_ROOT, symbolic_resolver=None
):
    """Internal selection from a validated complete-session plan; full file remains strict."""
    if symbolic_resolver is not None and (
        filename != "optional-preparation-003.yaml" or selected_keys is None or revision is not None
    ):
        raise OCFError("symbolic preview requires exact selected optional preparation")
    if not locale or locale == CANONICAL_LOCALE or locale != normalize_tag(locale):
        raise OCFError("an exact non-English locale tag is required")
    if not isinstance(filename, str) or not _NAME.fullmatch(filename):
        raise OCFError("a canonical shared narration filename is required")
    locales = Path(root).resolve() / "locales"
    canonical = locales / CANONICAL_LOCALE
    _, manifest = _document(canonical / "manifest.yaml", root=locales)
    matches = [
        row
        for row in manifest["resources"]
        if row["file"] == filename
        and row["domain"] == "narration"
        and row.get("revision") == revision
    ]
    if len(matches) != 1:
        if revision is None:
            raise OCFError("select a non-revisioned canonical shared narration resource")
        raise OCFError(
            "select the exact primary revision of the canonical shared narration resource"
        )
    original_raw, original = _document(canonical / filename, root=locales)
    raw, draft = _document(locales / locale / filename, root=locales)
    if (
        original.get("locale") != CANONICAL_LOCALE
        or original.get("domain") != "narration"
        or draft.get("locale") != locale
        or draft.get("domain") != "narration"
        or draft.get("schema_version") != original.get("schema_version")
        or not isinstance(draft.get("entries"), dict)
        or tuple(draft["entries"]) != tuple(original["entries"])
        or not draft["entries"]
    ):
        raise OCFError("a complete exact-locale draft in source order is required")
    if selected_keys is not None:
        selected = set(selected_keys)
        if (
            not selected_keys
            or len(selected) != len(selected_keys)
            or not selected <= draft["entries"].keys()
        ):
            raise OCFError("selected narration keys must belong to the exact source")
    entries = []
    for key, entry in draft["entries"].items():
        source = original["entries"][key]
        if not isinstance(entry, dict) or entry.get("status") != "draft":
            raise OCFError(f"{key}: draft text required")
        for field in ("version", "timing", "variables", "cue_template"):
            if entry.get(field) != source.get(field):
                raise OCFError(f"{key}: draft changed source {field}")
        if selected_keys is not None and key not in selected_keys:
            continue
        if source.get("cue_template") is not None and symbolic_resolver is None:
            raise OCFError(f"{key}: symbolic cues are not available in shared text preview")
        text = entry.get("text")
        if not isinstance(text, str) or not text.strip() or _CONTROL.search(text):
            raise OCFError(f"{key}: invalid draft text")
        variables = source.get("variables", [])
        if source.get("cue_template") is None and set(message_variables(text)) != set(variables):
            raise OCFError(f"{key}: draft changed source variables")
        if (
            text == source.get("text")
            and not any(text == "{" + variable + "}" for variable in variables)
            and (locale, filename, key, text) not in _EXACT_UNCHANGED_DRAFT_NUMBERS
        ):
            raise OCFError(f"{key}: unchanged source wording is not a translated draft")
        if source.get("cue_template") is not None:
            text, references = symbolic_resolver(key, source, entry)
            entries.append(
                {"key": key, "text": text, "variables": variables, "references": references}
            )
        else:
            entries.append({"key": key, "text": text, "variables": variables})
    source = {"file": filename, "sha256": hashlib.sha256(raw).hexdigest()}
    if revision is not None:
        source |= {
            "revision": revision,
            "comparison_sha256": hashlib.sha256(original_raw).hexdigest(),
            "translation_source_verified": False,
        }
    if selected_keys is not None:
        by_key = {row["key"]: row for row in entries}
        entries = [by_key[key] for key in selected_keys]
        source["selected_keys"] = list(selected_keys)
    return {
        "schema": (
            "ocf-shared-text-preview/v1"
            if revision is None and selected_keys is None
            else "ocf-shared-text-preview/v2"
        ),
        "status": "provisional",
        "production_authorized": False,
        "official_audio_available": False,
        "locale": locale,
        "source": source,
        "entries": entries,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("locale")
    parser.add_argument("filename")
    parser.add_argument("--revision", help="exact primary narration revision (never an alias)")
    args = parser.parse_args(argv)
    try:
        result = preview_shared(args.locale, args.filename, revision=args.revision)
    except (OCFError, OSError, yaml.YAMLError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
