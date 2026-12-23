"""Private source-review projection for App locale-pack v1; never a publisher.

The returned envelope is intentionally not a manifest or a signed/admitted
descriptor. It contains three candidate v1 objects and separately versioned
source evidence. No Audio inventory has been verified and all audio lists are
empty. Do not advertise these objects as runtime-ready locale packs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from .complete_session import build_complete_session_plan
from .complete_text_preview import _NATIVE_TEMPLATE, _preview_complete_plan, _supplemental_keys
from .function_text_preview import preview_function
from .locale import LocaleCatalog, iter_events, resolve_document
from .paths import REPO_ROOT
from .public_site_export import export_data
from .shared_text_preview import _document
from .utils import OCFError, write_text_atomic

LOCALES = ("en-US", "es", "pt-BR")
COMMIT = re.compile(r"[0-9a-f]{40}")
FUNCTION = re.compile(r"OCF-[A-Z]{3}-[0-9]{3}")
COMMAND = re.compile(r"OCF-CMD-[A-Z0-9]+(?:-[A-Z0-9]+)+")
PREPARATION_FILES = ("preparation-learning.yaml", "preparation-learning-002.yaml")


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _json(value):
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")


def _require(condition, message):
    if not condition:
        raise OCFError(message)


def _text(value, limit):
    _require(
        isinstance(value, str)
        and bool(value.strip())
        and len(value.encode("utf-16-le")) // 2 <= limit
        and not any(ord(c) < 32 and c not in "\n\t" for c in value),
        "locale-pack v1 text exceeds reader constraints",
    )
    return value


def _commands(metadata, locale, guide):
    rows = []
    for row in [metadata["activation"], *metadata.get("secondary_commands", [])]:
        if (
            row["role"] == "legacy-alias"
            or row["control"].get("availability", "active") != "active"
        ):
            continue
        identity = row["command_id"]
        _require(COMMAND.fullmatch(identity), f"{identity}: not a v1 command identity")
        if locale == "en-US":
            # English display cues may omit a status in the canonical YAML:
            # the public guide resolves and verifies their canonical phrase.
            _require(
                row["spoken_cue"].get("status") in {"canonical", "reviewed"},
                f"{identity}: unreviewed English spoken cue",
            )
            reviewed = next(
                (item for item in guide["commands"] if item["command_id"] == identity), None
            )
            if reviewed is not None:
                _require(
                    reviewed["display_cue"]["text"] == row["display_cue"]["text"],
                    f"{identity}: English public guide cue differs",
                )
        rows.append(
            {
                "id": identity,
                "cue": _text(row["display_cue"]["text"], 256),
                "spokenCue": _text(row["spoken_cue"]["text"], 256),
            }
        )
    _require(0 < len(rows) <= 64, "invalid command inventory")
    return rows


def _english_events(plan, catalog):
    resolved = resolve_document(plan["template_plan"], "en-US", catalog=catalog, strict=True)
    rows = []
    by_id = {row["id"]: row for row in plan["narration_resources"]}
    for event in iter_events(resolved):
        key = event.get("narration_key")
        if not key:
            _require(not event.get("text"), "unexpected inline narration")
            continue
        row = by_id[event["id"]]
        _require(row["key"] == key and row["locale"] == "en-US", "English event provenance changed")
        rows.append({"id": event["id"], "key": key, "text": event["text"]})
    _require(
        [(row["id"], row["key"]) for row in rows]
        == [(row["id"], row["key"]) for row in plan["narration_resources"]],
        "canonical event inventory or order changed",
    )
    return rows


def _shared_id(filename, key):
    return "s-" + _digest(_json([filename, key]))[:48]


def _project_function(identity, catalog, english_guide, *, plan=None):
    _require(FUNCTION.fullmatch(identity), f"{identity}: not a v1 function identity")
    canonical = catalog.require("en-US")
    filename = canonical.localized_function_files[identity]
    if plan is None:
        plan = build_complete_session_plan(identity, locale="en-US", template=_NATIVE_TEMPLATE)
    english = _english_events(plan, catalog)
    source_rows = plan["narration_resources"]
    own = {row["key"] for row in canonical.localized_functions[identity]["narration"]["sequence"]}
    own.update(_supplemental_keys(identity))
    result = {}
    for locale in LOCALES:
        pack = catalog.require(locale)
        metadata = pack.localized_functions[identity]
        if locale == "en-US":
            events = english
            guide = english_guide
            source = {
                "file": filename,
                "sha256": _digest((Path(pack.path) / filename).read_bytes()),
            }
        else:
            draft = preview_function(locale, identity, catalog=catalog)
            reviewed = _preview_complete_plan(locale, identity, draft, plan, _NATIVE_TEMPLATE)
            events = reviewed["events"]
            source = reviewed["sources"]
            guide = draft["guide"]
        _require(
            [(row["id"], row["key"]) for row in events]
            == [(row["id"], row["key"]) for row in source_rows],
            f"{identity}: {locale} canonical event inventory or order changed",
        )
        blocks = {}
        transcript = []
        for number, (event, source_row) in enumerate(zip(events, source_rows, strict=True)):
            text = _text(event["text"], 16 * 1024)
            key = source_row["key"]
            owner = source_row["resource_file"]
            shared = None
            if owner != filename or key not in own:
                shared = _shared_id(owner, key)
                prior = blocks.setdefault(shared, (owner, key, text))
                _require(prior == (owner, key, text), "ambiguous shared resource identity")
            transcript.append(
                {
                    "ordinal": number,
                    "text": text if shared is None else None,
                    # v1 has no state-cue/reference structure. Never guess a
                    # command binding by scanning localized narration prose.
                    "commandId": None,
                    "sharedBlock": shared,
                }
            )
        _require(0 < len(transcript) <= 500, "invalid transcript inventory")
        title = _text(metadata["title"]["text"], 256)
        result[locale] = {
            "function": {
                "id": identity,
                "title": title,
                "commands": _commands(metadata, locale, guide),
                "transcript": transcript,
                "audio": [],
            },
            "blocks": blocks,
            "evidence": {
                "functionId": identity,
                "guide": guide,
                "source": source,
                "template": {
                    "id": plan["template"]["id"],
                    "version": plan["template"]["version"],
                    "revision": plan["template_plan"]["narration_revision"],
                },
                "orderedEvents": [
                    {
                        "id": row["id"],
                        "key": row["key"],
                        "canonicalOwner": owner["resource_file"],
                        "canonicalVersion": owner["version"],
                        "text": row["text"],
                        "stateCues": row.get("state_cues", owner.get("cue_references", [])),
                    }
                    for row, owner in zip(events, source_rows, strict=True)
                ],
            },
        }
    first = result["en-US"]["function"]
    for locale in LOCALES[1:]:
        row = result[locale]["function"]
        _require(
            [command["id"] for command in row["commands"]]
            == [command["id"] for command in first["commands"]]
            and [entry["sharedBlock"] for entry in row["transcript"]]
            == [entry["sharedBlock"] for entry in first["transcript"]],
            f"{identity}: cross-locale v1 structure differs",
        )
    return result


def _preparation_inventory():
    """Raw resource review metadata, not ordered learning session or timing."""
    result = {}
    for locale in LOCALES:
        entries = []
        for filename in PREPARATION_FILES:
            raw, doc = _document(
                REPO_ROOT / "locales" / locale / filename, root=REPO_ROOT / "locales"
            )
            _require(doc["locale"] == locale, "preparation resource locale differs")
            entries.append(
                {
                    "file": filename,
                    "sha256": _digest(raw),
                    "entries": [
                        {
                            "key": key,
                            "status": value.get("status"),
                            "version": value.get("version"),
                            "variables": value.get("variables", []),
                            "declaredTiming": value.get("timing", {}),
                            "rawText": value.get("text"),
                            "cueTemplate": value.get("cue_template"),
                        }
                        for key, value in doc["entries"].items()
                    ],
                }
            )
        result[locale] = entries

    def structure(rows):
        return [
            (
                row["key"],
                row["version"],
                row["variables"],
                row["declaredTiming"],
                row["cueTemplate"],
            )
            for row in rows
        ]

    for index in range(len(PREPARATION_FILES)):
        canonical = result["en-US"][index]["entries"]
        for locale in LOCALES[1:]:
            draft = result[locale][index]["entries"]
            _require(
                structure(canonical) == structure(draft),
                "preparation resource structure differs",
            )
    return result


def _require_revision(source_commit):
    _require(COMMIT.fullmatch(source_commit), "exact Core revision required")

    def git(*args):
        return subprocess.run(
            ["git", "-C", str(REPO_ROOT), *args],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    _require(git("rev-parse", "HEAD") == source_commit, "source commit does not match checkout")
    _require(not git("status", "--porcelain", "--untracked-files=all"), "source checkout is dirty")


def _plan_inventory(ids):
    """Enumerate every actual selected source across every function before projection."""
    locales = REPO_ROOT / "locales"
    plans, resources, documents, failures = {}, {}, {}, []
    for identity in ids:
        try:
            plan = build_complete_session_plan(identity, locale="en-US", template=_NATIVE_TEMPLATE)
            plans[identity] = plan
            for row in plan["narration_resources"]:
                resource = (row["resource_file"], row["key"], row["version"])
                resources.setdefault(resource, set()).add(identity)
        except OCFError as exc:
            failures.append(f"{identity}: {exc}")
    for (filename, key, version), identities in sorted(resources.items()):
        for locale in LOCALES:
            try:
                path = locales / locale / filename
                if path not in documents:
                    _, documents[path] = _document(path, root=locales)
                doc = documents[path]
                entry = doc.get("entries", {}).get(key, {})
                _require(doc.get("locale") == locale, "wrong source locale")
                _require(entry.get("version") == version, "missing or outdated key/version")
                _require(
                    entry.get("status")
                    in ({"reviewed", "canonical"} if locale == "en-US" else {"draft"}),
                    "wrong source status",
                )
                _text(entry.get("text"), 16 * 1024)
            except (OCFError, OSError) as exc:
                failures.append(
                    f"{locale}/{filename}/{key} ({', '.join(sorted(identities))}): {exc}"
                )
    _require(not failures, "source inventory incomplete:\n" + "\n".join(failures))
    return plans, [
        {"file": filename, "key": key, "version": version, "functions": sorted(identities)}
        for (filename, key, version), identities in sorted(resources.items())
    ]


def build_source_review(source_commit, audio_revision, sequence):
    """Generate all current canonical IDs; no production descriptor is returned."""
    _require_revision(source_commit)
    _require(COMMIT.fullmatch(audio_revision), "exact proposed Audio revision required")
    _require(type(sequence) is int and 1 <= sequence <= 9_999_999_999, "invalid review sequence")
    catalog = LocaleCatalog()
    _require(not catalog.problems, "locale catalog has problems")
    ids = sorted(catalog.require("en-US").localized_functions)
    _require(0 < len(ids) <= 400, "invalid function inventory")
    for locale in LOCALES[1:]:
        _require(
            set(catalog.require(locale).localized_functions) == set(ids), "locale inventory differs"
        )
    guide = export_data(source_commit=source_commit)
    en = {row["function_id"]: row for row in guide["functions"]}
    _require(set(en) == set(ids), "English guide inventory differs")
    plans, inventory = _plan_inventory(ids)
    packs = {locale: {"functions": [], "shared": {}} for locale in LOCALES}
    evidence = {locale: [] for locale in LOCALES}
    failed = []
    for identity in ids:
        try:
            projected = _project_function(identity, catalog, en[identity], plan=plans[identity])
        except OCFError as exc:
            failed.append(f"{identity}: {exc}")
            continue
        for locale in LOCALES:
            value = projected[locale]
            packs[locale]["functions"].append(value["function"])
            for key, row in value["blocks"].items():
                prior = packs[locale]["shared"].setdefault(key, row)
                _require(prior == row, "shared block collision across functions")
            evidence[locale].append(value["evidence"])
    _require(not failed, "source projections incomplete:\n" + "\n".join(failed))
    candidates = {}
    for locale, pack in packs.items():
        blocks = pack["shared"]
        _require(0 < len(blocks) <= 64, "v1 cannot represent this shared resource inventory")
        _require(set(blocks) == set(packs["en-US"]["shared"]), "locale shared inventory differs")
        commands = [item["id"] for row in pack["functions"] for item in row["commands"]]
        _require(len(commands) == len(set(commands)), "v1 duplicate command IDs")
        payload = {
            "schema": 1,
            "minReader": 1,
            "sequence": sequence,
            "locale": locale,
            "coreRevision": source_commit,
            "audioRevision": audio_revision,
            "sharedBlocks": [{"id": key, "text": row[2]} for key, row in sorted(blocks.items())],
            "functions": pack["functions"],
        }
        encoded = _json(payload)
        _require(len(encoded) <= 8 * 1024 * 1024, "v1 payload exceeds reader byte limit")
        candidates[locale] = {"sha256": _digest(encoded), "bytes": len(encoded), "payload": payload}
    return {
        "schema": "ocf-locale-source-review/v1",
        "productionAuthorized": False,
        "audioInventoryVerified": False,
        "coreRevision": source_commit,
        "proposedAudioRevision": audio_revision,
        "sequence": sequence,
        "candidatePacks": candidates,
        "sourceReviewEvidence": {
            "functions": evidence,
            "canonicalPlanResourceInventory": inventory,
            "preparationResourceInventory": _preparation_inventory(),
            "affirmations": "Audio repository has separate authority; not projected here.",
            "localizedPersonalTiming": "Not supplied. No timing is inferred from text.",
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--audio-revision", required=True)
    parser.add_argument("--sequence", type=int, required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        result = build_source_review(args.source_commit, args.audio_revision, args.sequence)
        write_text_atomic(args.output, _json(result).decode("utf-8"), overwrite=False)
    except (OCFError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print("Source review only; no publisher descriptor or official audio authorization.")


if __name__ == "__main__":
    main()
