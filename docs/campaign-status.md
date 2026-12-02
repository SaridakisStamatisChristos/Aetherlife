# Campaign status — release candidate, revision 2

| Campaign | Status | Evidence / remaining gate |
|---|---|---|
| A | Verified core | CLI, exhaustive Life oracle, replay, wheel; first Windows/Ubuntu matrix passed; explicit install scripts pending revision-2 CI |
| B | Verified core | FFT/direct, impulse, constant, symmetry, boundedness/replay and throughput; first matrix passed |
| C | Verified locally | Independent scalar phase-by-phase reference (16 scenarios × 25 ticks), energy accounting, crowding/extinction, inheritance, lineage, matched founder and rollback; optional neutral control deferred |
| D | Partial | Server/API/JS syntax passed; local browser blocked by administrator; first CI browser setup failed because Ubuntu 26.04 is unsupported by locked Playwright; Ubuntu 24.04 pinned for revision 2 |
| E | Verified locally | Matched-seed sweeps and cancellation, release experiments and real FFmpeg documentary-style encode, raw evidence and hashes; first CI scientific job passed |
| F | Open | Revision-2 full matrix, browser and install-script checks pending; no release tag/merge until green and authorized |

Initial remote run: https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/46986098489 — four core jobs and scientific artifacts passed; browser setup failed before UI execution. Revision 2 includes all repairs and stronger gates.
