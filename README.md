# AetherLife

A CPU-only, offline-first artificial-life and computational ecology laboratory. **v1.1.0rc1 — Campaign G release candidate.** v1.0.0 is merged and retained; see the Campaign G PR for exact-head CI and merge status. Nine model IDs and fifteen built-in scenarios, interactive scientific canvas, deterministic CLI, portable checkpoints and reproducible matched-seed comparisons. No cloud services or LLM calls.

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

Two-channel Lenia, SmoothLife, Gray–Scott reaction–diffusion, exact toroidal flocking, spatially heterogeneous resources, two-parent recombination and real/fixed8 genotype encoding. All new models support live visualization, checkpoints, CLI runs, experimental sweeps and PNG/MP4 export. Original model contracts and v1 checkpoint compatibility are retained. See [Campaign G contracts, experiments and limits](docs/campaign-g.md). The optional neutral-drift model and research expansion H–K remain outside this campaign.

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
```

FFmpeg export requires `ffmpeg` on PATH. The browser test requires working local Chromium navigation; do not skip it to certify v1.0. No scientific novelty, adaptation, consciousness or open-ended evolution claim is made. Copyright retained by owner; no redistribution license has been assigned.

Verified implementation: [CI matrix](https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/46987045886) and [actual Chromium screenshot/timing artifact](https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/46987045886/artifacts/15663670898). Release authorization and exact-head verification are tracked in [PR #1](https://github.com/SaridakisStamatisChristos/Aetherlife/pull/1).
