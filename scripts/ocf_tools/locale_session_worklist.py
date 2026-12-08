"""Worklists for translating canonical OCF sessions without changing source YAML."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import yaml

from .cue_templates import scan
from .locale import message_variables, normalize_tag
from .utils import OCFError

MANIFEST = "locales/en-US/manifest.yaml"
_ALLOWED_DOMAINS = {"function", "narration"}
_CONTROL = re.compile(r"[\x00-\x08\x0B-\x0C\x0E-\x1F\x7F-\x9F\u202A-\u202E\u2066-\u2069]")


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _locale_tag(tag):
    if tag == "en-US" or tag != normalize_tag(tag):
        raise OCFError("use a canonical non-English locale tag")
    return tag


def worklist(root, locale, *, cue_prefix=None, terminology_note=None):
    """Read manifest-registered authored text only, including every named revision."""
    _locale_tag(locale)
    if (cue_prefix is None) != (terminology_note is None):
        raise OCFError("provide both the locale cue prefix and its terminology decision")
    if cue_prefix is not None and (
        not isinstance(cue_prefix, str)
        or not 1 <= len(cue_prefix) <= 64
        or cue_prefix.strip() != cue_prefix
        or _CONTROL.search(cue_prefix)
        or not isinstance(terminology_note, str)
        or not terminology_note.strip()
        or len(terminology_note) > 500
        or _CONTROL.search(terminology_note)
    ):
        raise OCFError("invalid locale cue terminology decision")
    convention = (
        None if cue_prefix is None else {"prefix": cue_prefix, "decision": terminology_note}
    )
    manifest = Path(root) / MANIFEST
    raw_manifest = manifest.read_bytes()
    batches = []
    seen = set()
    for row in yaml.safe_load(raw_manifest)["resources"]:
        domain, name = row["domain"], row["file"]
        revision = row.get("revision")
        if domain not in _ALLOWED_DOMAINS:
            continue
        if (
            Path(name).name != name
            or "\\" in name
            or (name, revision) in seen
            or (manifest.parent / name).is_symlink()
        ):
            raise OCFError(f"unsafe or duplicate locale input: {name}")
        seen.add((name, revision))
        raw = (manifest.parent / name).read_bytes()
        document = yaml.safe_load(raw)
        if document.get("locale") != "en-US":
            raise OCFError(f"unexpected source locale: {name}")
        units = []
        for key, value in document.get("entries", {}).items():
            if isinstance(value, dict):
                units.append(_unit(["entries", key, "text"], value))
            else:
                units.append(_unit(["entries", key], {"text": value}))
        if domain == "function":
            for label in ("title", "description"):
                units.append(_unit([label, "text"], document[label]))
            commands = [(["activation"], document["activation"])] + [
                (["secondary_commands", index], item)
                for index, item in enumerate(document["secondary_commands"])
            ]
            for path, command in commands:
                for key in ("display_cue", "spoken_cue", "label", "explanation", "usage"):
                    value = command.get(key)
                    if isinstance(value, dict) and isinstance(value.get("text"), str):
                        units.append(
                            _unit([*path, key, "text"], value, command_id=command["command_id"])
                        )
                for index, step in enumerate(command.get("procedure_steps", [])):
                    units.append(
                        _unit(
                            [*path, "procedure_steps", index, "instruction", "text"],
                            step["instruction"],
                            command_id=command["command_id"],
                        )
                    )
        batches.append(
            {
                "file": name,
                "revision": revision,
                "domain": domain,
                "function_id": document.get("function_id"),
                "source_sha256": _digest(raw),
                "units": units,
            }
        )
    return {
        "schema_version": 1,
        "status": "translation-worklist",
        "locale": locale,
        "source_locale": "en-US",
        "cue_convention": convention,
        "source_manifest_sha256": _digest(raw_manifest),
        "batches": batches,
    }


def _unit(path, value, *, command_id=None):
    text = value.get("text")
    if not isinstance(text, str) or not text.strip():
        raise OCFError(f"missing source wording: {path}")
    if value.get("cue_template") is not None:
        contract = {
            "type": "symbolic",
            "tokens": dict(Counter(piece["symbol"] for piece in scan(text) if "symbol" in piece)),
        }
    elif "{" in text or "}" in text:
        contract = {"type": "icu", "tokens": sorted(message_variables(text))}
    else:
        contract = {"type": "plain"}
    return {
        "path": path,
        "command_id": command_id,
        "source": text,
        "source_status": value.get("status"),
        "contract": contract,
        "translation": None,
    }


def verify(expected, returned):
    """Accept text edits only; do not emit locale source, review, or approval."""
    if not isinstance(returned, dict) or returned.keys() != expected.keys():
        raise OCFError("returned worklist envelope differs")
    if {k: returned[k] for k in returned if k != "batches"} != {
        k: expected[k] for k in expected if k != "batches"
    }:
        raise OCFError("returned worklist source or locale differs")
    if not isinstance(returned["batches"], list) or len(returned["batches"]) != len(
        expected["batches"]
    ):
        raise OCFError("returned worklist batch count differs")
    filled = total = 0
    for base, batch in zip(expected["batches"], returned["batches"], strict=True):
        if (
            not isinstance(batch, dict)
            or batch.keys() != base.keys()
            or {k: batch[k] for k in batch if k != "units"}
            != {k: base[k] for k in base if k != "units"}
            or not isinstance(batch["units"], list)
            or len(batch["units"]) != len(base["units"])
        ):
            raise OCFError("returned worklist batch identity differs")
        for original, unit in zip(base["units"], batch["units"], strict=True):
            where = f"{base['file']}:{original['path']}"
            total += 1
            if (
                not isinstance(unit, dict)
                or unit.keys() != original.keys()
                or (unit | {"translation": None}) != original
            ):
                raise OCFError(f"returned worklist changed protected metadata: {where}")
            text = unit["translation"]
            if text is None:
                continue
            if expected["cue_convention"] is None:
                raise OCFError("settle the locale cue prefix before translating")
            if not isinstance(text, str) or text.strip() != text or not 0 < len(text) <= 24_000:
                raise OCFError(f"invalid translated text: {where}")
            if _CONTROL.search(text):
                raise OCFError(f"unsafe translated text: {where}")
            contract = original["contract"]
            if contract["type"] == "symbolic":
                parsed = Counter(piece["symbol"] for piece in scan(text) if "symbol" in piece)
                if parsed != contract["tokens"]:
                    raise OCFError(f"translated cue reference changed or repeated: {where}")
            elif contract["type"] == "icu":
                if sorted(message_variables(text)) != contract["tokens"]:
                    raise OCFError(f"translation changed message variables: {where}")
            elif "{" in text or "}" in text:
                raise OCFError(f"translation introduced a template: {where}")
            filled += 1
    return {"filled": filled, "total": total, "preview_only": True}


def narration_draft(root, expected, returned, filename, revision=None):
    """Materialize one fully translated shared resource, without activation."""
    verify(expected, returned)
    batches = [
        batch
        for batch in returned["batches"]
        if batch["domain"] == "narration"
        and (batch["file"], batch["revision"]) == (filename, revision)
    ]
    if len(batches) != 1:
        raise OCFError("choose one exact narration filename and revision")
    batch = batches[0]
    if not batch["units"] or any(unit["translation"] is None for unit in batch["units"]):
        raise OCFError("a complete translated source resource is required")
    raw = (Path(root) / MANIFEST).with_name(batch["file"]).read_bytes()
    if _digest(raw) != batch["source_sha256"]:
        raise OCFError("source changed after worklist validation")
    document = yaml.safe_load(raw)
    document["locale"] = returned["locale"]
    for unit in batch["units"]:
        name = unit["path"][1]
        previous = document["entries"][name]
        document["entries"][name] = (previous if isinstance(previous, dict) else {}) | {
            "text": unit["translation"],
            "status": "draft",
        }
    return document


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "check", "materialize-narration"))
    parser.add_argument("locale")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--file")
    parser.add_argument("--revision")
    parser.add_argument("--cue-prefix")
    parser.add_argument("--terminology-note")
    args = parser.parse_args(argv)
    try:
        exported = worklist(
            args.root,
            args.locale,
            cue_prefix=args.cue_prefix,
            terminology_note=args.terminology_note,
        )
        if args.action != "export":
            if args.input is None or args.input.stat().st_size > 16 * 1024 * 1024:
                raise OCFError("provide a bounded returned worklist")
            returned = json.loads(args.input.read_bytes())
            if args.action == "materialize-narration":
                draft = narration_draft(args.root, exported, returned, args.file, args.revision)
                print(yaml.safe_dump(draft, allow_unicode=True, sort_keys=False), end="")
                return 0
            exported = verify(exported, returned)
    except (OSError, ValueError, KeyError, TypeError, OCFError) as exc:
        parser.error(str(exc))
    print(json.dumps(exported, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
