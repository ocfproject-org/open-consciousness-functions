# Directional transition texture (Core)

For newly generated eligible explicit counted transitions, the shared default is
`ocf_tools.journey_directional_b.render_window`. The same underlying texture
and two time-varying combs used by the app-style directional example are in the
canonical `ocf_tools.directional_texture` module. The old example import remains
a compatibility entry point. Existing editions and audio are not rewritten.

An eligible transition is an explicit sweep with measured counts between
10↔12, 12↔15, or 15↔21; initial entry to Ten and return to C1 are excluded.
Generate the entire window once at 44.1 kHz with seed 90210, cutoffs 6500 then
10000 Hz, swapped on descent, lead zero, four-second tail, spatial enabled,
`gentle-full-width-v1`, and a single fixed directional gain. The old 0.35 UI
sweep level is the reference unity setting for the new gain; zero opts out.
Do not add a second pan, normalization, fade, or stretch. The actual measured
window dimensions, direction and complete recipe/source hashes form the cache
identity. Historical prepared mixes without the new generator identity continue
to use their recorded historical processing. The shared default does not itself
authorize new public sessions or updates to an existing edition.
