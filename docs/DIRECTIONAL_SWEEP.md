# Directional transition texture (Core)

For newly generated eligible explicit counted transitions, the shared default is
`ocf_tools.journey_directional_b.render_window`. The same underlying texture
and two time-varying combs used by the app-style directional example are in the
canonical `ocf_tools.directional_texture` module. The old example import remains
a compatibility entry point. Existing editions and audio are not rewritten.

An eligible transition is an explicit sweep with measured counts between
10↔11, 11↔12, 10↔12, 12↔15, 15↔18, or 15↔21. Initial entry to Ten
and return to C1 are excluded.
Generate the entire window once at 44.1 kHz with seed 90210, cutoffs 6500 then
10000 Hz, swapped on descent, lead zero, four-second tail, spatial enabled,
`gentle-full-width-v1`, and a single fixed directional gain. The old 0.35 UI
sweep level is the reference unity setting for the new gain; zero opts out.
Do not add a second pan, normalization, fade, or stretch. The actual measured
window dimensions, direction and complete recipe/source hashes form the cache
identity. Historical prepared mixes without the new generator identity continue
to use their recorded historical processing. The shared default does not itself
authorize new public sessions or updates to an existing edition.

The ordinary Core `semantic_dsp.plan_program` automatically selects a window
only when an authored eligible state pair and matching explicit directional
semantic event also have measured audible `semantic_kind: count` units. The
count can be in the state event or its exact speech-end anchored predecessor.
Uncounted bed changes, approach-only changes, generic sleep/waking events,
same-level states, disabled beds, reference-derived or reference-master editions
and explicit opt-outs are excluded. A profile transition or event DSP
`directional_sweep: false` opts out; a missing flag means the ordinary new
counted path selects B. Frozen registered editions and background mute retain
their original processing.

The sweep window starts four seconds before the first measured count and ends
four seconds after the final measured audible count. Insufficient or overlapping
windows are excluded rather than retimed. `audio_build.build` adds the selected
effect exactly once to the new PCM master, before the existing C1 finishing
step, independent of the bed crossfade. Existing PCM outside these windows is
byte-identical. No post gain, pan, limiter or normalizer is introduced. The
separate Journey mixer already consumes this recipe and does not call this
ordinary semantic master overlay. Dependency identities include the generator,
recipe and semantic selection source.
