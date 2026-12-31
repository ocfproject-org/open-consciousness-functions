"""Approved app-style full-width B effect, generated once for the measured window."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

VERSION = "ocf-journey-directional-b-v1"
RATE = 44100
SEED = 90210
TAIL_MS = 4000
DEFAULT_SWEEP_LEVEL = 0.35  # historical UI value; unity reference for B
GAIN_DB = {"L-to-R": -39.6971, "R-to-L": -39.5806}
ELIGIBLE = {
    (10, 11),
    (11, 10),
    (11, 12),
    (12, 11),
    (10, 12),
    (12, 10),
    (12, 15),
    (15, 12),
    (15, 18),
    (18, 15),
    (15, 21),
    (21, 15),
}


def eligible(event):
    return (
        event.get("kind") == "sweep"
        and (event.get("start_level"), event.get("end_level")) in ELIGIBLE
        and bool(event.get("counts"))
    )


def identity():
    """Hash exact generator and recipe; new code or parameters invalidate caches."""
    source = Path(__file__).with_name("directional_texture.py")
    recipe = {
        "version": VERSION,
        "rate": RATE,
        "seed_per_window": SEED,
        "cutoffs_hz": [6500, 10000],
        "spatial": True,
        "envelope": "gentle-full-width-v1",
        "lead_ms": 0,
        "tail_ms": TAIL_MS,
        "gain_db": GAIN_DB,
        "default_sweep_level": DEFAULT_SWEEP_LEVEL,
        "generator_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "recipe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    return recipe


def window_key(event, level):
    if not eligible(event):
        raise ValueError("ineligible directional texture window")
    env = event["sweep_envelope"]
    direction = event["direction"]
    if (
        direction not in GAIN_DB
        or direction != env["direction"]
        or env["start_ms"] != event["start_ms"]
        or env["end_ms"] - event["end_ms"] != TAIL_MS
        or env["fall_ms"] != TAIL_MS
        or not 0 <= level <= 1
    ):
        raise ValueError("unexpected measured B directional window")
    if (event["end_level"] > event["start_level"]) != (direction == "L-to-R"):
        raise ValueError("direction differs from counted route")
    frames = (env["end_ms"] * RATE + 999) // 1000 - (env["start_ms"] * RATE + 999) // 1000
    if frames <= TAIL_MS * RATE // 1000:
        raise ValueError("invalid B window length")
    return {"recipe": identity(), "frames": frames, "direction": direction, "level": float(level)}


def cache_identity(event, level):
    return hashlib.sha256(
        json.dumps(window_key(event, level), sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def render_window(event, level=DEFAULT_SWEEP_LEVEL):
    """Reset the seed per window, generate the two full-length textures, one gain."""
    k = window_key(event, level)
    return render_frames(k["frames"], k["direction"], level, rate=RATE)


def render_frames(frames, direction, level=DEFAULT_SWEEP_LEVEL, *, rate=RATE):
    """Shared DSP entry for an independently measured sample-bound window."""
    import numpy as np

    from . import directional_texture

    if type(frames) is not int or frames <= 4 * rate or type(rate) is not int or rate < 8000:
        raise ValueError("invalid measured directional frame window")
    if direction not in GAIN_DB or not 0 <= level <= 1:
        raise ValueError("invalid directional effect setting")
    if level == 0:
        return np.zeros((frames, 2), dtype=np.float64)
    rng = np.random.default_rng(SEED)
    old = directional_texture.texture(rng, frames, 6500, rate)
    new = directional_texture.texture(rng, frames, 10000, rate)
    up = direction == "L-to-R"
    if not up:
        old, new = new, old
    value = directional_texture.render(
        old,
        new,
        frames / rate,
        1 if up else -1,
        rate=rate,
        lead=0,
        tail=4.0,
        spatial=True,
        envelope="gentle-full-width-v1",
    )
    # ONE scalar, no post pan/fade/normalization. Preserve explicit level=0;
    # relative user sweep levels scale only this one scalar.
    return value * (10 ** (GAIN_DB[direction] / 20) * level / DEFAULT_SWEEP_LEVEL)
