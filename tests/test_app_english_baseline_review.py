"""English compatibility comparison against independently constructed small assets."""

import copy
import hashlib
import json
from types import SimpleNamespace

import pytest
from ocf_tools import app_english_baseline_review as baseline
from ocf_tools.utils import OCFError

pytestmark = pytest.mark.unit
IDENTITY = "OCF-BOD-010"
PRIMARY = "OCF-CMD-BOD-010-PRIMARY"
SECONDARY = "OCF-CMD-BOD-010-CLOSE"
CORE = "a" * 40


@pytest.fixture
def case(tmp_path, monkeypatch):
    def git(argv, **kwargs):
        if "status" in argv:
            return ""
        return CORE if argv[2] == str(baseline.REPO_ROOT) else baseline.APP_REVISION

    monkeypatch.setattr(baseline.subprocess, "check_output", git)
    metadata = {
        "activation": {"command_id": PRIMARY, "role": "activation", "control": {}},
        "secondary_commands": [
            {"command_id": SECONDARY, "role": "access-close", "control": {}},
            {"command_id": "alias", "role": "legacy-alias", "control": {}},
        ],
    }
    catalog = SimpleNamespace(
        require=lambda locale: SimpleNamespace(localized_functions={IDENTITY: metadata})
    )
    monkeypatch.setattr(baseline, "LocaleCatalog", lambda: catalog)
    own = "hplus.function.ocf-bod-010.opener"
    shared = "hplus.shared.preparation"
    documents = {
        "assets/personal/en-US.json": {
            "locale": "en-US",
            "schemaVersion": 1,
            "upstreamCommit": CORE,
            "template": {"id": "OCF-TPL-SESSION-HPLUS-LOCKED-008"},
            "prompts": {own: {"text": "Open."}, shared: {"text": "Prepare."}},
            "functions": [
                {
                    "id": IDENTITY,
                    "title": "Nutricia",
                    "sections": [
                        {
                            "events": [
                                {"id": "prep", "prompt": shared},
                                {"id": "pause", "prompt": None},
                                {"id": "open", "prompt": own},
                            ]
                        }
                    ],
                }
            ],
        },
        "assets/catalog/documentation-index.json": {
            "source_commit": CORE,
            "functions": [
                {"function_id": IDENTITY, "title": "Nutricia", "cues": ["Plus Food More"]}
            ],
        },
        "assets/catalog/function-guides.json": {
            "source": CORE,
            "guides": {
                IDENTITY: {
                    "title": "Nutricia",
                    "commands": [{"command_id": PRIMARY, "cue": "Plus Food More"}, {}],
                }
            },
        },
        "assets/practice/morning-cues.json": {
            "subjects": {
                IDENTITY: {
                    "title": "Nutricia",
                    "guide": {
                        "snapshot": {
                            "fields": {
                                f"command.{PRIMARY}.display_cue": "PLUS-FOOD MORE",
                                f"command.{PRIMARY}.spoken_cue": "Plus Food More",
                                f"command.{PRIMARY}.role": "activation",
                                "title": "Nutricia",
                            }
                        }
                    },
                }
            }
        },
        "assets/practice/affirmations.json": {"lines": []},
    }
    pins = {}
    for relative, document in documents.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(document).encode("utf-8")
        path.write_bytes(raw)
        pins[relative] = hashlib.sha256(raw).hexdigest()
    pin_path = tmp_path / "packaging/regular-locale-pins.json"
    pin_path.parent.mkdir()
    pin_path.write_text(json.dumps({"english": pins}), encoding="utf-8")
    candidate = {
        "id": IDENTITY,
        "title": "Nutricia",
        "commands": [
            {"id": PRIMARY, "cue": "PLUS-FOOD MORE", "spokenCue": "Plus Food More"},
            {"id": SECONDARY, "cue": "PLUS-CLOSE", "spokenCue": "Plus Close"},
        ],
        "transcript": [
            {"sharedBlock": "prep", "text": None},
            {"sharedBlock": None, "text": "Open."},
        ],
    }
    review = {
        "coreRevision": CORE,
        "productionAuthorized": False,
        "audioInventoryVerified": False,
        "candidatePacks": {
            "en-US": {
                "payload": {
                    "functions": [candidate],
                    "sharedBlocks": [{"id": "prep", "text": "Prepare."}],
                }
            }
        },
        "sourceReviewEvidence": {
            "functions": {
                "en-US": [
                    {
                        "functionId": IDENTITY,
                        "orderedEvents": [
                            {"id": "prep", "key": shared, "text": "Prepare."},
                            {"id": "open", "key": own, "text": "Open."},
                        ],
                        "guide": {
                            "commands": [
                                {
                                    "command_id": PRIMARY,
                                    "designation": "primary",
                                    "role": "activation",
                                    "display_cue": {"text": "PLUS-FOOD MORE"},
                                    "spoken_cue": "Plus Food More",
                                    "spoken_status": "reviewed",
                                    "command_status": "active",
                                }
                            ]
                        },
                    }
                ]
            }
        },
    }
    return tmp_path, review


def test_english_review_checks_all_surfaces_and_reports_different_representation(case):
    root, review = case
    receipt = baseline.compare(root, review)
    assert receipt["matchingCommonSurface"]
    assert not receipt["productionAuthorized"]
    assert receipt["differences"] == {}
    assert receipt["summarySpokenVsFullDisplayRepresentation"] == [IDENTITY]
    assert receipt["catalogOnlyCommands"] == [
        {"function": IDENTITY, "command": SECONDARY, "role": "access-close"}
    ]
    assert receipt["existingPromptCount"] == 2
    assert all(row["matches"] for row in receipt["registeredEnglishAssets"].values())


def test_english_review_detects_changed_content_and_registration(case):
    root, review = case
    changed = copy.deepcopy(review)
    row = changed["candidatePacks"]["en-US"]["payload"]["functions"][0]
    row["title"] = "Wrong title"
    row["commands"].pop(0)
    row["transcript"][1]["text"] = "Wrong narrative"
    path = root / "assets/practice/affirmations.json"
    path.write_text('{"lines": ["changed"]}', encoding="utf-8")
    receipt = baseline.compare(root, changed)
    assert not receipt["matchingCommonSurface"]
    assert not receipt["registeredEnglishAssets"]["assets/practice/affirmations.json"]["matches"]
    assert {"title-personal", "public-spoken-cue", "candidate-exact-resolved"} <= set(
        receipt["differences"]
    )


def test_english_review_rejects_wrong_revision_dirty_and_public_claim(case, monkeypatch):
    root, review = case
    with pytest.raises(OCFError, match="unexpected app baseline revision"):
        baseline.compare(root, review, app_revision="c" * 40)
    changed = {**review, "coreRevision": "c" * 40}
    with pytest.raises(OCFError, match="Core revision"):
        baseline.compare(root, changed)
    with pytest.raises(OCFError, match="nonproduction"):
        baseline.compare(root, {**review, "productionAuthorized": True})
    monkeypatch.setattr(baseline.subprocess, "check_output", lambda *a, **k: baseline.APP_REVISION)
    with pytest.raises(OCFError, match="dirty"):
        baseline.compare(root, review)


def test_english_review_rejects_missing_registered_asset(case):
    root, review = case
    (root / "assets/practice/affirmations.json").unlink()
    with pytest.raises(OCFError, match="invalid or missing registered source"):
        baseline.compare(root, review)


@pytest.mark.parametrize(
    ("path", "field", "value", "message"),
    [
        ("packaging/regular-locale-pins.json", "english", {}, "registration inventory"),
        (
            "assets/personal/en-US.json",
            "template",
            {"id": "old"},
            "session template",
        ),
        ("assets/personal/en-US.json", "locale", "es", "Personal Function schema"),
    ],
)
def test_english_review_rejects_incompatible_existing_schema(case, path, field, value, message):
    root, review = case
    target = root / path
    document = json.loads(target.read_text(encoding="utf-8"))
    document[field] = value
    target.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(OCFError, match=message):
        baseline.compare(root, review)


def test_english_review_missing_route_inventory_is_reported_not_filled_in(case):
    root, review = case
    for relative, field, empty in (
        ("assets/practice/morning-cues.json", "subjects", {}),
        ("assets/catalog/function-guides.json", "guides", {}),
        ("assets/catalog/documentation-index.json", "functions", []),
        ("assets/personal/en-US.json", "functions", []),
    ):
        path = root / relative
        document = json.loads(path.read_text(encoding="utf-8"))
        document[field] = empty
        path.write_text(json.dumps(document), encoding="utf-8")
    receipt = baseline.compare(root, review)
    assert not receipt["matchingCommonSurface"]
    assert set(receipt["differences"]) == {
        "inventory-personal",
        "inventory-summary",
        "inventory-detail",
        "inventory-morning",
    }
