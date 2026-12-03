# AetherLife

<p align="center">
  <img src="docs/readme-assets/hero.jpg" alt="AetherLife — actual multichannel Lenia, SmoothLife and evolutionary ecology simulations" width="100%" />
</p>

<p align="center"><strong>Artificial life · Evolutionary discovery · Computational ecology · Scientific cinema</strong></p>

<p align="center">
  <a href="https://github.com/SaridakisStamatisChristos/AetherLife/actions/runs/47053364794"><img src="docs/readme-assets/status.svg" alt="Final implementation CI 6/6 passed · v1.5.0rc1 · Python 3.11–3.13 · Windows and Linux · CPU-first" width="880" /></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#simulation-worlds">Worlds</a> ·
  <a href="#interactive-laboratory">Laboratory</a> ·
  <a href="#research-engine">Research</a> ·
  <a href="#performance">Performance</a> ·
  <a href="#scientific-cinema">Cinema</a> ·
  <a href="#verification-and-development-history">Verification</a>
</p>

**AetherLife is a local, deterministic laboratory for building and studying artificial worlds.** Explore cellular automata and continuous fields, watch digital organisms compete and reproduce, search ecological parameter spaces, test hypotheses across matched seeds, and turn measured simulation histories into cinematic footage.

All eleven original development campaigns (A–K) are implemented and merged. The current package is **1.5.0rc1**, not a separately published stable release. Normal operation requires no GPU, cloud service, paid API or LLM. Installation may require internet access; the installed laboratory runs offline.

## At a glance

| 9 model IDs | 15 presets | 281 local tests | 6/6 CI jobs |
| :---: | :---: | :---: | :---: |
| Discrete, continuous and agent systems | Editable, repeatable scenarios | Final non-browser regression suite | Final K implementation matrix |
| **10.91×** | **10,000 ticks** | **38,000 ticks** | **Full HD** |
| Highest measured CPU speedup on the tested host | Maximum supported longitudinal trajectory | 22 distinct pilot and follow-up simulations | Landscape and portrait cinematic exports |

## Quick start

**Requirements:** Python 3.11–3.13 (Windows and Ubuntu 3.11/3.12 verified in CI; local evidence on Linux 3.13). FFmpeg/ffprobe are optional for video, and a C++ compiler, Numba and CuPy are optional acceleration dependencies. Install Python and Git before starting.

```sh
git clone https://github.com/SaridakisStamatisChristos/AetherLife.git
cd AetherLife
```

**Windows — PowerShell**

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
.\scripts\aetherlife.ps1 serve
```

**Ubuntu / Linux**

```sh
sh scripts/install.sh
sh scripts/aetherlife.sh serve
```

Open **[http://127.0.0.1:8765](http://127.0.0.1:8765)** in your browser. The service binds to loopback; multiple tabs share the same local simulation session. Stop the server when finished.

For the remaining CLI examples, activate the project's virtual environment (`source .venv/bin/activate` on Linux or `.\.venv\Scripts\Activate.ps1` in PowerShell). Alternatively invoke `.venv/bin/python -m aetherlife.cli` or `.\.venv\Scripts\python.exe -m aetherlife.cli`. Use a **new output directory** for each experiment or export.

## Simulation worlds

![Nine actual simulated worlds, rendered from the current source with seed 42 and labelled simulation ticks](docs/readme-assets/worlds.jpg)

These are actual engine-generated state renders, not generated concept art. They show selected time steps, not proof of stable organisms or long-term persistence. The exact presets, configurations, ticks and source render hashes are recorded in [visual provenance](docs/readme-assets/provenance.json).

| Model ID | Dynamics | Built-in scenarios |
|---|---|---|
| `life` | Binary birth/survival rules, torus or dead edges | `life-classics`, `life-highlife` |
| `lenia` | Continuous ring-kernel growth | `lenia-rings` |
| `multi-lenia` | Two coupled continuous fields | `lenia-duet` |
| `smoothlife` | Smooth birth and survival responses | `smoothlife-rings`, `smoothlife-bloom` |
| `reaction-diffusion` | Gray–Scott chemical pattern formation | `gray-scott`, `gray-scott-garden` |
| `boids` | Local cohesion, separation and alignment | `boid-flock` |
| `ecology` | Resource uptake, movement, predation and reproduction | `forager-meadow`, `predator-prey` |
| `genetics` | Heritable five-locus traits, mutation and lineage | `scarcity-evolution`, `mutation-control` |
| `evolution` | Spatial resource heterogeneity, clonal/sexual inheritance and real/fixed8 genomes | `evolution-islands`, `evolution-clonal` |

[Model equations and contracts](docs/models.md) · [Advanced mechanisms and measured examples](docs/campaign-g.md) · [All preset JSON files](presets/)

## Interactive laboratory

![Actual earlier Chromium verification capture of the AetherLife laboratory, with scenario controls, live world, metrics, organism inspector and matched-seed comparison](docs/readme-assets/laboratory.jpg)

*Actual browser verification capture from the v1.0 laboratory. The same interface is retained and extended in later campaigns; this is not a mockup of a redesigned UI.*

The browser workstation provides model and preset selection, validated parameters, play/pause/step, adjustable speed, zoom/pan, cell and organism inspection, bounded metric histories, paused Life brush editing, preset import/export, portable checkpoint save/load, PNG export and matched-seed comparisons. New physics parameters apply on reset, not silently mid-run.

Advanced discovery, statistical analysis, longitudinal research and cinematic production are exposed through the CLI; they do not have a dedicated browser dashboard.

## Architecture

```mermaid
flowchart TD
    UI["Browser laboratory"] --> API["Local FastAPI server"]
    CLI["CLI · plans · presets"] --> CFG["Validated configuration + named RNG streams"]
    API --> CFG
    CFG --> CORE["Deterministic model engine"]
    subgraph Models["Nine simulation models"]
        DIS["Binary Life"]
        CONT["Lenia · SmoothLife · Gray–Scott"]
        BOID["Boid flocking"]
        ECO["Ecology · genetics · evolution"]
    end
    CORE --> DIS & CONT & BOID & ECO
    DIS --> ACC["NumPy / C++ SSE2 / Numba / optional CUDA"]
    BOID --> JIT["Reference NumPy / optional Numba"]
    CORE --> OBS["Completed-tick state + observations"]
    OBS --> STORE["Checkpoints · CSV · manifests · recorded frames"]
    CLI --> LAB["Sweep · discovery · hypotheses · longitudinal"]
    LAB --> CORE
    STORE --> LAB
    STORE --> FILM["Cinema · timelines · narration briefs"]
    FILM --> MEDIA["PNG / H.264 / interchange / external editing"]
```

The numerical engine is independent of the UI and export tools. Simulation state is owned by a single writer; independent replicate evaluations can be distributed to worker processes while their seed assignments and result ordering remain stable. The checkpoint format preserves model configuration, completed state, ancestry and random streams. Renderers observe states without changing the model rules.

| Layer | Implementation |
|---|---|
| Numerical core | Python, NumPy; optional C++/SSE2, Numba and experimental CUDA Life |
| Local UI | FastAPI, Uvicorn, native JavaScript/Canvas, WebSocket snapshots |
| Research | Finite plans, deterministic parameter search, paired statistics and lineage diagnostics |
| Storage | JSON/CSV/NPZ, checked manifests, immutable output directories |
| Cinema | Pillow, deterministic frame mapping, optional FFmpeg/ffprobe |
| Assurance | pytest, scalar oracles, replay audits, Playwright and cross-platform CI |

## Run your first experiment

```sh
aetherlife list-presets
aetherlife run --preset predator-prey --seed 42 --steps 100 --stride 2 --out runs/demo
aetherlife resume --checkpoint runs/demo/checkpoint.npz --steps 20 --out runs/resumed
aetherlife sweep --preset scarcity-evolution --vary resource.regrowth=0.01,0.03,0.08 --seeds 1,2,3,4,5 --steps 100 --out runs/sweep
aetherlife export --run runs/demo --format png
aetherlife export --run runs/demo --format mp4 --fps 24
```

For a different grid, pass a validated `--config` JSON object, e.g. `--config '{"width":64,"height":64}'` (shell quoting differs on Windows). `--stride` controls the recording interval; video FPS is a separate playback parameter. Never treat playback frames as independent scientific replicates.

## Research engine

AetherLife runs scientific searches and experiments against the actual ecology engines rather than synthetic fitness functions.

```mermaid
flowchart LR
    P["Versioned plan"] --> B["Bounded parameter space"]
    B --> R["Random control"]
    B --> N["Novelty search"]
    B --> M["MAP-Elites"]
    R & N & M --> S["Matched training seeds"]
    S --> A["Quality + diversity archives"]
    A --> H["Disjoint held-out seeds"]
    H --> E["Raw outcomes + evidence manifest"]
```

### Discovery and hypothesis testing

```sh
aetherlife discover --plan examples/plans/discovery.json --out runs/discovery
aetherlife hypotheses --plan examples/plans/hypotheses.json --out runs/hypotheses
aetherlife niches --checkpoint runs/discovery/map-elites-heldout.npz
```

- **Novelty search:** bounded exploration driven by descriptor distance.
- **MAP-Elites:** quality-diversity archives with one incumbent per occupied bin.
- **Random baseline:** equal candidate budget and matched training seeds.
- **Held-out evaluation:** selected candidates evaluated on disjoint seeds.
- **Niche analysis:** spatial occupancy, role overlap and trait diversity; absent-role quantities are undefined, not silently zeroed.
- **Statistics:** predeclared paired hypotheses, single-factor ablations, exact sign-flip p-values, bootstrap intervals and Holm adjustment.

### Longitudinal evolutionary research

```sh
aetherlife longitudinal --plan examples/plans/longitudinal.json --out runs/longitudinal --workers 2
python -m examples.audit_longitudinal runs/longitudinal
aetherlife longitudinal --plan examples/plans/longitudinal-extended.json --out runs/longitudinal-extended --workers 2
python -m examples.audit_longitudinal runs/longitudinal-extended
```

Observe first-born quantized genome signatures, ancestry (including both parents), persistence across sampled populations, turnover, effective diversity, standardized response repertoire and exact extinction. Plans are bounded, with matched controls and checkpoint roundtrips. The independent audit replays the trajectory and reconstructs the recorded measurements.

![Measured held-out quality and late confirmed signature counts from the Campaign H and K pilots](docs/readme-assets/research.svg)

**Scientific findings, not marketing claims:**

- The H suite ran 316 actual simulations per execution. Random search had the highest mean held-out selected quality in the single finite-budget pilot; none of the archives exceeded 3% coverage. More sophisticated search did not automatically win.
- The declared resource-regrowth comparison met its Holm-adjusted threshold (`p = 0.015625`) under the statistical assumptions. The other three H comparisons did not.
- The K pilot ran 18 matched simulations for 1,000 ticks each; four exploratory simulations ran for 5,000 ticks each. The combined 38,000 ticks were independently replayed. None of the three predeclared K comparisons met the adjusted 0.05 threshold.
- Novel signatures can arise through recombination without mutation. The fixed five-locus architecture has a finite representational ceiling; these diagnostics **do not establish open-ended evolution** or biological adaptation.

[Discovery methods and results](docs/campaign-h.md) · [H raw summary](docs/campaign-h-evidence/summary.json) · [Longitudinal methods and literature](docs/campaign-k.md) · [K pilot evidence](docs/campaign-k-evidence/pilot-summary.json) · [K exploratory evidence](docs/campaign-k-evidence/extended-summary.json)

## Performance

![Actual benchmark speedups relative to the original NumPy reference, measured on AMD EPYC 7763 with matched seeds](docs/readme-assets/performance.svg)

| Workload | Reference ticks/s | Accelerated ticks/s | Speedup |
|---|---:|---:|---:|
| Life 256², compiler-free vectorized NumPy | 965 | 3,095 | 3.21× |
| Life 256², C++ SSE2 | 965 | 5,546 | 5.75× |
| Life 1024², C++ SSE2 | 67 | 521 | 7.79× |
| Life 1024², Numba | 67 | 533 | 7.96× |
| Boids, 1,024 agents, Numba | 5.57 | 60.79 | 10.91× |

*Campaign I, AMD EPYC 7763, Linux, Python 3.13.5, NumPy 2.3.5; five matched seeds, full simulation steps, warm throughput. Terminal checkpoint hashes matched the reference on the measured host. These are workload-specific measurements, not guaranteed performance or SOTA claims.*

```sh
aetherlife hardware
aetherlife sweep --preset scarcity-evolution --vary resource.regrowth=0.01,0.03 --seeds 1,2,3,4 --steps 100 --workers 2 --out runs/parallel-sweep
aetherlife discover --plan examples/plans/discovery.json --workers 0 --out runs/parallel-discovery
aetherlife hypotheses --plan examples/plans/hypotheses.json --workers 4 --out runs/parallel-hypotheses
```

Serial is the default (`--workers 1`); `0` detects up to four workers and explicit counts 1–8 are accepted. Four warm workers achieved 4.09× on the measured eight-replicate workload; small cold workloads can be slower because of process startup. Research decisions remain serial; only independent replicates are parallelized.

<details>
<summary><strong>Optional acceleration setup</strong></summary>

Ordinary installation needs neither compiler nor GPU. Life selects the installed C++ extension automatically, otherwise the exact vectorized NumPy path. `--backend numpy` selects the original reference. `--backend` is only for Life and `--boids-backend` only for boids.

Linux/macOS shell (macOS not part of the CI matrix):

```sh
AETHERLIFE_BUILD_NATIVE=1 python -m pip install --no-deps .
aetherlife hardware
aetherlife run --preset life-highlife --steps 1000 --backend native --out runs/native-life
```

Windows PowerShell, with MSVC C++ build tools:

```powershell
$env:AETHERLIFE_BUILD_NATIVE = '1'
python -m pip install --no-deps .
Remove-Item Env:AETHERLIFE_BUILD_NATIVE
aetherlife hardware
```

Install optional JIT with `python -m pip install '.[jit]'`. Use `--backend numba` for Life and `--boids-backend numba` for boids. The latter remains opt-in because cross-platform floating-point bit equality is not established.

Experimental CUDA Life: install a CuPy distribution compatible with your NVIDIA driver/toolkit, inspect `aetherlife hardware`, then explicitly request `--backend cuda`. The GPU implementation transfers integer state between host and device each tick. **Actual GPU execution and speed are unverified**; unavailable explicit backends report errors. There is no implicit GPU selection.

</details>

[Acceleration contracts](docs/campaign-i.md) · [Raw benchmark trials](docs/campaign-i-evidence/benchmark.json) · [Serial/parallel equivalence](docs/campaign-i-evidence/equivalence.json)

## Scientific cinema

![Actual rendered cinematic frames from the Gray–Scott and evolutionary ecology demonstrations, at four playback times](docs/readme-assets/cinema.jpg)

*Actual Campaign J contact sheet. Both complete demos contain 192 frames at 24 fps and passed H.264 resolution, frame-count and full-decode checks; one is 1920×1080 landscape, the other 1080×1920 portrait.*

```mermaid
flowchart LR
    SIM["Recorded simulation"] --> V["Verify source checksums"]
    V --> CAM["Frame-addressed camera + shot plan"]
    CAM --> PNG["Lossless PNG sequence"]
    CAM --> T["Timeline + tick map + SRT"]
    PNG --> MP4["Optional silent H.264"]
    T --> J["Scene JSON + standalone entries"]
    J --> C["Creative editing / receiving engines"]
    DATA["Scientific results"] --> BR["Evidence-derived narration brief"]
    BR --> C
```

```sh
aetherlife run --preset gray-scott-garden --steps 1000 --stride 20 --seed 42 --out runs/garden
aetherlife cinema --run runs/garden --plan examples/plans/cinema-gray-scott.json --out runs/garden-film --video
aetherlife cinema --run runs/garden --format portrait --fps 24 --out runs/garden-portrait --video
aetherlife brief --experiment runs/hypotheses --out runs/hypothesis-script
aetherlife brief --experiment runs/discovery --out runs/discovery-script
aetherlife brief --experiment runs/sweep --metric alive --out runs/sweep-script
```

A cinema bundle contains original-state-derived lossless frames, exact source tick maps, multi-shot camera plans, timelines, editorial subtitles, checked manifests, optional silent MP4, scene-interchange JSON, and narration handoffs. No fabricated or interpolated simulation states are introduced.

| Receiving engine | Exported handoff |
|---|---|
| [AetherRendering](https://github.com/SaridakisStamatisChristos/AetherRendering) | Compatible text storyboard JSON; optional standalone HyperFrames entry for the actual footage |
| [AetherMotionStudio](https://github.com/SaridakisStamatisChristos/AetherMotionStudio) | Supplied-script Director input; standalone Remotion composition entry |

Native media-template registration and real rendering inside the sibling engines have **not** been verified. The text plans are not speech-aligned subtitles or synthesized narration; the demonstrated footage is silent. Use the existing receiver workflow or an external edit to combine footage and measured narration.

[Cinema documentation and integration instructions](docs/campaign-j.md) · [Measured media report](docs/campaign-j-evidence/report.json) · [Campaign J verification and media artifacts](https://github.com/SaridakisStamatisChristos/AetherLife/actions/runs/47050549459)

## Reproducibility and artifacts

Each run or study records its validated plan/configuration, seed, completed ticks, numerical measurements and a manifest of payload hashes. A typical run contains `config.json`, `manifest.json`, `metrics.csv`, `checkpoint.npz`, `summary.json`, optional lineage and recorded `frames/`. Research studies include raw replicates, aggregates and diagnostic data; cinema bundles add their scene/timeline and media checks.

Same-environment deterministic replay and matched-reference equivalence are tested. Do not assume bitwise equality across arbitrary Python, NumPy, CPU and video-toolchain versions. For longitudinal runs, intermediate model checkpoints are restored inside a live observer; ordinary `resume` continues model state, not the cumulative longitudinal observer. Interrupted studies must be rerun from their recorded plan.

[Reproducibility](docs/reproducibility.md) · [Release experiments](docs/experiments.md) · [Model reference](docs/models.md) · [Evidence ledger](docs/evidence-ledger.md)

## Verification and development history

**All A–K campaigns merged on main.** The final K implementation commit `237dee3640eaa4c40687faa734626a46a1d0661f` passed all six mandatory jobs in [run 47053364794](https://github.com/SaridakisStamatisChristos/AetherLife/actions/runs/47053364794) and was merged in `7f0ba7fde288dba9e915a43e4ceea3c26e926e44`. The 281 local non-browser tests passed with and without native acceleration; browser verification is a separate actual CI gate. These links describe verified implementation revisions, not a new verification claim for every documentation edit.

| Campaign | Capability | Merged change / successful CI |
|---|---|---|
| A | Discrete simulation, CLI, checkpoint replay | [PR #1](https://github.com/SaridakisStamatisChristos/AetherLife/pull/1) |
| B | Continuous artificial life | [PR #1](https://github.com/SaridakisStamatisChristos/AetherLife/pull/1) |
| C | Ecology, genetics, energy accounting | [PR #1](https://github.com/SaridakisStamatisChristos/AetherLife/pull/1) |
| D | Browser laboratory | [PR #1](https://github.com/SaridakisStamatisChristos/AetherLife/pull/1) |
| E | Experiments and media exports | [PR #1](https://github.com/SaridakisStamatisChristos/AetherLife/pull/1) |
| F | Production assurance and v1.0 | [PR #1](https://github.com/SaridakisStamatisChristos/AetherLife/pull/1) · [CI](https://github.com/SaridakisStamatisChristos/AetherLife/actions/runs/46987794526) |
| G | Multichannel fields, flocking, recombination | [PR #2](https://github.com/SaridakisStamatisChristos/AetherLife/pull/2) · [CI](https://github.com/SaridakisStamatisChristos/AetherLife/actions/runs/46993329153) |
| H | Discovery, matched hypotheses and archives | [PR #3](https://github.com/SaridakisStamatisChristos/AetherLife/pull/3) · [CI](https://github.com/SaridakisStamatisChristos/AetherLife/actions/runs/46998549956) |
| I | Acceleration, bounded parallel computing | [PR #4](https://github.com/SaridakisStamatisChristos/AetherLife/pull/4) · [CI](https://github.com/SaridakisStamatisChristos/AetherLife/actions/runs/47047553445) |
| J | Cinema and creative interoperability | [PR #5](https://github.com/SaridakisStamatisChristos/AetherLife/pull/5) · [CI](https://github.com/SaridakisStamatisChristos/AetherLife/actions/runs/47050549459) |
| K | Bounded longitudinal evolutionary research | [PR #6](https://github.com/SaridakisStamatisChristos/AetherLife/pull/6) · [CI](https://github.com/SaridakisStamatisChristos/AetherLife/actions/runs/47053364794) |

The six-job matrix covers Windows/Ubuntu with Python 3.11/3.12, real Chromium, and regenerated scientific artifacts. Native and JIT differential checks remain in the matrix; FFmpeg and ffprobe verify cinematic media.

<details>
<summary><strong>Run the verification suite and reproduce scientific artifacts</strong></summary>

From the repository root in an isolated virtual environment:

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
python -m examples.campaign_i_experiments runs/campaign-i
python -m examples.campaign_j_experiments runs/campaign-j --research runs/campaign-i
python -m examples.campaign_k_experiments runs/campaign-k --workers 2
python -m examples.audit_longitudinal runs/campaign-k
```

Install FFmpeg/ffprobe for media experiments. Install the optional native/JIT dependencies before running their respective benchmark lanes; inspect the [actual CI workflow](.github/workflows/ci.yml) for exact dependency setup. Use a functional Chromium environment for browser tests; inability to execute a required gate is not a pass.

</details>

## Documentation

| Topic | Guide |
|---|---|
| Design and original scope | [Master implementation handoff](docs/handoff.md) |
| Models and simulation contracts | [Model reference](docs/models.md) |
| Reproducible experiments | [Experiment methodology](docs/experiments.md) · [Reproducibility](docs/reproducibility.md) |
| Advanced artificial life | [G](docs/campaign-g.md) |
| Discovery and hypothesis research | [H](docs/campaign-h.md) |
| Native CPU acceleration and parallelism | [I](docs/campaign-i.md) |
| Cinematic export and creative handoff | [J](docs/campaign-j.md) |
| Longitudinal evolution and literature | [K](docs/campaign-k.md) |
| Historical project evidence | [Campaign status](docs/campaign-status.md) · [Evidence ledger](docs/evidence-ledger.md) · [Original release checklist](docs/release-checklist.md) |
| Visual sources | [Graphic provenance](docs/readme-assets/provenance.json) |

## Research boundaries and future directions

The optional neutral-drift model is deferred; boid count and research horizons are bounded; the genome and model rules do not evolve in structural length. Genuine open-ended evolution, consciousness, biological equivalence and algorithmic novelty are **not established**. Results may include extinction, empty fields and negative or inconclusive comparisons, and these remain in the evidence. Actual CUDA device verification, native receiving-engine integration, and variable-length evolvable mechanisms would be separate future work beyond the completed A–K roadmap.

Copyright retained by the owner; no redistribution license has been assigned. Existing dependencies retain their respective licenses.

---

<p align="center"><strong>AetherLife</strong> · Simulate what emerges. Measure what survives. Preserve what actually happened.</p>
