"""Read-only comparison of v1 source review against exact registered English assets.

This reports differences; no pack, manifest, changed app asset or runtime admission.
The current app has no v1 bundled descriptor; do not treat this comparison as one.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from .locale import LocaleCatalog
from .paths import REPO_ROOT
from .utils import OCFError

APP_REVISION = "fbbf421eabcedaee35792e995be8178409c0be37"
REVIEWED_APP_REVISIONS = {APP_REVISION, "19b3b6aa1fa7fc4fe6dde9cc3c3dfcc13a6432e8"}
ASSETS = {
    "assets/personal/en-US.json",
    "assets/practice/affirmations.json",
    "assets/practice/morning-cues.json",
    "assets/catalog/documentation-index.json",
    "assets/catalog/function-guides.json",
}


def _read(root, rel):
    path = root / rel
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 8 * 1024 * 1024:
        raise OCFError(f"invalid or missing registered source: {rel}")
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def compare(app, review, *, app_revision=APP_REVISION):
    """Compare exact authority surfaces and report rather than overwrite differences."""
    head = subprocess.check_output(["git", "-C", str(app), "rev-parse", "HEAD"], text=True).strip()
    if app_revision not in REVIEWED_APP_REVISIONS or head != app_revision:
        raise OCFError("unexpected app baseline revision")
    dirty = subprocess.check_output(
        ["git", "-C", str(app), "status", "--porcelain", "--untracked-files=all"], text=True
    ).strip()
    if dirty:
        raise OCFError("app baseline checkout is dirty")
    core_head = subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True
    ).strip()
    if core_head != review["coreRevision"]:
        raise OCFError("source-review Core revision does not match comparator checkout")
    if review["productionAuthorized"] or review["audioInventoryVerified"]:
        raise OCFError("expected nonproduction review")
    pins, _ = _read(app, "packaging/regular-locale-pins.json")
    if set(pins["english"]) != ASSETS:
        raise OCFError("English registration inventory differs")
    documents, receipts = {}, {}
    for path in sorted(ASSETS):
        document, digest = _read(app, path)
        documents[path] = document
        receipts[path] = {
            "sha256": digest,
            "registered": pins["english"][path],
            "matches": digest == pins["english"][path],
        }
    personal = documents["assets/personal/en-US.json"]
    summary = documents["assets/catalog/documentation-index.json"]
    detail = documents["assets/catalog/function-guides.json"]
    morning = documents["assets/practice/morning-cues.json"]
    if personal["template"]["id"] != "OCF-TPL-SESSION-HPLUS-LOCKED-008":
        raise OCFError("unexpected existing English session template")
    if personal["locale"] != "en-US" or personal["schemaVersion"] != 1:
        raise OCFError("unexpected English Personal Function schema")
    by_personal = {row["id"]: row for row in personal["functions"]}
    by_summary = {row["function_id"]: row for row in summary["functions"]}
    by_detail = detail["guides"]
    by_morning = morning["subjects"]
    payload = review["candidatePacks"]["en-US"]["payload"]
    new = {row["id"]: row for row in payload["functions"]}
    evidence = {
        row["functionId"]: row for row in review["sourceReviewEvidence"]["functions"]["en-US"]
    }
    shared = {row["id"]: row["text"] for row in payload["sharedBlocks"]}
    differences = {}
    counts = {}
    representation = []
    catalog_only = []
    canonical = LocaleCatalog().require("en-US").localized_functions

    def check(category, identity, actual, proposed):
        stats = counts.setdefault(category, {"checks": 0, "differences": 0})
        stats["checks"] += 1
        if actual == proposed:
            return
        stats["differences"] += 1
        differences.setdefault(category, []).append(
            {
                "id": identity,
                "existing": actual,
                "candidate": proposed,
            }
        )

    for name, existing in (
        ("personal", by_personal),
        ("summary", by_summary),
        ("detail", by_detail),
        ("morning", by_morning),
    ):
        check("inventory-" + name, "functions", sorted(existing), sorted(new))
    for identity in sorted(new):
        candidate = new[identity]
        expected_events = evidence[identity]["orderedEvents"]
        if identity in by_personal:
            plan = by_personal[identity]
            check("title-personal", identity, plan["title"], candidate["title"])
            old = [
                (event["id"], event["prompt"], personal["prompts"][event["prompt"]]["text"])
                for section in plan["sections"]
                for event in section["events"]
                if event["prompt"] is not None
            ]
            ordered = [(event["id"], event["key"], event["text"]) for event in expected_events]
            check(
                "event-structure", identity, [row[:2] for row in old], [row[:2] for row in ordered]
            )
            old_keys = {row[:2]: row[2] for row in old}
            for event in ordered:
                if event[:2] in old_keys:
                    category = (
                        "own-event-text"
                        if event[1].startswith("hplus.function." + identity.lower() + ".")
                        else "shared-event-text"
                    )
                    check(category, identity + "/" + event[0], old_keys[event[:2]], event[2])
            resolved = [
                shared[row["sharedBlock"]] if row["sharedBlock"] is not None else row["text"]
                for row in candidate["transcript"]
            ]
            check("candidate-exact-resolved", identity, [row[2] for row in ordered], resolved)
        for name, items in (
            ("summary", by_summary),
            ("detail", by_detail),
            ("morning", by_morning),
        ):
            if identity in items:
                check("title-" + name, identity, items[identity]["title"], candidate["title"])
        commands = {row["id"]: row for row in candidate["commands"]}
        metadata = canonical[identity]
        active = {
            row["command_id"]: row
            for row in [metadata["activation"], *metadata.get("secondary_commands", [])]
            if row["role"] != "legacy-alias"
            and row["control"].get("availability", "active") == "active"
        }
        check("full-catalog-command-inventory", identity, sorted(active), sorted(commands))
        # Match the original public-site derivation: primary first, then the
        # original secondary order; only reviewed active spoken values.
        public = sorted(
            evidence[identity]["guide"]["commands"],
            key=lambda row: row["designation"] != "primary",
        )
        published_ids = {row["command_id"] for row in public}
        for command_id in sorted(set(commands) - published_ids):
            role = active[command_id]["role"]
            catalog_only.append({"function": identity, "command": command_id, "role": role})
            check("catalog-only-role", command_id, role, "access-close")
        for row in public:
            command = commands.get(row["command_id"])
            check(
                "public-spoken-cue",
                identity + "/" + row["command_id"],
                row["spoken_cue"],
                command["spokenCue"] if command else None,
            )
            check(
                "public-display-cue",
                identity + "/" + row["command_id"],
                row["display_cue"]["text"],
                command["cue"] if command else None,
            )
        if identity in by_morning:
            fields = by_morning[identity]["guide"]["snapshot"]["fields"]
            for key, text in fields.items():
                parts = key.split(".")
                if (
                    len(parts) != 3
                    or parts[0] != "command"
                    or parts[2] not in {"display_cue", "spoken_cue"}
                ):
                    continue
                command = commands.get(parts[1])
                field = "cue" if parts[2] == "display_cue" else "spokenCue"
                check(
                    "morning-" + field,
                    identity + "/" + parts[1],
                    text,
                    command[field] if command else None,
                )
            actual_ids = sorted(
                {
                    k.split(".")[1]
                    for k in fields
                    if k.startswith("command.") and k.endswith(".display_cue")
                }
            )
            check("morning-public-snapshot-inventory", identity, actual_ids, sorted(published_ids))
            # Actual Morning picker filters snapshot roles to activation/mode.
            selected_ids = sorted(
                command_id
                for command_id in actual_ids
                if fields.get(f"command.{command_id}.role") in {"activation", "mode"}
                and fields.get(f"command.{command_id}.spoken_cue")
            )
            expected_ids = sorted(
                row["command_id"]
                for row in public
                if row["role"] in {"activation", "mode"} and row["spoken_cue"]
            )
            check("morning-picker-eligible-inventory", identity, selected_ids, expected_ids)
        if identity in by_detail:
            for command in by_detail[identity]["commands"]:
                command_id = command.get("command_id")
                if command_id is None:
                    continue
                projected = commands.get(command_id)
                check(
                    "detail-spoken-cue",
                    identity + "/" + command_id,
                    command["cue"],
                    projected["spokenCue"] if projected else None,
                )
        if identity in by_summary:
            # The existing summary calls this field "cues" but deliberately
            # publishes spoken words, not canonical display labels.
            expected_spoken = [
                row["spoken_cue"]
                for row in public
                if row["spoken_cue"]
                and row["command_status"] == "active"
                and row["spoken_status"] in {"canonical", "reviewed"}
            ]
            check(
                "summary-spoken-cue-order", identity, by_summary[identity]["cues"], expected_spoken
            )
            if by_summary[identity]["cues"] != [row["cue"] for row in candidate["commands"]]:
                representation.append(identity)
    return {
        "schema": "ocf-app-existing-english-baseline-review/v1",
        "appRevision": head,
        "candidateCoreRevision": review["coreRevision"],
        "registeredEnglishAssets": receipts,
        "personalCoreRevision": personal["upstreamCommit"],
        "guideSummaryCoreRevision": summary["source_commit"],
        "guideDetailCoreRevision": detail["source"],
        "existingPersonalCount": len(by_personal),
        "existingPromptCount": len(personal["prompts"]),
        "counts": counts,
        "differences": differences,
        "summarySpokenVsFullDisplayRepresentation": representation,
        "catalogOnlyCommands": catalog_only,
        "matchingCommonSurface": all(r["matches"] for r in receipts.values())
        and not any(v["differences"] for v in counts.values()),
        "productionAuthorized": False,
        "limits": [
            "Not an installed app, authenticated generation or v1 bundled descriptor.",
            "Affirmation and historical cue assets are independent of v1.",
            "Official recording transcripts, media and authored timing not admitted.",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", required=True, type=Path)
    parser.add_argument("--review", required=True, type=Path)
    parser.add_argument(
        "--app-revision", choices=sorted(REVIEWED_APP_REVISIONS), default=APP_REVISION
    )
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    result = compare(
        args.app,
        json.loads(args.review.read_text(encoding="utf-8")),
        app_revision=args.app_revision,
    )
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8"
    )
    print(
        json.dumps({key: value for key, value in result.items() if key != "differences"}, indent=2)
    )
    for category, rows in result["differences"].items():
        print(category, "sample IDs:", [row["id"] for row in rows[:8]])


if __name__ == "__main__":
    main()
