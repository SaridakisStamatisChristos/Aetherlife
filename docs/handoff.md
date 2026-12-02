# AetherLife — Master Implementation Handoff

**Version:** 1.0 specification · **Date:** 2 December 2026  
**Status:** Approved for implementation only upon the user's invocation in a new session. This is a design and execution handoff, not an implemented or tested product.  
**Target:** New standalone repository `AetherLife` under `SaridakisStamatisChristos`; verify that the repository exists or create it if authorized and supported. Do not modify another repository.  
**Release objective:** A usable, offline-first v1.0 artificial-life laboratory in a two-day engineering timebox, not an exhaustive research platform.  
**Operating principle:** Core simulation first; visual polish second; integrations and advanced research extensions after the release gate.

## 0. Copy-ready instruction for the next session

> Execute this AetherLife Master Implementation Handoff end to end. Use UCS-Pro R7, Trillion Developer++, Algorithm Foundry, Cognitive Expansion Operator v2.0, OmO Controller, Adversarial Reviewer, Assurance Kernel and Aether Synthesis where available and applicable. Discover actual skills and repository capabilities before claiming activation. Activate Trillion Protocol as a reasoning convention. Target repository: `https://github.com/SaridakisStamatisChristos/AetherLife`. Inspect it first; if it does not exist, create it only if authorized and supported, otherwise provide a ready-to-push project. Implement campaigns A–F in order with actual code, deterministic tests, independent differential checks, adversarial repair, benchmarks and usable documentation. Execute scoped tests during implementation and run the complete CI matrix at the end. Preserve all mathematical contracts and evidence. Do not weaken tests to obtain green CI. Do not ask for routine design decisions. No cloud services, paid APIs, mandatory GPU, Blender, or external LLM calls. The v1.0 release must work on Windows and Ubuntu, on CPU, offline after dependencies are installed. Prioritize a beautiful, responsive scientific visualization UI and rigorous experimental reproducibility. If blocked by tool permissions, unavailable execution environments or the timebox, return a precise checkpoint and remaining work; never fabricate verification or claim that incomplete features are complete. Do not merge a failing or unverified release branch. Use the user's explicit merge authorization or applicable repository workflow; preserve existing changes.

## 1. Product definition

AetherLife is a local artificial-life and computational ecology laboratory. It lets a researcher design a digital environment, seed populations, evolve heritable behavioral traits, observe emergent dynamics, compare experimental conditions, and export reproducible results. It also generates visually attractive simulations suitable for explanatory videos.

It is neither a biological organism simulator nor a claim to create consciousness, AGI, or genuine open-ended evolution. The v1.0 organisms are explicit, bounded computational models. Apparent intelligence, complexity and adaptation are hypotheses to measure, not marketing claims.

### 1.1 Release deliverables

- Four real simulation families: binary cellular automata; continuous Lenia-style cellular automata; resource-limited agent ecology; and population genetics/evolution experiments built on the ecology engine.
- At least six built-in scenarios with documented parameters, expected qualitative behavior and reproducible seeds.
- Interactive desktop-browser laboratory with live simulation, parameter editing, pause/step/reset, inspection, charts, presets and experimental comparison.
- Headless CLI with deterministic runs, parameter sweeps, checkpoints and replay from a recorded configuration and seed.
- Experiment artifacts: JSON configuration/manifest, CSV metrics, portable checkpoint format, PNG screenshots and optional MP4 export via installed FFmpeg.
- Install/run scripts for Windows PowerShell and Ubuntu/Linux shell, tests, CI, user guide and a research model reference.

### 1.2 Scope lock

Mandatory: local execution, reproducibility, numerical correctness, bounded resources, actual UI and meaningful experiments. Optional only after gates pass: neural controllers, sophisticated phylogenetic metrics, parameter heatmap previews, GPU backend, richer export themes.

Explicitly defer: 3D worlds, arbitrary organism scripting, autonomous code evolution, distributed clusters, internet access from organisms, web deployment, authentication, user accounts, cloud synchronization, elaborate databases, package marketplaces, claims of scientific novelty, and full biological realism. No organism may execute generated code or access the host filesystem/network. Genomes are bounded numerical data, not executable programs.

### 1.3 Timebox and priorities

Two days is a target, not a guarantee. Budget roughly 16–24 hours of effective engineering effort, dependent on tool access and CI. If time is limited, ship A, B, C, D essentials and E/F verification before optional refinements. Continuous automata and genetic experiments are required for the proposed v1.0 scope; if absent, explicitly label a reduced preview release, not v1.0. Never substitute placeholder UI controls or silent fake results.

## 2. Technology and architecture decisions

Use Python 3.11+ with NumPy as the scientific core; SciPy may be used for FFT/convolution and analysis where justified. FastAPI + Uvicorn provides a loopback-only local server. A small dependency-light TypeScript/Vite frontend with Canvas 2D and lightweight charts is preferred; use React only if it substantially simplifies state management. Use a single local process for v1.0, a single simulation owner per session, and no distributed infrastructure. Use Pillow for PNG output; FFmpeg is an optional external executable for MP4. pytest for Python tests; frontend unit tests and Playwright smoke tests where the environment supports a browser. Pin and lock tested dependencies and document licenses. Do not claim exact package version compatibility until installation and CI verify it.

Architecture:

```text
CLI / Local HTTP+WebSocket / Experiment runner
                     |
           Simulation session service
           (single writer, commands)
                     |
          Model registry + typed contracts
      _________|___________|_____________
     |         |           |             |
   Life      Lenia      Ecology       Genetics
     |         |           |             |
     +---------+-----------+-------------+
                     |
       Metrics / RNG / checkpoint / export
                     |
              Local run directory

Browser: Canvas rendering + controls + charts
         reads snapshots; never owns simulation state
```

Keep model logic independent of API, UI, filesystem and wall-clock time. Simulations receive an explicit random generator and configuration; they return or mutate owned state only under the documented tick contract. The UI can render a sampled snapshot, but skipping frames must never skip simulation steps or change results.

### 2.1 Repository structure

```text
AetherLife/
  README.md
  LICENSE                         # owner decides; do not silently assign a license
  AGENTS.md
  CLAUDE.md
  pyproject.toml
  requirements-lock.*             # selected actual lock format
  aetherlife/
    __init__.py
    cli.py
    core/
      contracts.py
      config.py
      rng.py
      registry.py
      session.py
      checkpoint.py
    models/
      life.py
      lenia.py
      ecology.py
      genetics.py
    analysis/
      metrics.py
      lineage.py
      sweeps.py
      statistics.py
    io/
      artifacts.py
      render.py
      video.py
    server/
      app.py
      protocol.py
  frontend/
    package.json
    package-lock.json
    src/
    tests/
  presets/
  examples/
  scripts/
    install.ps1
    install.sh
    aetherlife.ps1
    aetherlife.sh
  tests/
    unit/
    property/
    differential/
    integration/
    fixtures/
  benchmarks/
  docs/
    architecture.md
    models.md
    reproducibility.md
    experiments.md
    user-guide.md
    evidence-ledger.md
    campaign-status.md
    release-checklist.md
  .github/workflows/ci.yml
```

Names are proposed contracts; small justified changes are acceptable. Avoid scaffolding files without functionality. No license selection without owner guidance; if missing, document the default copyright situation and treat the release as private until decided. Pin a supported Python and Node version in CI; test Python 3.11 and 3.12 and Windows/Ubuntu initially.

## 3. Simulation contracts and reproducibility

All models implement `initialize(config, rng)`, `step(state, rng)`, `snapshot(state)`, `metrics(state)`, `serialize(state)` and `restore(payload)`. Define typed model-specific configurations and an explicit schema version. Reject invalid dimensions, parameters, unknown model IDs, malformed presets, nonfinite values and oversized requests before allocating memory. A `tick` is an integer; wall time and visualization frame rate are not simulation inputs.

Use a documented NumPy bit generator, e.g. PCG64, with explicit seeds and stable derived streams for initialization, movement, births and experimental replicates. Do not use global RNG, Python's randomized hash, unordered iteration, thread race outcomes or timing as simulation inputs. Preserve full RNG state in checkpoints. Record the bit-generator algorithm, package versions, model schema, seed, configuration hash and execution mode in manifests. Exact replay is required within a pinned supported environment; floating-point equality across platforms is not presumed. Binary/integer models should be exact when operation order is identical; continuous models use declared tolerances for cross-platform comparisons.

Checkpoint: a versioned JSON metadata envelope and numeric arrays in NPZ (load with `allow_pickle=False`), written atomically via same-directory temporary files. Validate dimensions, data types, resource limits, schema, checksums and finite values before restoring; do not accept pickle or executable objects. Do not silently restore a different model version. Limit compressed/decompressed sizes when loading external files. Run directories use validated generated IDs; do not accept path traversal from UI input.

Tick operations must be bounded by grid dimensions and population caps. v1 defaults: grid 128×128; maximum 512×512 for continuous/agent models and 1024×1024 for binary CA if memory guards permit; default population 250, maximum 10,000; default run limit 10,000 ticks; no unbounded sweep or recording. These are engineering defaults, not measured performance claims. Permit carefully validated changes through CLI flags. Empty populations are legal and extinction is a result, not an exception.

## 4. Model specifications

### 4.1 Model 1 — Binary cellular automata

State `A_t ∈ {0,1}^{H×W}`. Synchronous Moore-neighborhood update: for each cell, count eight neighbor positions from the previous tick, then apply configurable birth/survival sets `B/S`. Default Conway Life B3/S23. Support fixed-dead and toroidal boundaries. Require H,W ≥ 3 to avoid ambiguous repeated wrapped neighbor positions. Use `uint8` or bool state and a vectorized implementation; retain a simple nested-loop reference oracle. All reads occur from the old state; update into a distinct array.

Presets: blinker, glider, Gosper glider gun (if included, supply verified pattern fixture), HighLife B36/S23, random soup with a fixed seed. Support local brush editing while paused; edits become logged commands, or begin a new run branch.

Metrics: live-cell count, occupancy, births/deaths per tick, changed fraction, Shannon binary entropy (zero at occupancy 0 or 1). Do not label entropy as intelligence or biological complexity.

Verification: still lifes, 2-step blinker, 4-step glider displacement on a suitable torus, extinction, boundary behavior, exhaustive 3×3 states under selected rules and differential tests against the reference. Time O(HW), working memory O(HW).

### 4.2 Model 2 — Continuous cellular automata (Lenia-style)

State `A_t ∈ [0,1]^{H×W}` (floating-point). For v1 use a single scalar channel, toroidal boundaries and a normalized radially symmetric nonnegative kernel. For radius R, an illustrative ring kernel is `k(r)=exp(-(r-c)^2/(2w^2))` for normalized distance `r≤1` and zero otherwise. Validate R, c, w and normalize discrete weights so their sum is one; center-align the kernel for circular convolution. Compute `U = K * A` by FFT; use `G(u)=2 exp(-(u-μ)^2/(2σ^2))−1` and `A_next = clip(A + dt G(U), 0, 1)`. Require σ>0, dt>0, finite parameters, and a bounded kernel radius (less than half the smaller grid dimension). Expose growth center, growth width, time step, radius and ring shape. Cache kernel transforms only for identical configs/dimensions; invalidate on changes.

Do not present this limited implementation as canonical multichannel Lenia or guarantee stable organisms for arbitrary settings. Provide deterministic seed patterns and record actual survival behavior. Add a visually attractive validated preset if experimentation finds one, but do not hardcode a claimed stable creature without evidence.

Verification: normalized and symmetric kernel, impulse response alignment, FFT vs direct circular convolution on small grids, boundedness and finiteness over long runs, deterministic repeat and checkpoint replay within tolerance, zero/constant field behavior derived from actual growth function rather than assumed. Typical per-step complexity O(HW log(HW)), memory O(HW).

### 4.3 Model 3 — Resource-limited agent ecology

A discrete two-dimensional world with renewable resource field `R ∈ [0,Rmax]`, explicit agent IDs, positions, age, energy, species/role, parent ID and heritable numerical genome. Default roles: forager and predator; forager-only worlds are valid. Use struct-of-arrays NumPy storage or similarly transparent bounded structures. Use stable IDs (never recycle within one run), deterministic ordering and a spatial cell index built each tick. No arbitrary agent program execution.

Proposed genome: bounded food-attraction, avoidance, exploration, reproduction threshold and movement propensity. Predator genome can use prey-attraction in the corresponding slot. Record actual genotype and phenotype mapping; do not add genes that have no measurable effect. Fixed movement neighborhood (stay plus von Neumann directions) and toroidal or bounded topology. Multiple occupancy allowed with explicit capacity/resource rules; do not introduce ambiguous collision resolution.

Tick contract (document exact ordering):

1. Regrow resource by `R'=min(Rmax, R + g)` (or a precisely documented local logistic rule; pick one). Account for actual resource added after clipping.
2. Compute movement proposals from immutable start-of-phase state using local resources, visible prey/predators, bounded traits and deterministic RNG. Commit simultaneously; handle walls deterministically.
3. Foragers consume from destination cells up to available resource and per-agent intake. If multiple agents contend, use deterministic, documented allocation, e.g. proportional shares or stable-ID order; test conservation. Stable-ID ordering can introduce selection bias, so disclose and prefer symmetric proportional sharing for food.
4. Predators claim at most one eligible forager per tick, at most one successful claim per prey, via deterministic seeded ordering. Transfer a fixed bounded fraction of the prey's nonnegative energy; record dissipation and remove consumed agents. Resolve predation before reproduction. Do not grant energy without a modeled source.
5. Apply movement/metabolic costs and aging; remove agents with exhausted energy or reached lifespan. If cost exceeds remaining energy, subtract only available energy and record actual dissipation.
6. Eligible surviving agents reproduce subject to energy and population caps. Deduct offspring energy and explicit overhead from parent; offspring receives specified energy, mutated bounded genome, unique ID, age 0, and parent reference. Newborn agents do not act until next tick. If capacity prevents a birth, do not charge its energy cost.
7. Collect metrics, update lineage records and increment tick.

Energy accounting: resource and agent energy units are consistent within the model. Let `T = sum(R)+sum(E_alive)`. Then `T_next − T = actual regrowth − metabolic/movement losses − predation inefficiency − non-predation death losses − reproductive overhead − any explicitly modeled conversion loss`, within numeric tolerance. Food uptake and parent-to-child transfer are internal, not new energy. Record a per-tick ledger and enforce nonnegative resource/energy. This is accounting for the toy model, not biological thermodynamics.

Avoid O(N²) global agent comparisons. Use cell buckets and fixed-radius neighborhoods; cap density or use aggregated local statistics where possible. Predation claim processing must remain bounded under crowding; report worst-case costs honestly if candidate enumeration scales quadratically in one crowded cell. Benchmark sparse and pathological dense cases separately. Include population cap, extinction handling, age cap, and overflow checks for IDs/ticks.

Metrics: alive by role, births, deaths by cause, mean age/energy, total resource, per-tick energy residual, trait mean/std, spatial density and generation-depth distributions. Record only bounded data; aggregate old events or impose configurable event limits, reporting truncation. For experiments requiring complete ancestry, fail clearly or stop at configured limits rather than silently deleting needed lineage data.

### 4.4 Model 4 — Population genetics and evolution experiments

Build on ecology rather than duplicating agent logic. Asexual reproduction with per-gene mutation probability p, zero-mean Gaussian perturbation of scale σ, and clipping to each gene's documented bounds. Mutation occurs only during inheritance. At p=0, child genome equals parent exactly. Use a separate deterministic RNG stream. Parent/offspring ID, birth tick and generation depth are recorded. Genotypes are data and cannot access tools or host resources.

Selection arises from differential survival/reproduction; do not insert an arbitrary fitness reward while claiming ecological emergence. Optionally add an explicitly labeled synthetic selection experiment in which reproduction is proportional to a user-defined fixed numerical score; distinguish it from ecology. A no-selection neutral control (e.g. fixed-size Wright–Fisher-style asexual population with uniform parent sampling) is recommended for demonstrating drift. If implemented, define fixed N, synchronous generations, sampling with replacement and mutation; don't conflate its generation clock with ecology ticks.

Measure trait distributions, realized reproductive success, lineage depth, mutation counts and diversity using documented statistics. Continuous-trait diversity = per-gene variance or fixed-bin entropy with documented bins, not count of unique floating-point genomes. Report changes relative to neutral/control and multiple seeds, not from cherry-picked animation. No claim of adaptation without an operational criterion and repeatable evidence.

Verification: zero mutation, deterministic mutation, bounds, no duplicate IDs, acyclic lineage, age/generation consistency, population cap, complete extinction, exact replay, no energy creation, neutral control invariants, sensitivity to genome parameters and a test demonstrating at least one real gene-to-behavior effect.

## 5. Built-in scenarios

| Preset | Model | Objective / observable |
|---|---|---|
| `life-classics` | Binary CA | Reproduce documented oscillator and glider behavior |
| `life-highlife` | Binary CA | Compare changed rule dynamics; no guaranteed emergent structure |
| `lenia-rings` | Continuous CA | Explore ring kernels and growth parameters; characterize survival |
| `forager-meadow` | Ecology | Resource depletion, recovery and forager population dynamics |
| `predator-prey` | Ecology | Coupled populations; oscillation is possible, not guaranteed |
| `scarcity-evolution` | Genetics/ecology | Compare trait changes under low versus high regrowth |
| `mutation-control` | Genetics/ecology | Compare p=0 with nonzero mutation across matched seeds |
| `neutral-drift` | Genetics (if implemented) | Fixed-size neutral baseline |

Ship at least the first seven if all four model families are complete. Use human-readable JSON presets with schema versions. Include suggested runs, seeds, expected invariants, visual palettes and honest known failure modes (e.g., extinction). A preset is not a scientific result until actually executed.

## 6. User interface and visual quality

Create a polished scientific workstation, not a generic CRUD dashboard. Use an accessible dark palette, readable typography, responsive layout and a large interactive world canvas. A light theme may be added after the release gate. All controls must invoke actual behavior.

Main workspace: left scenario/model selector and parameter controls; center Canvas 2D world with zoom, pan, fit-to-view, overlays and click-to-inspect; right live population/resource/trait statistics; bottom timeline, run controls and export tools. Use distinct color/shape cues for species and colorblind-safe palettes. Continuous fields use perceptually ordered gradients; binary CA uses a simple high-contrast palette. Agents may render as small directional shapes or circles and resource as heatmap. Keep UI chrome separate from clean export frames.

Required interactions: play/pause, one step, reset with seed, speed/ticks per second, brush editing for binary model while paused, model/preset change, validated parameters, inspect agent/cell, metric selection, save/load checkpoint, save preset, run comparison and PNG export. Distinguish pending changes requiring reset from runtime-safe display settings. Avoid silently changing a running model's physics.

Target frontend rendering 30 fps on a modest machine for typical defaults; simulation throughput is independent. Use bounded snapshot cadence and a latest-frame policy for slow clients; send periodic state summary and sampled grid/agent snapshots, not full unbounded histories. Charts retain a bounded rolling history or downsample. Measure actual responsiveness and report hardware. UI must handle server disconnection, invalid parameters, empty populations, long running experiments and export errors.

## 7. CLI, local API and artifacts

Proposed CLI (exact flags can be refined before implementation, then document and test):

```bash
aetherlife serve --host 127.0.0.1 --port 8765
aetherlife list-presets
aetherlife run --preset predator-prey --seed 42 --steps 1000 --out runs/demo
aetherlife sweep --preset scarcity-evolution --vary resource.regrowth=0.01,0.03,0.08 --seeds 1,2,3 --steps 1000 --out runs/sweep
aetherlife resume --checkpoint runs/demo/checkpoint.npz --steps 200 --out runs/resumed
aetherlife export --run runs/demo --format png
aetherlife export --run runs/demo --format mp4 --fps 30
```

Use a clear dotted-key mapping for sweep parameters; validate names and values against model config. Set maximum combinations, replicates and estimated total tick budget; require explicit validated override for larger runs. Export must not imply all historical frames exist unless the run recorded them or can be deterministically replayed with the required model version. Record render stride and playback FPS separately from simulation ticks.

Suggested local API: `GET /api/models`, `GET /api/presets`, `POST /api/session`, `POST /api/session/{id}/command`, `GET /api/session/{id}/snapshot`, `GET /api/session/{id}/metrics`, `POST /api/session/{id}/checkpoint`, `POST /api/experiments`, `GET /api/experiments/{id}`, and WebSocket `/ws/session/{id}`. Use strict schemas and sequence numbers. Single writer serializes commands; commands return applied tick/revision or an explicit error. Snapshots represent completed ticks only. A pause must stop at a documented tick boundary; step while running is rejected or deterministically queued under a documented rule. Reject invalid/stale session IDs. Bound worker queues and experiment concurrency; cancellation should occur at tick boundaries and preserve a partial manifest. Default bind loopback only, validate Host/Origin for browser mutation endpoints, and do not expose unauthenticated write endpoints to LAN by default. Launch FFmpeg using argument arrays, no shell interpolation; provide clear fallback when absent.

Run artifacts:

```text
runs/<id>/
  config.json
  manifest.json
  metrics.csv
  checkpoint.json
  checkpoint.npz
  summary.json
  lineage.csv             # when enabled and applicable
  frames/                 # only if recorded, bounded
  preview.png             # when rendered
  film.mp4                # optional successful export
```

Manifest includes run ID, model/schema, config hash, seed, RNG type, dependency versions, platform, start/end timestamps (metadata only), requested/actual ticks, status, failure reason, output checksums and recording policy. Checkpoint JSON/NPZ should be committed coherently (e.g. immutable revision files plus atomic manifest pointer) so a crash cannot leave a mixed pair treated as valid. Mark partial/incomplete runs explicitly. Never overwrite prior run data silently.

## 8. Experiment methodology

Parameter sweeps use matched seed sets across conditions, immutable per-run configs and deterministic child seeds where needed. Export individual replicate rows plus summary: n, mean, median, standard deviation (with defined n=1 convention), min/max, and extinction frequency. Optional bootstrap intervals require a distinct recorded RNG seed and a documented method. Do not treat temporally correlated ticks as independent replicates. No unsupported significance, causality or novelty claims.

Release experiments: (1) verify CA patterns; (2) compare two Lenia parameter settings with fixed seeds; (3) compare low vs high regrowth with at least five seeds; (4) compare predator-present vs predator-absent with matched starting foragers; (5) compare zero vs nonzero mutation. For each, save exact command, config, seed set, raw artifacts, metric definitions, failures and limitations. Results can be null or negative. Do not alter seeds after inspecting outcomes without marking the run exploratory. Include one clean documentary-style exported simulation if FFmpeg is available.

## 9. Campaign execution plan

### Campaign A — Foundations and discrete simulation (roughly 3–4 hours)

A1. Inspect/create target repo, define contracts, project layout, dependency setup, scripts and minimal CLI. Add `AGENTS.md`, `CLAUDE.md`, evidence ledger and campaign tracker.  
A2. Implement RNG/config/registry, binary CA, reference implementation, fixtures and tests.  
A3. Implement headless run, metric collection and versioned checkpoint/replay with validation.  
A4. Verify deterministic behavior and differential tests, commit scoped result.

**Gate A:** fresh installation, CLI runs Life presets, exact oracle agreement, checkpoint/resume equality, invalid inputs rejected. No API dependency inside models.

### Campaign B — Continuous artificial life (roughly 2–3 hours)

B1. Implement kernel, direct convolution oracle, FFT engine, parameter validation and caching.  
B2. Add presets and numeric metrics; run empirical parameter examples.  
B3. Verify impulse alignment, direct-vs-FFT, boundedness, finite results and replay. Measure CPU throughput.

**Gate B:** all A gates preserved; continuous model works and is honestly documented; no fabricated stable-creature claims.

### Campaign C — Agent ecology and evolutionary experiments (roughly 4–6 hours)

C1. Resource field, agent storage, movement, local spatial index and deterministic tie-breaking.  
C2. Food uptake, predation, cost/age/death, reproduction and exact accounting ledger.  
C3. Heritable traits, mutation, lineage and population genetics metrics; neutral control if feasible.  
C4. Implement ecological presets, adversarial crowded/extinct/zero-resource cases, differential tests for small worlds and sensitivity tests.  
C5. Run deterministic experiments and profile; repair bottlenecks only when evidence warrants it.

**Gate C:** ecological invariants, energy accounting, population limits, meaningful genetics, checkpoint/replay, and no silent model drift. If neutral control is deferred, document it as optional; core genetics is mandatory.

### Campaign D — Interactive laboratory (roughly 4–5 hours)

D1. Implement local API, session command serialization and bounded WebSocket snapshots.  
D2. Build dashboard and responsive Canvas world renderer; implement real controls.  
D3. Add live metrics, inspector, brush editing, preset/checkpoint handling and comparison view.  
D4. Validate end-to-end UI flows and graceful error handling, including disconnection and pause/step.

**Gate D:** user can install, open local browser, select all models, run/pause/step/reset, inspect and view meaningful metrics without manual JSON editing. Browser smoke evidence required where environment supports it; otherwise explicitly flag blocker.

### Campaign E — Scientific experiments and exports (roughly 2–3 hours)

E1. Parameter sweeps, replicate aggregation, progress and cancellation.  
E2. CSV/JSON artifacts, PNG export and optional deterministic MP4 rendering; FFmpeg detection.  
E3. Execute release experiment set, generate reproducible examples and evidence ledger.  
E4. Provide documentation and benchmark scripts with raw results.

**Gate E:** experiment command works, replicate exports align with manifests, comparison UI operates, PNG valid, MP4 verified if FFmpeg available. Optional dependency absence is reported rather than silently ignored.

### Campaign F — Adversarial verification and v1.0 release (roughly 2–3 hours)

F1. Audit architecture, RNG ordering, numerical tolerances, ownership, file handling, resource limits and honest scientific claims.  
F2. Run full unit/property/differential/integration suites, browser tests, packaging and cross-platform CI.  
F3. Repair genuine defects and rerun affected tests followed by the full suite.  
F4. Verify fresh install commands, README screenshots only if actually generated, release artifacts and checklist. Record commit SHA, CI run links/status and unresolved issues. Prepare release branch/PR and merge only with authorized workflow and successful verification.

**Gate F:** release checklist complete; otherwise label preview or release candidate and list failed/missing gates. No version inflation.

## 10. Verification and performance protocol

Testing layers: unit tests for precise operations; reference/differential tests for CA, convolution and small-world ecological phase logic; property tests for bounded state, conservation, deterministic replay and valid lineage; integration tests for CLI, API and artifacts; browser tests for core interactions. Add adversarial fixtures for tiny/max dimensions, empty and dense populations, zero regrowth, zero mutation, high mutation, bad types/NaN/Inf, invalid configs, malformed checkpoint, repeated reset, concurrent pause/step, path traversal and cancellation. Never use a test that merely checks a function exists when semantic behavior can be checked.

Minimum performance workloads (targets, not measured results):

| Workload | Target on documented ordinary CPU |
|---|---|
| Binary CA 256×256 | 100 ticks/s |
| Continuous CA 128×128 | 20 ticks/s |
| Ecology 128×128, 1,000 agents | 20 ticks/s |
| Ecology dense 10,000 agents | bounded memory, no hang; report actual rate |
| UI default live view | approximately 30 fps rendering, no unbounded queue |

Use warm-up, repeated trials, median/p95 timing where appropriate, fixed seeds and stable workloads. Record CPU, memory, OS, Python/NumPy versions and configuration. Separate simulation, serialization, rendering and export timings. These thresholds guide engineering, not hard CI requirements on noisy shared runners. CI should check functional correctness and broad timeout/resource regressions; report unachieved performance targets explicitly. Do not claim SOTA without equivalent baselines and current prior-art analysis.

CI: Linux and Windows CPU runs for supported Python versions, frontend install/build/test with locked dependencies, integration smoke, browser smoke on at least one supported runner, release example run. Minimal permissions; pin action versions according to actual supported configuration, preferably immutable SHAs where practical. Do not skip required tests to manufacture a green build. A green check only supports tests that actually ran. Record cancelled/skipped checks separately. Keep full suite for release; run focused tests on each campaign. No secrets or paid services required.

## 11. Agent instructions (include in AGENTS.md and CLAUDE.md)

- Treat this handoff, model contracts and tests as normative until an explicit, documented revision. Read campaign status, evidence ledger and current repository state before editing. Do not reread unrelated history.
- Implement the smallest coherent real feature; core first, presentation second. No placeholder functions, fake data, unimplemented buttons or invented benchmarks.
- Maintain a single writer for simulation state, stable ordering, explicit RNG and bounded memory. Never weaken scientific semantics to gain speed.
- Before claiming completion, execute relevant tests, inspect failures, repair causes and record evidence. Do not present code generation as execution. Distinguish local verified, CI verified, unverified and blocked.
- Use available specialist plugins as appropriate; do not claim inaccessible agents ran independently. Aether Synthesis can reconcile available expertise, not override the project contracts.
- Preserve user work and existing commits; no destructive history rewrites. Keep changes reviewable and campaign commits descriptive. Avoid unrelated repositories.
- Update `docs/campaign-status.md` after each subcampaign with status, commit, test command/results, blockers and exact next action. Use `docs/evidence-ledger.md` for observations, not promotional claims.
- If a new session is required, provide a compact forward-only handoff. Do not promise background execution. Do not repeat completed campaigns unless evidence shows a regression.

## 12. Release acceptance checklist

- [ ] All four model families are implemented and usable; mandatory presets present.
- [ ] Exact discrete tests and documented continuous tolerances pass.
- [ ] Ecological conservation and lineage invariants pass under adversarial cases.
- [ ] Seeds and checkpoint/replay verified; artifact schema/version documented.
- [ ] Real local UI supports all mandatory core interactions.
- [ ] CLI sweeps and comparison exports run with reproducible results.
- [ ] PNG export works; MP4 works where FFmpeg is installed, otherwise clear fallback.
- [ ] Windows and Ubuntu installation tested through CI or actual environments; evidence links recorded.
- [ ] CPU performance measured and target misses disclosed.
- [ ] Resource limits, file validation, local bind and command boundaries reviewed.
- [ ] Documentation includes install, usage, model equations, limits and scientific interpretation.
- [ ] Full CI successful with required checks actually executed; failures/skips disclosed.
- [ ] Release/merge authorization respected; license decision recorded if supplied by owner.

## 13. Post-v1 roadmap (do not implement before release)

G — richer artificial-life mechanisms: multichannel Lenia, SmoothLife, reaction–diffusion, boids, spatially heterogeneous resources, sexual recombination and alternative genotype encodings.  
H — research expansion: novelty search, quality-diversity archives, ecological niche metrics, ablation studies, automated hypothesis experiments and statistical comparison.  
I — acceleration: profiling-driven Numba/C++/SIMD, optional CUDA, deterministic parallel batch runs; preserve reference semantics.  
J — creative integration: clean frame sequences, timeline and JSON scene export for AetherRendering/AetherMotionStudio, narration-ready experiment summaries.  
K — advanced research: explicit criteria for open-ended evolution, long-duration bounded experiments and model comparison with established artificial-life literature. Treat these as research questions rather than promised discoveries.

## 14. Decisions and unresolved points

The architecture, four model families, seven required scenarios, model rules, resource limits, proposed CLI and time budgets are defaults selected in this handoff to fit the user's two-day objective. They are not existing repository facts. The previous inventory showed no repository named AetherLife, but other projects were not audited internally for overlapping code. No repository has been created or modified by this handoff. No implementation, benchmark, experiment, package installation or CI run has been executed. The license, exact dependencies, available compute environment and actual performance remain unverified. If reuse of existing project components is proposed, verify licensing and semantic compatibility first; do not import unrelated engines merely because they exist.

**End of handoff.**
