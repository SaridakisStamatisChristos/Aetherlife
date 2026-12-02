# Campaign status — RC1

| Campaign | Status | Evidence / remaining gate |
|---|---|---|
| A | PARTIAL | CLI + exhaustive Life oracle + replay + wheel build local; supported-platform clean install pending |
| B | VERIFIED locally | FFT/direct, impulse, constant, symmetry, boundedness/replay and throughput; cross-platform numerical checks pending |
| C | VERIFIED locally, partial scope | Energy/accounting, scalar oracle, crowding/extinction, inheritance, lineage, matched founder and rollback tests; full ecology differential oracle not implemented; optional neutral control deferred |
| D | PARTIAL | Working server, API and canvas code, API smoke + JS syntax passed; Chromium navigation blocked by administrator; browser behavior/visual quality and FPS unverified |
| E | VERIFIED locally, partial scope | Matched-seed sweeps and cancellation, release experiments and real FFmpeg encode, raw evidence and hashes; no narrated documentary |
| F | OPEN | Full Windows/Ubuntu matrix, browser and install script validation required; no release tag/merge until green and authorized |

Next: push candidate branch, open draft PR, observe required CI; resolve defects and rerun affected then full gates. A local Python 3.13 pass cannot replace 3.11/3.12 gates. The handoff's 16–24-hour estimate is not represented as elapsed work.
