"""Worklists for translating canonical OCF sessions without changing source YAML."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

import yaml

from .cue_templates import scan
from .locale import message_variables, normalize_tag
from .shared_state_cues import load as load_shared_state_cues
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


def _convention(root, locale):
    path = Path(root) / "docs" / "locale-conventions" / f"{locale}.yaml"
    if not path.exists() and not path.is_symlink():
        return None
    if path.is_symlink() or not path.is_file():
        raise OCFError("unsafe locale cue convention")
    raw = path.read_bytes()
    data = yaml.safe_load(raw)
    if (
        not isinstance(data, dict)
        or set(data)
        != {
            "schema_version",
            "locale",
            "status",
            "prefix",
            "boundary",
            "pronunciation",
            "decision",
            "exceptions",
        }
        or type(data["schema_version"]) is not int
        or data["schema_version"] != 1
        or data["locale"] != locale
        or data["status"] != "provisional"
        or data["boundary"] not in {"word", "attached"}
        or not isinstance(data["exceptions"], dict)
    ):
        raise OCFError(f"invalid locale cue convention: {locale}")
    for name, limit in (("prefix", 64), ("pronunciation", 200), ("decision", 1000)):
        value = data[name]
        if (
            not isinstance(value, str)
            or not 1 <= len(value) <= limit
            or value.strip() != value
            or _CONTROL.search(value)
        ):
            raise OCFError(f"invalid locale convention {name}: {locale}")
    for identity, reason in data["exceptions"].items():
        if (
            not isinstance(identity, str)
            or not re.fullmatch(r"OCF-CMD-[A-Z0-9-]+", identity)
            or not isinstance(reason, str)
            or not reason.strip()
            or len(reason) > 240
            or _CONTROL.search(reason)
        ):
            raise OCFError(f"invalid locale convention exception: {locale}")
    return data | {"source_sha256": _digest(raw)}


def _normalized(text):
    return unicodedata.normalize("NFC", text).casefold()


def _check_cue(original, text, convention, where):
    if not original["active_cue"]:
        return
    if original["command_id"] in convention["exceptions"]:
        return
    folded = _normalized(text)
    if folded == _normalized(original["source"]):
        raise OCFError(f"unchanged English activation cue: {where}")
    prefix = _normalized(convention["prefix"])
    if not folded.startswith(prefix) or len(folded) == len(prefix):
        raise OCFError(f"translated cue does not start with the locale prefix: {where}")
    if convention["boundary"] == "word":
        boundary = folded[len(prefix)]
        if boundary.isalnum() or unicodedata.category(boundary).startswith("M") or boundary == "_":
            raise OCFError(f"locale prefix is not a separate word: {where}")


def worklist(root, locale):
    """Read manifest-registered authored text only, including every named revision."""
    _locale_tag(locale)
    convention = _convention(root, locale)
    manifest = Path(root) / MANIFEST
    raw_manifest = manifest.read_bytes()
    registry = load_shared_state_cues(Path(root))
    shared_cues = {row["spoken_key"]: row["id"] for row in registry["cues"].values()}
    if len(shared_cues) != len(registry["cues"]):
        raise OCFError("shared state cues must have distinct literal keys")
    seen_shared = set()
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
            shared_cue_id = shared_cues.get(key)
            if shared_cue_id is not None:
                if (
                    domain != "narration"
                    or revision != registry["narration_revision"]
                    or key in seen_shared
                    or not isinstance(value, dict)
                ):
                    raise OCFError(f"shared state cue has no unique revision authority: {key}")
                seen_shared.add(key)
            unit = (
                _unit(["entries", key, "text"], value)
                if isinstance(value, dict)
                else _unit(["entries", key], {"text": value})
            )
            if shared_cue_id is not None:
                if unit["contract"]["type"] != "plain":
                    raise OCFError(f"shared state cue must be literal: {key}")
                unit = unit | {"shared_cue_id": shared_cue_id, "active_cue": True}
            units.append(unit)
        if domain == "function":
            for label in ("title", "description"):
                units.append(_unit([label, "text"], document[label]))
            for group in ("metadata_entries", "category_labels"):
                for key, value in document.get(group, {}).items():
                    units.append(_unit([group, key, "text"], value))
            for group in ("tags", "common_uses"):
                for index, value in enumerate(document.get(group, [])):
                    units.append(_unit([group, index, "text"], value))
            for group in ("related_functions", "complementary_functions"):
                for index, row in enumerate(document.get("relationships", {}).get(group, [])):
                    units.append(
                        _unit(
                            ["relationships", group, index, "description", "text"],
                            row["description"],
                        )
                    )
            for index, condition in enumerate(document["lifecycle"].get("trigger_conditions", [])):
                units.append(_unit(["lifecycle", "trigger_conditions", index], {"text": condition}))
            for index, note in enumerate(document.get("safety", {}).get("notes", [])):
                units.append(_unit(["safety", "notes", index], {"text": note}))
            for index, row in enumerate(document.get("changelog", [])):
                units.append(_unit(["changelog", index, "change"], {"text": row["change"]}))
            commands = [(["activation"], document["activation"])] + [
                (["secondary_commands", index], item)
                for index, item in enumerate(document["secondary_commands"])
            ]
            for path, command in commands:
                for key in ("display_cue", "spoken_cue", "label", "explanation", "usage"):
                    value = command.get(key)
                    if isinstance(value, dict) and isinstance(value.get("text"), str):
                        units.append(
                            _unit(
                                [*path, key, "text"],
                                value,
                                command_id=command["command_id"],
                                active_cue=(
                                    key in {"display_cue", "spoken_cue"}
                                    and command["control"].get("availability", "active") == "active"
                                    and command.get("role") != "legacy-alias"
                                ),
                            )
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
    if seen_shared != shared_cues.keys():
        raise OCFError("missing shared state cue authority in source manifest")
    return {
        "schema_version": 4,
        "status": "translation-worklist",
        "locale": locale,
        "source_locale": "en-US",
        "cue_convention": convention,
        "source_manifest_sha256": _digest(raw_manifest),
        "batches": batches,
    }


def _unit(path, value, *, command_id=None, active_cue=False):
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
        "active_cue": active_cue,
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
    translated_shared = set()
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
            _check_cue(original, text, expected["cue_convention"], where)
            if original.get("shared_cue_id") is not None:
                phrase = " ".join(_normalized(text).split())
                if phrase in translated_shared:
                    raise OCFError(f"shared state cue translations must be distinct: {where}")
                translated_shared.add(phrase)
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


def _detach_aliases(value):
    if isinstance(value, dict):
        return {key: _detach_aliases(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_detach_aliases(item) for item in value]
    return value


def function_draft(root, expected, returned, filename):
    """Assemble one complete function draft without registration or release authority."""
    from .function_catalog import structural_contract

    verify(expected, returned)
    matches = [
        batch
        for batch in returned["batches"]
        if batch["domain"] == "function" and batch["file"] == filename
    ]
    if len(matches) != 1:
        raise OCFError("choose one exact function filename")
    batch = matches[0]
    if not batch["units"] or any(unit["translation"] is None for unit in batch["units"]):
        raise OCFError("a complete translated function resource is required")
    raw = (Path(root) / MANIFEST).with_name(filename).read_bytes()
    if _digest(raw) != batch["source_sha256"]:
        raise OCFError("source changed after worklist validation")
    # YAML aliases may share command instruction objects across distinct paths.
    # Walk into each occurrence so localization does not mutate another field.
    document = _detach_aliases(yaml.safe_load(raw))
    before = structural_contract(document)
    document["locale"] = returned["locale"]
    document["localization"]["status"] = "needs-review"
    document["audio"]["script_status"] = "draft"
    document["editorial"]["command_review"] = "needs-review"
    for row in document["record_metadata"]["commands"]:
        # A verified English recording contributes no translated speech evidence.
        row.pop("observed_phrase", None)
    for unit in batch["units"]:
        *path, leaf = unit["path"]
        cursor = document
        for key in path:
            cursor = cursor[key]
        if cursor[leaf] != unit["source"]:
            raise OCFError(f"protected source text changed at {unit['path']!r}")
        cursor[leaf] = unit["translation"]
        if isinstance(cursor, dict) and leaf == "text":
            cursor["status"] = "draft"
    if structural_contract(document) != before:
        raise OCFError("translated draft changed the structural contract")
    return document


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("export", "check", "materialize-narration", "materialize-function")
    )
    parser.add_argument("locale")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--file")
    parser.add_argument("--revision")
    args = parser.parse_args(argv)
    try:
        exported = worklist(args.root, args.locale)
        if args.action != "export":
            if args.input is None or args.input.stat().st_size > 16 * 1024 * 1024:
                raise OCFError("provide a bounded returned worklist")
            returned = json.loads(args.input.read_bytes())
            if args.action == "materialize-narration":
                draft = narration_draft(args.root, exported, returned, args.file, args.revision)
                print(yaml.safe_dump(draft, allow_unicode=True, sort_keys=False), end="")
                return 0
            if args.action == "materialize-function":
                if args.revision is not None:
                    raise OCFError("function resources do not accept a narration revision")
                draft = function_draft(args.root, exported, returned, args.file)
                print(yaml.safe_dump(draft, allow_unicode=True, sort_keys=False), end="")
                return 0
            exported = verify(exported, returned)
    except (OSError, ValueError, KeyError, TypeError, OCFError) as exc:
        parser.error(str(exc))
    print(json.dumps(exported, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
