"""Semantic selection and independent PCM overlay for new ordinary Core renders."""

from __future__ import annotations

import hashlib
import math
import os
import tempfile
import wave
from pathlib import Path

from . import journey_directional_b as b
from .utils import OCFError

_NAMES = {10: "ten", 11: "eleven", 12: "twelve", 15: "fifteen", 18: "eighteen", 21: "twenty-one"}


def _level(state):
    if not isinstance(state, str) or not state.startswith("focus-"):
        return None
    number = state.removeprefix("focus-")
    return int(number) if number.isdigit() else None


def _semantic_names(origin, destination):
    upper = _NAMES.get(max(origin, destination))
    if not upper:
        return set(), set()
    way = "open" if destination > origin else "close"
    # A specific level/direction declaration plus measured count roles is required.
    # Never classify a generic bed transition or match prose containing a numeral.
    stem = f"focus.{upper}"
    cues = {f"{stem}.{way}", f"{stem}.count.{way}", f"{stem}.count"}
    return cues | {f"{stem}.transition.{way}", f"{stem}.transition"}, cues


def _measured_counts(event, timing):
    row = timing.get(event["id"], {})
    result = []
    for unit in row.get("spoken_units", []):
        if unit.get("semantic_kind") != "count":
            continue
        a = unit.get("start_seconds")
        z = unit.get("audible_end_seconds")
        end = unit.get("end_seconds")
        values = (a, z, end, row.get("at"), row.get("end"))
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
            return []
        if not row["at"] <= a < z <= end <= row["end"]:
            return []
        result.append(
            {"start_s": float(a), "audible_end_s": float(z), "unit_index": unit.get("unit_index")}
        )
    if any(x["audible_end_s"] > y["start_s"] for x, y in zip(result, result[1:])):
        return []
    return result


def plan_sweeps(doc, events, timing, duration, profile, transitions, selections):
    """Default selection from authored state/semantic identity and measured spoken count units."""
    from .audio_build import _doc_is_original

    if (
        not _doc_is_original(doc)
        or (doc.get("template") or {}).get("origin") == "reference-derived"
        or profile["transitions"].get("directional_sweep") is False
    ):
        return []
    # Explicit Journey effect events own their own complete windows. A consumer
    # passing that document through semantic bed planning must not create a
    # second effect by also observing the bed's state directive.
    if any(e.get("kind") == "sweep" or e.get("role") == "stereo-sweep" for e in events):
        return []
    by_id = {e["id"]: e for e in events}
    selected = []
    for row in transitions:
        origin, destination = _level(row["from"]), _level(row["to"])
        if (origin, destination) not in b.ELIGIBLE or row.get("approach"):
            continue
        # Do not add to explicitly muted states, imported/reference masters, or
        # a separately rendered Journey effect already in the event stream.
        if any(
            selections[state]["mode"] != "preset"
            or selections[state].get("backend") == "reference-master"
            for state in (row["from"], row["to"])
        ):
            continue
        event = by_id[row["event_id"]]
        directive = event.get("dsp") or {}
        if (
            directive.get("directional_sweep") is False
            or event.get("role") == "stereo-sweep"
            or event.get("sweep_generator") is not None
        ):
            continue
        names, cue_names = _semantic_names(origin, destination)
        if event.get("semantic") not in names:
            continue
        count_event = event
        counts = _measured_counts(event, timing)
        if not counts and (event.get("timing") or {}).get("anchor") == "speech-end":
            preceding = by_id.get(event.get("after"))
            if (
                preceding
                and preceding.get("semantic") in cue_names
                and (preceding.get("dsp") or {}).get("directional_sweep") is not False
            ):
                measured = _measured_counts(preceding, timing)
                if measured and measured[-1]["audible_end_s"] <= row["start_s"] + 0.001:
                    count_event = preceding
                    counts = measured
        if not counts:
            continue
        start = counts[0]["start_s"] - 4.0
        end = counts[-1]["audible_end_s"] + 4.0
        if start < 0 or end > duration or end <= start:
            continue
        # Keep the full lead/tail; never retime counts or overlap another
        # semantic transition (including initial induction and waking return).
        if any(
            other is not row and other["start_s"] < end and other["end_s"] >= start
            for other in transitions
        ):
            continue
        if any(a["start_s"] < end and a["end_s"] > start for a in selected):
            continue
        # Some established profiles deliberately ignore waking DSP directives;
        # their actual authored return semantics still delimit the effect.
        if any(
            (other.get("semantic") or "").startswith(
                ("session.return", "session.sleep", "focus.ten.enter")
            )
            and other["id"] in timing
            and start <= float(timing[other["id"]]["at"]) < end
            for other in events
        ):
            continue
        selected.append(
            {
                "event_id": row["event_id"],
                "count_event_id": count_event["id"],
                "from": origin,
                "to": destination,
                "direction": "L-to-R" if destination > origin else "R-to-L",
                "start_s": start,
                "end_s": end,
                "counts": counts,
                "source": "measured-semantic-counts",
                "generator": b.identity(),
            }
        )
    return selected


def apply_sweeps(master: Path, windows):
    """Add one fixed-gain effect to the new PCM master, preserving all other bytes."""
    import numpy as np

    if not windows:
        return []
    fd, name = tempfile.mkstemp(prefix=".ocf-directional-", suffix=".wav", dir=master.parent)
    os.close(fd)
    scratch = Path(name)
    witness = []
    cache = {}
    try:
        with wave.open(str(master), "rb") as reader, wave.open(str(scratch), "wb") as writer:
            rate = reader.getframerate()
            total = reader.getnframes()
            width = reader.getsampwidth()
            if reader.getnchannels() != 2 or width != 2 or reader.getcomptype() != "NONE":
                raise OCFError("directional sweep requires ordinary stereo PCM16 master")
            writer.setparams(reader.getparams())
            rows = []
            for item in windows:
                if item["generator"] != b.identity():
                    raise OCFError("stale directional generator")
                start = round(item["start_s"] * rate)
                end = round(item["end_s"] * rate)
                if not 0 <= start < end <= total or (rows and start < rows[-1][1]):
                    raise OCFError("directional window outside master or overlapping")
                key = (end - start, item["direction"], rate)
                if key not in cache:
                    cache[key] = b.render_frames(end - start, item["direction"], rate=rate)
                rows.append((start, end, cache[key]))
                witness.append(
                    {
                        **item,
                        "sample_rate": rate,
                        "start_frame": start,
                        "end_frame": end,
                        "effect_sha256": hashlib.sha256(cache[key].tobytes()).hexdigest(),
                    }
                )
            for pos in range(0, total, 16384):
                count = min(16384, total - pos)
                raw = reader.readframes(count)
                if len(raw) != count * 4:
                    raise OCFError("truncated directional PCM master")
                hits = [
                    (max(pos, a), min(pos + count, z), a, fx)
                    for a, z, fx in rows
                    if a < pos + count and z > pos
                ]
                if not hits:
                    writer.writeframesraw(raw)
                    continue
                values = np.frombuffer(raw, dtype="<i2").astype(np.int32).reshape(-1, 2)
                for lo, hi, a, fx in hits:
                    changed = values[lo - pos : hi - pos] + np.rint(
                        fx[lo - a : hi - a] * 32768
                    ).astype(np.int32)
                    if np.min(changed) < -32768 or np.max(changed) > 32767:
                        raise OCFError("directional effect would clip; no normalization performed")
                    values[lo - pos : hi - pos] = changed
                writer.writeframesraw(values.astype("<i2").tobytes())
        os.replace(scratch, master)
    finally:
        scratch.unlink(missing_ok=True)
    return witness
