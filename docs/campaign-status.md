# Campaign status — v1.0 release preparation

| Campaign | Status | Evidence |
|---|---|---|
| A | Verified | CLI, exhaustive Life oracle, replay, wheel, fresh install scripts Windows/Ubuntu |
| B | Verified | FFT/direct, impulse, constant, symmetry, boundedness/replay and throughput |
| C | Verified | Independent scalar phase-by-phase reference (16 scenarios × 25 ticks), energy accounting, crowding/extinction, inheritance, lineage, matched founder and rollback; optional neutral control deferred |
| D | Verified | Real Chromium end-to-end passed; median redraw cadence 59.88 FPS on CI; local Chromium policy blocker resolved via CI |
| E | Verified | Matched-seed sweeps and cancellation, release experiments and real FFmpeg documentary-style encode, raw evidence and hashes |
| F | Gates verified on revision 2 | Six of six required jobs successful; release-prepared version metadata and evidence updated; exact-head CI required before merge |

Initial remote run: https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/46986098489 — four core jobs and scientific artifacts passed; browser setup failed before UI execution. Repaired matrix: https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/46987045886 — all six jobs successful, including browser and explicit install scripts. Verified implementation commit `950ba936b6e6ec14c42709b703c018097884bd2a`; release preparation changes metadata/docs and regenerates manifests. See PR #1 for exact-head verification and release authorization. No automatic merge or license grant.
