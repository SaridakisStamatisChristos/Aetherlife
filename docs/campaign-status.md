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

## Successor campaign G — v1.1.0rc1

PR #1 merged after exact-head six-job verification, main `7158fd94d51717591ea1f0e5625e68041034e981`. New branch `feature/campaign-g` is isolated. G1–G7 implemented and locally verified; G8 integration, G9 legacy regression and G10 experiments verified locally (102 non-browser tests, 20 matched legacy trajectories, 66 complete nested manifests). First complete CI run passed; palette repair requires exact-head re-verification. See [Campaign G](campaign-g.md) for precise contracts, decisions, limitations and evidence. H–K successor below.

Campaign G final repaired exact-head run [46993329153](https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/46993329153) passed all six required jobs; PR #2 merged into main `37b9718c44796b831c9c6ba4734fe338ceaac6e7`.

## Successor campaign H — v1.2.0rc1

H1–H4 implemented and local scientific suite executed: novelty search/MAP-Elites/random control, held-out seeds, ecological niche metrics, paired hypotheses and ablations, versioned bounded CLI plans and evidence archives. H5 local verification and exact-head remote CI are separately tracked. See [Campaign H](campaign-h.md). Campaigns I–K remain unstarted. No automatic merge.

H5 local gate: 155/155 non-browser tests, 316 scientific simulations repeated byte-identically across 19 non-manifest artifacts, independent CSV audit and packaged CLI smoke passed. Exact-head full CI pending; no browser test waived.

H final exact-head CI [46998549956](https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/46998549956) passed all six jobs; PR #3 merged, main `791a934daffc50690694e94495dd4454d8483f67`.

## Successor campaign I — v1.3.0rc1

I1–I6 implemented and locally verified for CPU: profiled C++/SSE2/NumPy/Numba paths, exact Life differential, optional boid JIT, bounded spawn-based parallel research/sweeps, 632-simulation audit and actual benchmarks. I4 optional CUDA implementation present; real device execution unverified (no GPU/CuPy). I7 local gate 190/190 non-browser tests; remote full CI required. See [Campaign I](campaign-i.md). J–K successor below. No automatic merge.

Campaign I exact-head CI [47047553445](https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/47047553445) passed all six jobs; PR #4 merged into main `de6ccc1d93a3deef45e0e6b3ad9b738a70c0d11f`. GPU execution remains unverified.

## Successor campaign J — v1.4.0rc1

J1–J5 implemented: checksum-verified source PNG sequences, frame-addressed camera/timeline, silent fully decoded HD media, JSON interchange, receiving-engine narration inputs and standalone composition candidates, evidence-derived sweep/discovery/hypothesis briefs. J6 local gate: 240 non-browser tests on pure fallback; two real 192-frame HD videos verified; five plans passed isolated receiver validator; two Remotion entry syntax checks passed. Native sibling rendering unverified; no receiver repository changes. See [Campaign J](campaign-j.md). Exact-head full CI required before merge. K successor below.

J6 native re-verification: 240/240 with freshly rebuilt native extension, identical final briefs, pure wheel and installed cinema/brief CLI smoke successful. No mandatory previous CI gate removed.

## Campaign K

Base merged J `167d26b016a73acd94c57b558d0166bf576650a0`. K1–K6 implemented: explicit bounded OEE diagnostics and literature comparison; longitudinal observer; first-born signature provenance and persistence; matched controls and paired/Holm tests; independent measurement replay; packaging and full CI gates. 281 local non-browser tests pass (41 new); 38,000 distinct simulation ticks and 38,000 uninterrupted audit ticks, 129 pilot payloads reproduced across serial/two-worker execution. 2,733 provenance records and 942 population samples verified. Exact-head full CI pending; no automatic merge. See [Campaign K](campaign-k.md). No open-ended evolution or new structural complexity claim.
