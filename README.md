# AetherLife

An offline-first artificial-life and computational ecology laboratory. **v1.5.0rc1 — Campaign K release candidate.** Campaigns A–J are merged; see the Campaign K PR for exact-head CI and merge status. Nine model IDs and fifteen built-in scenarios, interactive scientific canvas, deterministic CLI, portable checkpoints, reproducible matched-seed comparisons, optional acceleration and cinematic exports. No cloud services or LLM calls.

## Start

Python 3.11–3.13 (3.11/3.12 Windows/Linux verified in the revision-2 CI matrix). Install once with internet access for dependencies; use offline thereafter. FFmpeg is optional for video.

Windows PowerShell, from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
.\scripts\aetherlife.ps1 serve
```

Ubuntu/Linux:

```sh
sh scripts/install.sh
sh scripts/aetherlife.sh serve
```

Open <http://127.0.0.1:8765>. One local session; simulation state is owned by the Python server. Pick a scenario, edit parameters, apply/reset, play/pause/step, zoom/pan/inspect and compare conditions. Save/load portable NPZ checkpoints or export PNG. Preset changes require reset. Saved seed/config plus an uninterrupted tick sequence reproduce the model; paused brush commands are retained in the checkpoint. Multiple browser tabs share one session. Close the server when finished.

## Headless usage

After installation, run the same CLI via `.venv/bin/python -m aetherlife.cli` (Windows: `.venv\Scripts\python.exe -m aetherlife.cli`) or activate the venv and use `aetherlife`.

```sh
aetherlife list-presets
aetherlife run --preset predator-prey --seed 42 --steps 100 --stride 2 --out runs/demo
aetherlife resume --checkpoint runs/demo/checkpoint.npz --steps 20 --out runs/resumed
aetherlife sweep --preset scarcity-evolution --vary resource.regrowth=0.01,0.03,0.08 --seeds 1,2,3,4,5 --steps 100 --out runs/sweep
aetherlife export --run runs/demo --format png
aetherlife export --run runs/demo --format mp4 --fps 24
```

Use a new output directory every time. `--config '{"width":64,"height":64}'` overrides preset fields (shell quoting varies by OS). See [model reference](docs/models.md), [reproducibility](docs/reproducibility.md), [experiments](docs/experiments.md), [campaign status](docs/campaign-status.md), [evidence ledger](docs/evidence-ledger.md) and [release checklist](docs/release-checklist.md). The original handoff is in [docs/handoff.md](docs/handoff.md).

## Advanced artificial life (Campaign G)

Two-channel Lenia, SmoothLife, Gray–Scott reaction–diffusion, exact toroidal flocking, spatially heterogeneous resources, two-parent recombination and real/fixed8 genotype encoding. All new models support live visualization, checkpoints, CLI runs, experimental sweeps and PNG/MP4 export. Original model contracts and v1 checkpoint compatibility are retained. See [Campaign G contracts, experiments and limits](docs/campaign-g.md). The optional neutral-drift model remains deferred.

## Evolutionary discovery (Campaign H)

Explore real ecology model parameter spaces with novelty search, MAP-Elites and an equal-budget random-search control. Every candidate uses matched training seeds; selected elites use disjoint held-out seeds. Niche metrics, one-factor ablations, paired sign-flip tests, bootstrap intervals and Holm-adjusted p-values are exported with raw replicate records, validated plans, archive maps and state fingerprints.

```sh
aetherlife discover --plan examples/plans/discovery.json --out runs/discovery
aetherlife hypotheses --plan examples/plans/hypotheses.json --out runs/hypotheses
aetherlife niches --checkpoint runs/discovery/map-elites-heldout.npz
```

[Research methodology, input limits and observed results](docs/campaign-h.md) · [Local scientific results](docs/campaign-h-evidence/summary.json). The research engine is CLI-first and uses no extra dependencies. It does not evolve executable code, prove biological adaptation, or guarantee a search method beats random search. Campaign K adds bounded longitudinal diagnostics; no open-ended evolution claim.

## Verify

```sh
python -m pip install -r requirements-test-lock.txt
python -m pip install --no-deps .
python -m playwright install chromium
python -m pytest -q
python -m benchmarks.run
python -m examples.release_experiments runs/release
python -m examples.campaign_g_experiments runs/campaign-g
python -m benchmarks.campaign_g
python -m examples.campaign_h_experiments runs/campaign-h
```

FFmpeg export requires `ffmpeg` on PATH. The browser test requires working local Chromium navigation; do not skip it to certify v1.0. No scientific novelty, adaptation, consciousness or open-ended evolution claim is made. Copyright retained by owner; no redistribution license has been assigned.

Verified implementation: [CI matrix](https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/46987045886) and [actual Chromium screenshot/timing artifact](https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/46987045886/artifacts/15663670898). Release authorization and exact-head verification are tracked in [PR #1](https://github.com/SaridakisStamatisChristos/Aetherlife/pull/1).

Campaign G: [merged PR #2](https://github.com/SaridakisStamatisChristos/Aetherlife/pull/2), [final CI matrix](https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/46993329153).

## Campaign I — accelerated computing (v1.3.0rc1)

Ordinary installation requires no compiler or GPU. Life automatically selects the installed C++ extension, otherwise its exact vectorized NumPy stencil. The original implementation remains selectable as `--backend numpy`. The C++ extension uses SSE2 on x86-64 and a scalar tail/fallback. Native build is opt-in; use a C++ compiler and setuptools. Linux/macOS shell:

```sh
AETHERLIFE_BUILD_NATIVE=1 python -m pip install --no-deps .
aetherlife hardware
aetherlife run --preset life-highlife --steps 1000 --backend native --out runs/native-life
```

Windows PowerShell (with MSVC C++ build tools installed):

```powershell
$env:AETHERLIFE_BUILD_NATIVE = '1'
python -m pip install --no-deps .
Remove-Item Env:AETHERLIFE_BUILD_NATIVE
aetherlife hardware
```

Use the project's virtual environment Python. Optional `python -m pip install '.[jit]'` enables `--backend numba` (Life) and `--boids-backend numba` (boids). CUDA Life is experimental and opt-in: install a CuPy distribution matching your NVIDIA driver/toolkit, check `aetherlife hardware`, then use `--backend cuda`. No CUDA dependencies are required for normal installs; explicit unavailable backends report errors. There is no implicit GPU selection. CUDA uses an integer stencil with host transfers each tick; performance and hardware execution are not claimed without evidence. The boid JIT path remains opt-in; the NumPy default and original floating-point model semantics are preserved.

```sh
aetherlife sweep --preset scarcity-evolution --vary resource.regrowth=0.01,0.03 --seeds 1,2,3,4 --steps 100 --workers 2 --out runs/parallel-sweep
aetherlife discover --plan examples/plans/discovery.json --workers 0 --out runs/parallel-discovery
aetherlife hypotheses --plan examples/plans/hypotheses.json --workers 4 --out runs/parallel-hypotheses
```

`--workers 1` is the serial default; `0` detects up to four workers; explicit values 1–8 are accepted. Independent replicate seeds and stable result ordering are unchanged. Parallel sweeps finish the current bounded wave before cancellation; serial cancellation still occurs at tick boundaries. Search decisions are serial; only independent replicates are parallelized. See [Campaign I](docs/campaign-i.md) for precise contracts, measured speed, and verification limits.


## Campaign J — simulation cinema and creative handoff

Produce clean, frame-addressed, actual simulation footage without changing the model or requiring another simulation run. The exporter checks recorded frames, configuration and metrics against the source manifest. Choose a 1920×1080 landscape or 1080×1920 portrait output, or 640×360 preview. Smooth deterministic camera moves, exact integer tick-to-frame maps, multi-shot cuts and aspect-preserving placement. Optional silent H.264 MP4 is frame-count checked and fully decoded. No generated or interpolated simulation states.

```sh
aetherlife run --preset gray-scott-garden --steps 1000 --stride 20 --seed 42 --out runs/garden
aetherlife cinema --run runs/garden --plan examples/plans/cinema-gray-scott.json --out runs/garden-film --video
aetherlife cinema --run runs/garden --format portrait --fps 24 --out runs/garden-portrait --video
aetherlife brief --experiment runs/hypotheses --out runs/hypothesis-script
aetherlife brief --experiment runs/discovery --out runs/discovery-script
aetherlife brief --experiment runs/sweep --metric alive --out runs/sweep-script
```

Each cinema bundle contains lossless PNGs, a source-tick map, scene JSON, timeline, editorial SRT cues, narration text, AetherRendering narration-plan JSON, an AetherMotionStudio supplied-script file, and standalone Remotion/HyperFrames entry files (HyperFrames when video is requested). Existing receiver template registries do not natively ingest arbitrary AetherLife footage; use the standalone entry or external editing. The exported text plans are not timed speech; no TTS or external engine render is claimed. Briefs preserve actual negative/undefined research findings and cross-check descriptive quantities against matched replicate records.

[Campaign J usage, contracts, adapters, evidence and limits](docs/campaign-j.md) · [Observed demo evidence](docs/campaign-j-evidence/report.json). Run `python -m examples.campaign_j_experiments runs/campaign-j --research runs/campaign-i` after generating Campaign I research artifacts. The standalone command also works without `--research` to make the two films and sweep brief.

## Campaign K — longitudinal evolutionary research

Measure persistent first-born genome signatures, population turnover, effective diversity, probe-response repertoire, lineage depth and extinction across matched-seed studies of up to 10,000 ticks. Bounded checkpoint roundtrips, parallel execution, paired sign-flip tests and Holm correction preserve the original simulation kernels. The five-locus architecture has a fixed complexity ceiling; the reports explicitly do not establish open-ended evolution.

```sh
aetherlife longitudinal --plan examples/plans/longitudinal.json --out runs/longitudinal --workers 2
python -m examples.audit_longitudinal runs/longitudinal
aetherlife longitudinal --plan examples/plans/longitudinal-extended.json --out runs/longitudinal-extended --workers 2
python -m examples.audit_longitudinal runs/longitudinal-extended
```

[Campaign K methods, literature comparison and limitations](docs/campaign-k.md) · [Observed pilot and exploratory evidence](docs/campaign-k-evidence/). 22 distinct simulations, 38,000 ticks, plus independent uninterrupted replay. The first six-seed matched pilot produced no Holm-significant comparisons; all negative results are retained.
