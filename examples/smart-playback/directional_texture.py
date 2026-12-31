"""Compatibility entry point for the canonical Core directional texture."""

import sys
from pathlib import Path

# Keep direct execution of these repo examples working without duplicating DSP.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from ocf_tools.directional_texture import comb, reference, render, smooth, smooth_sweep, texture

__all__ = ["comb", "reference", "render", "smooth", "smooth_sweep", "texture"]
