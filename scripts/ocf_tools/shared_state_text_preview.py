"""Resolve approved state identities for a provisional text review only."""

from __future__ import annotations

import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path

from .cue_templates import scan
from .locale_session_worklist import verify, worklist
from .paths import REPO_ROOT
from .shared_state_cues import load
from .shared_text_preview import _NAME, _document
from .utils import OCFError

_STATE_FILE = "shared-session-003.yaml"
_REVISION = "OCF-SHARED-SESSION-003"
_WITHHELD = frozenset(
    {
        "hplus.optional.affirmation.gateway",
        "hplus.optional.affirmation.synccreation",
    }
)


def _read_draft(root, expected, filename, revision, *, selected_keys=None):
    rows = [
        batch
        for batch in expected["batches"]
        if batch["domain"] == "narration"
        and (batch["file"], batch["revision"]) == (filename, revision)
    ]
    if len(rows) != 1:
        raise OCFError("select an exact canonical resource and primary revision")
    (source,) = rows
    locales = root / "locales"
    original_raw, original = _document(locales / "en-US" / filename, root=locales)
    raw, draft = _document(locales / expected["locale"] / filename, root=locales)
    entries = draft.get("entries")
    canonical_keys = tuple(unit["path"][1] for unit in source["units"])
    if (
        hashlib.sha256(original_raw).hexdigest() != source["source_sha256"]
        or original.get("locale") != "en-US"
        or original.get("domain") != "narration"
        or tuple(original["entries"]) != canonical_keys
    ):
        raise OCFError("canonical resource changed after worklist validation")
    if selected_keys is None:
        expected_keys = canonical_keys
    else:
        # A complete-session plan may use this exact, otherwise-complete
        # resource without the two intentionally withheld named affirmations.
        # Never admit a partial draft for another resource/revision.
        if (filename, revision) != (_STATE_FILE, _REVISION):
            raise OCFError("only the default shared-state resource supports this preview subset")
        if not _WITHHELD <= set(canonical_keys):
            raise OCFError("withheld narration identities changed")
        expected_keys = tuple(key for key in canonical_keys if key not in _WITHHELD)
        selected = set(selected_keys)
        if (
            not selected_keys
            or len(selected) != len(selected_keys)
            or not selected <= set(expected_keys)
        ):
            raise OCFError("selected plan includes unavailable shared narration")
    if (
        draft.get("locale") != expected["locale"]
        or draft.get("domain") != "narration"
        or draft.get("schema_version") != original.get("schema_version")
        or not isinstance(entries, dict)
        or tuple(entries) != expected_keys
        or set(draft) != set(original)
    ):
        raise OCFError("a complete exact-locale draft in canonical order is required")
    if set(entries) & _WITHHELD:
        raise OCFError("named affirmation variants are not authorized for text preview")

    returned = deepcopy(expected)
    translated = next(
        batch
        for batch in returned["batches"]
        if (batch["file"], batch["revision"]) == (filename, revision)
    )
    reconstructed = deepcopy(original)
    reconstructed["locale"] = expected["locale"]
    reconstructed["entries"] = {}
    for unit in translated["units"]:
        key = unit["path"][1]
        if key not in entries:
            continue
        row = entries[key]
        if not isinstance(row, dict) or row.get("status") != "draft":
            raise OCFError(f"{key}: provisional draft text is required")
        unit["translation"] = row.get("text")
        if not isinstance(unit["translation"], str) or not unit["translation"].strip():
            raise OCFError(f"{key}: nonempty translated text required")
        if unit["translation"] == unit["source"]:
            raise OCFError(f"{key}: unchanged English is not a translated draft")
        previous = original["entries"][key]
        candidate = previous | {"status": "draft", "text": row.get("text")}
        # Older provisional text files intentionally omit source-only notes.
        # Retained notes, if any, must agree with the source.
        if "notes" not in row:
            candidate.pop("notes", None)
        reconstructed["entries"][key] = candidate
    # The worklist verifier checks all present translations (prefix, role,
    # distinct state cues, placeholder multiplicity and protected metadata).
    # It accepts None for untranslated worklist units; the exact file/key
    # contract above separately limits those omissions for this preview.
    verify(expected, returned)
    if reconstructed != draft:
        raise OCFError("the draft changed canonical resource structure")
    return draft, hashlib.sha256(raw).hexdigest(), source["source_sha256"]


def preview_state_text(locale, filename, revision, *, root=REPO_ROOT):
    """Full-resource reader; never permits a partial shared resource."""
    return _preview_state_text(locale, filename, revision, root=root)


def _preview_state_text(locale, filename, revision, *, selected_keys=None, root=REPO_ROOT):
    """Internal plan-scoped text preview, never render or release authority."""
    if not isinstance(filename, str) or not _NAME.fullmatch(filename):
        raise OCFError("a canonical shared narration filename is required")
    root = Path(root).resolve()
    expected = worklist(root, locale)
    registry = load(root)
    if revision != registry["narration_revision"]:
        raise OCFError("select the exact primary shared-state revision")
    authorities = [
        batch
        for batch in expected["batches"]
        if batch["revision"] == revision and any(u.get("shared_cue_id") for u in batch["units"])
    ]
    if len(authorities) != 1:
        raise OCFError("select one exact shared-state cue authority")
    (authority,) = authorities
    authority_name = authority["file"]
    if selected_keys is not None and authority_name != filename:
        raise OCFError("default subset requires the exact shared-state cue authority")
    drafts = {
        name: _read_draft(root, expected, name, revision, selected_keys=selected_keys)
        for name in dict.fromkeys((filename, authority_name))
    }
    draft, digest, comparison = drafts[filename]
    source_entries = drafts[authority_name][0]["entries"]
    rows = []
    keys = selected_keys if selected_keys is not None else tuple(draft["entries"])
    for key in keys:
        row = draft["entries"][key]
        text = row["text"]
        contract = row.get("cue_template")
        references = []
        if contract is not None:
            if contract.get("shared_state") != registry["id"]:
                raise OCFError(f"{key}: only shared-state symbols are available in this preview")
            resolved = []
            for part in scan(text):
                if "text" in part:
                    resolved.append(part["text"])
                    continue
                symbol = part["symbol"]
                cue = registry["cues"].get(symbol)
                if cue is None or key not in cue["authorized_resources"]:
                    raise OCFError(f"{key}: unresolved or unauthorized shared-state symbol")
                resolved.append(source_entries[cue["spoken_key"]]["text"])
                references.append({"symbol": symbol, "id": cue["id"]})
            text = "".join(resolved)
        rows.append({"key": key, "text": text, "references": references})
    source = {
        "file": filename,
        "sha256": digest,
        "comparison_sha256": comparison,
        "revision": revision,
        "translation_source_verified": False,
    }
    if selected_keys is not None:
        source["selected_keys"] = list(selected_keys)
    return {
        "schema": "ocf-shared-state-text-preview/v1",
        "status": "provisional",
        "locale": locale,
        "production_authorized": False,
        "official_audio_available": False,
        "source": source,
        "cue_source": {"file": authority_name, "sha256": drafts[authority_name][1]},
        "entries": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("locale")
    parser.add_argument("filename")
    parser.add_argument("--revision", required=True)
    args = parser.parse_args(argv)
    try:
        result = preview_state_text(args.locale, args.filename, args.revision)
    except (OCFError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
