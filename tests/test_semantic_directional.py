"""Ordinary Core semantic planning and audio build, with synthetic PCM only."""

import shutil
import wave

import numpy as np
import pytest
from ocf_tools import audio_build, semantic_dsp


def fixture(origin=10, destination=11):
    level = {10: "ten", 11: "eleven", 12: "twelve", 15: "fifteen", 18: "eighteen", 21: "twenty-one"}
    start = f"focus-{origin}"
    end = f"focus-{destination}"
    way = "open" if destination > origin else "close"
    name = level[max(origin, destination)]
    event = {
        "id": "transition",
        "at": 5,
        "semantic": f"focus.{name}.{way}",
        "dsp": {"state": {"from": start, "to": end}, "transition_s": 4},
    }
    doc = {"source": {"format": "manual", "filename": None}, "timeline": [event]}
    times = [
        {
            "id": "transition",
            "at": 5.0,
            "end": 9.0,
            "spoken_units": [
                {
                    "semantic_kind": "count",
                    "unit_index": 1,
                    "start_seconds": 6.0,
                    "audible_end_seconds": 6.5,
                    "end_seconds": 6.6,
                }
            ],
        }
    ]
    profile = {
        "schema_version": "1.0",
        "id": "test",
        "version": "1.0",
        "initial_state": start,
        "seed": 0,
        "states": {
            start: {"mode": "preset", "preset": "OCF-BG-0012"},
            end: {"mode": "preset", "preset": "OCF-BG-0006"},
        },
        "transitions": {"curve": "equal-power", "fallback_seconds": 4},
    }
    return doc, times, profile


@pytest.mark.parametrize(
    "a,z",
    [
        (10, 11),
        (11, 10),
        (11, 12),
        (12, 11),
        (15, 18),
        (18, 15),
        (10, 12),
        (12, 10),
        (12, 15),
        (15, 12),
        (15, 21),
        (21, 15),
    ],
)
def test_real_semantic_planner_selects_B_without_override(a, z):
    d, t, p = fixture(a, z)
    program = semantic_dsp.plan_program(d, t, 14.0, p)
    assert len(program["directional_sweeps"]) == 1
    s = program["directional_sweeps"][0]
    assert (s["from"], s["to"], s["start_s"], s["end_s"]) == (a, z, 2.0, 10.5)
    assert (
        s["direction"] == ("L-to-R" if z > a else "R-to-L")
        and s["generator"]["version"] == "ocf-journey-directional-b-v1"
    )


def test_real_planner_anchored_count_then_bed_transition():
    d, t, p = fixture()
    e = d["timeline"][0]
    e.update(
        id="transition",
        semantic="focus.eleven.transition.open",
        after="spoken",
        timing={"anchor": "speech-end"},
    )
    e.pop("at")
    d["timeline"].insert(0, {"id": "spoken", "at": 4, "semantic": "focus.eleven.open"})
    t[0].update(id="spoken", at=4.0, end=6.6)
    t.append({"id": "transition", "at": 6.6, "end": 10.6})
    s = semantic_dsp.plan_program(d, t, 14, p)["directional_sweeps"][0]
    assert s["count_event_id"] == "spoken" and s["event_id"] == "transition"
    assert s["counts"][0]["audible_end_s"] == 6.5


@pytest.mark.parametrize(
    "case",
    [
        "uncounted",
        "initial",
        "waking",
        "sleep",
        "same",
        "disabled",
        "optout_profile",
        "optout_event",
        "frozen_source",
        "unmeasured",
        "existing_effect",
        "countdown",
        "no_semantic",
    ],
)
def test_ineligible_real_planner_paths_excluded(case):
    d, t, p = fixture()
    e = d["timeline"][0]
    u = t[0]["spoken_units"][0]
    if case == "uncounted":
        t[0]["spoken_units"] = []
    elif case == "initial":
        p["states"]["ordinary-waking"] = {"mode": "disabled"}
        p["initial_state"] = "ordinary-waking"
        e["dsp"]["state"] = {"from": "ordinary-waking", "to": "focus-10"}
        e["semantic"] = "focus.ten.transition"
    elif case == "waking":
        p["states"]["ordinary-waking"] = {"mode": "disabled"}
        e["dsp"]["state"] = {"from": "focus-10", "to": "ordinary-waking"}
        e["semantic"] = "session.return.complete"
    elif case == "sleep":
        e["semantic"] = "session.sleep.transition"
    elif case == "same":
        e["dsp"]["state"]["to"] = "focus-10"
    elif case == "disabled":
        p["states"]["focus-11"] = {"mode": "disabled"}
    elif case == "optout_profile":
        p["transitions"]["directional_sweep"] = False
    elif case == "optout_event":
        e["dsp"]["directional_sweep"] = False
    elif case == "frozen_source":
        d["source"]["snapshot"] = "existing-edition"
    elif case == "unmeasured":
        u["audible_end_seconds"] = None
    elif case == "existing_effect":
        e["role"] = "stereo-sweep"
    elif case == "countdown":
        u["semantic_kind"] = "final_countdown"
    elif case == "no_semantic":
        e["semantic"] = "bed.transition"
    assert not semantic_dsp.plan_program(d, t, 14, p).get("directional_sweeps")


def silence(path, rate, duration):
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"\0" * (round(rate * duration) * 4))


@pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
    reason="requires real PCM mixing tools",
)
@pytest.mark.parametrize("optout", [None, "profile", "frozen", "mute"])
def test_normal_audio_build_consumes_measured_default_not_a_second_bed(
    monkeypatch, tmp_path, optout
):
    d, t, p = fixture()
    rate = 8000
    duration = 14
    if optout == "profile":
        p["transitions"]["directional_sweep"] = False
    manifest = {
        "title": "Synthetic only",
        "language": "en-US",
        "background_audio": {"strategy": "none", "preset": None},
    }
    if optout == "frozen":
        manifest.update(id="OCF-AUDIO-9999", review_state="accepted")

    def narration(doc, out, **kwargs):
        silence(out, rate, duration)
        return {
            "duration": duration,
            "event_timing": t,
            "backend": "synthetic",
            "sample_rate": rate,
            "channels": 2,
            "cues": 1,
            "overlap_mode": "none",
            "timing_mode": "explicit",
        }

    monkeypatch.setattr(audio_build, "render_narration", narration)
    original = semantic_dsp.render_program

    def render(doc, event_timing, duration, profile, output, **kwargs):
        def synthetic(state, selection, seed, duration):
            source = tmp_path / (state + ".wav")
            silence(source, rate, duration)
            return source

        return original(
            doc, event_timing, duration, profile, output, render_state=synthetic, **kwargs
        )

    monkeypatch.setattr(semantic_dsp, "render_program", render)
    monkeypatch.setattr(audio_build, "_resolve_tags", lambda *a, **k: {})
    out = tmp_path / "output"
    result = audio_build.build(
        "synthetic",
        manifest_override=manifest,
        document_override=d,
        render_label="synthetic",
        out_root=out,
        formats=["wav"],
        sample_rate=rate,
        dsp_profile=p,
        background_gain=0.0 if optout == "mute" else 1.0,
        overwrite=False,
    )
    master = next(out.glob("*-master.wav"))
    with wave.open(str(master), "rb") as r:
        x = np.frombuffer(r.readframes(r.getnframes()), dtype="<i2").reshape(-1, 2)
    if optout:
        assert not result["semantic_dsp"].get("directional_sweep_render") and not x.any()
    else:
        proof = result["semantic_dsp"]["directional_sweep_render"]
        assert len(proof) == 1
        a, z = proof[0]["start_frame"], proof[0]["end_frame"]
        assert (a, z) == (2 * rate, round(10.5 * rate))
        assert not x[:a].any() and not x[z:].any() and x[a:z].any()


def test_reference_template_and_explicit_other_effect_and_ignored_return_excluded():
    doc, times, profile = fixture()
    doc["template"] = {"id": "frozen", "origin": "reference-derived"}
    assert not semantic_dsp.plan_program(doc, times, 14, profile).get("directional_sweeps")
    doc.pop("template")
    doc["timeline"].append(
        {"id": "own-journey-effect", "at": 5, "kind": "sweep", "role": "stereo-sweep"}
    )
    times.append({"id": "own-journey-effect", "at": 5})
    assert not semantic_dsp.plan_program(doc, times, 14, profile).get("directional_sweeps")
    doc["timeline"][-1] = {"id": "return", "at": 10, "semantic": "session.return.begin"}
    times[-1] = {"id": "return", "at": 10}
    assert not semantic_dsp.plan_program(doc, times, 14, profile).get("directional_sweeps")
