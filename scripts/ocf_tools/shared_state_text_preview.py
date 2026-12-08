"""Resolve approved shared-state identities for a provisional text review only."""

from __future__ import annotations

import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path

import yaml

from .cue_templates import scan
from .locale_session_worklist import narration_draft, worklist
from .paths import REPO_ROOT
from .shared_state_cues import load
from .shared_text_preview import _NAME, _document
from .utils import OCFError


def _read_draft(root, expected, filename, revision):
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
    raw, draft = _document(locales / expected["locale"] / filename, root=locales)
    entries = draft.get("entries")
    if (
        draft.get("locale") != expected["locale"]
        or not isinstance(entries, dict)
        or tuple(entries) != tuple(unit["path"][1] for unit in source["units"])
    ):
        raise OCFError("a complete exact-locale draft in canonical order is required")
    returned = deepcopy(expected)
    translated = next(
        batch
        for batch in returned["batches"]
        if (batch["file"], batch["revision"]) == (filename, revision)
    )
    for unit in translated["units"]:
        key = unit["path"][1]
        row = entries[key]
        if not isinstance(row, dict) or row.get("status") != "draft":
            raise OCFError(f"{key}: provisional draft text is required")
        unit["translation"] = row.get("text")
        if unit["translation"] == unit["source"]:
            raise OCFError(f"{key}: unchanged English is not a translated draft")
    reconstructed = narration_draft(root, expected, returned, filename, revision)
    for row in reconstructed["entries"].values():
        row.pop("notes", None)
    if reconstructed != draft:
        raise OCFError("the draft changed canonical resource structure")
    return draft, hashlib.sha256(raw).hexdigest(), source["source_sha256"]


def preview_state_text(locale, filename, revision, *, root=REPO_ROOT):
    """Resolve only authorized state-intention symbols, never external commands."""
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
    drafts = {
        name: _read_draft(root, expected, name, revision)
        for name in dict.fromkeys((filename, authority_name))
    }
    draft, digest, comparison = drafts[filename]
    source_entries = drafts[authority_name][0]["entries"]
    rows = []
    for key, row in draft["entries"].items():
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
    return {
        "schema": "ocf-shared-state-text-preview/v1",
        "status": "provisional",
        "locale": locale,
        "production_authorized": False,
        "official_audio_available": False,
        "source": {
            "file": filename,
            "sha256": digest,
            "comparison_sha256": comparison,
            "revision": revision,
            "translation_source_verified": False,
        },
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
    except (OCFError, OSError, yaml.YAMLError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
