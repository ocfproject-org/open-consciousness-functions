"""Exact approved B default, opt-out and filter/pan regressions."""

import numpy as np
import pytest

from scripts.ocf_tools import directional_texture as texture
from scripts.ocf_tools import journey_directional_b as b


def event(up=True, duration=68000):
    direction = "L-to-R" if up else "R-to-L"
    return {
        "id": "eligible",
        "kind": "sweep",
        "start_level": 10 if up else 12,
        "end_level": 12 if up else 10,
        "start_ms": 0,
        "end_ms": duration - 4000,
        "direction": direction,
        "counts": [{"number": n} for n in ([10, 11, 12] if up else [12, 11, 10])],
        "sweep_envelope": {
            "start_ms": 0,
            "end_ms": duration,
            "fall_ms": 4000,
            "direction": direction,
        },
    }


def test_default_eligibility_cache_and_optout():
    e = event()
    assert b.eligible(e) and b.eligible(event(False, 58000))
    assert not b.eligible({**e, "start_level": 1}) and not b.eligible({**e, "counts": []})
    assert not b.eligible({"kind": "bed-transition", "start_level": 10, "end_level": 12})
    assert not b.render_window(event(duration=5000), 0).any()
    assert b.cache_identity(e, 0.35) == b.cache_identity(e, 0.35)
    assert b.cache_identity(e, 0.35) != b.cache_identity(e, 0)
    assert b.cache_identity(e, 0.35) != b.cache_identity(event(False, 58000), 0.35)
    with pytest.raises(ValueError):
        b.render_window({**e, "direction": "R-to-L"})


@pytest.mark.parametrize(
    "up,duration,expected", [(True, 68000, -39.7844), (False, 58000, -39.8391)]
)
def test_approved_B_rms_pan_and_both_combs(up, duration, expected, monkeypatch):
    calls = []
    orig = texture.comb

    def witnessed(signal, delay, amount, rate):
        calls.append((amount, float(np.min(delay)), float(np.max(delay))))
        return orig(signal, delay, amount, rate)

    monkeypatch.setattr(texture, "comb", witnessed)
    x = b.render_window(event(up, duration))
    assert x.shape == (round(duration * b.RATE / 1000), 2)
    assert abs(20 * np.log10(np.sqrt(np.mean(x * x))) - expected) < 0.001
    assert [c[0] for c in calls] == [0.62, 0.28, 0.62, 0.28] and all(lo < hi for _, lo, hi in calls)
    assert np.isfinite(x).all() and np.max(np.abs(x)) < 0.1
    assert not x[0].any() and not x[-1].any()
    n = len(x)
    early = np.mean(x[n // 5 : n // 3] ** 2, axis=0)
    late = np.mean(x[n * 2 // 3 : n * 4 // 5] ** 2, axis=0)
    assert (
        (early[0] > 10 * early[1] and late[1] > 10 * late[0])
        if up
        else (early[1] > 10 * early[0] and late[0] > 10 * late[1])
    )


def test_each_compromised_comb_and_weak_pan_rejected(monkeypatch):
    e = event(duration=10000)
    correct = b.render_window(e)
    original = texture.comb
    for disabled in (0.62, 0.28):
        monkeypatch.setattr(
            texture, "comb", lambda s, d, a, r: s if a == disabled else original(s, d, a, r)
        )
        assert np.sqrt(np.mean((correct - b.render_window(e)) ** 2)) > 1e-4
    monkeypatch.setattr(texture, "comb", original)
    mono = np.mean(correct, axis=1)
    assert not np.allclose(correct, np.column_stack((mono, mono)))
