# Campaign G — Richer artificial-life mechanisms

Base: v1.0.0, merged main commit `7158fd94d51717591ea1f0e5625e68041034e981` (verified release source tree `4b43d918405e95e0f45b433b5ac1804b4ac2b893`). This branch prepares 1.1.0rc1. Campaign G implements every mechanism named in the post-v1 roadmap; H–K remain separate campaigns.

## Contract and evidence ledger

| Requirement | Implementation | Acceptance evidence | State before remote CI |
|---|---|---|---|
| G1 two-channel Lenia | `advanced.multi_step`, `multi-lenia` | independent direct circular convolution and scalar growth oracle; coupling extremes, replay | Local verified |
| G2 SmoothLife | `smooth_kernels`, `smooth_step`, `smoothlife` | signed-offset scalar oracle; kernel normalization, bounds and replay; ring and patch initializations | Local verified |
| G3 reaction–diffusion | `gray_scott`, `reaction-diffusion` | scalar five-point stencil oracle, equilibrium, explicit-step bound and replay | Local verified |
| G4 flocking | `boid_step`, `boids` | independent scalar pairwise oracle, wrapping, coincident agents, empty flock and dense cap tests | Local verified |
| G5 heterogeneous ecology | `fertility`, `evolution` | exact homogeneous/clonal equivalence to original ecology; spatial regrowth/ledger check | Local verified |
| G6 two-parent recombination | `evolution_birth`, secondary lineage | scalar energy accounting, inheritance, disjoint role/cell pairing, cap, rollback, mutation, ancestry attack tests | Local verified |
| G7 alternative genotype | `encode`, `decode`, fixed8 | uint8 alleles, exact zero-mutation inheritance, genotype/phenotype validation, comparison to real encoding | Local verified |
| G8 integration | CLI, API, Canvas, artifacts, checkpoints, all presets | real headless/API runs; extended browser suite and full Windows/Ubuntu matrix required | Local verified; first remote browser/platform matrix passed; exact-head repair verification pending |
| G9 regression | original model semantics and checkpoints | 20 original vs new 100-tick trajectories byte-identical on same environment; four real v1 checkpoint fixtures; original suite preserved | Local verified |
| G10 experiments and exports | `examples/campaign_g_experiments.py`, `benchmarks/campaign_g.py` | actual complete runs, matched seeds, raw timings, FFprobe, visual inspection | Local verified |

No network/LLM/GPU dependencies added; native NumPy, browser JavaScript and Pillow are retained. The model IDs are additive; original configuration keys, RNG stream order, checkpoint schema/model version and tick semantics are unchanged. v1.1 can restore v1.0 checkpoints; v1.0 cannot restore new model IDs, as intended. No license assignment, no hidden services, no SOTA claim. Existing campaign evidence is not a substitute for re-execution on this branch.

## Mathematical specifications

### G1 — Coupled two-channel Lenia-style CA

States A and B in [0,1]^(H×W), same normalized ring kernel K as v1.0 Lenia. With coupling q in [0,1], U=K*A and V=K*B (circular convolution); A receives (1−q)U+qV and B receives (1−q)V+qU. Each channel has separate Gaussian growth center and width; both use old state and the same dt. Update with clip(old+dt G(input),0,1). At q=0 channels are independent, not required to have identical growth parameters. No channel mass conservation assumption. O(HW log(HW)) time and O(HW) scratch, bounded kernel cache. Teal and rose channel mixture; inspector exposes both channels. Initial rings deterministic, independent of seed. This is a deliberately limited two-channel Lenia-style implementation, not a claim of full canonical multi-kernel Lenia.

### G2 — SmoothLife-style relaxation

Use normalized soft inner disk I and outer annulus O, derived from radial weights clip(r+.5−distance,0,1); the annulus subtracts the inner disk weight. FFT yields inner mean m and outer mean n. Define sigmoid S(x;t,a)=1/(1+exp(−4(x−t)/a)); exponent clipped at ±700 for numerical safety. Let q=S(m;.5,alpha_m), then interpolate low and high birth/survival thresholds using q. Target is S(n;low,alpha_n)·(1−S(n;high,alpha_n)); update A'=clip((1−dt)A+dt·target,0,1). All thresholds bounded and ordered; 1<=inner<outer<min(H,W)/2. This is the explicitly documented relaxation discretization, not a claim of exact reproduction of every SmoothLife variant. O(HW log(HW)) per tick. The original rings can decay; the patch seed uses bounded PCG64-generated soft disks. Both are available. No claimed immortal or stable creature.

### G3 — Gray–Scott reaction–diffusion

U substrate and V product. On a periodic unit-spacing lattice, L is the five-point Laplacian. U'=clip(U+dt(Du·LU−UV²+F(1−U)),0,1); V'=clip(V+dt(Dv·LV+UV²−(F+k)V),0,1). Synchronous explicit Euler; the configuration enforces dt·max(4Du+1+F,4Dv+F+k)<=1 as a sufficient nonnegative-coefficient bound on the model domain. Clipping is explicit (upper bound can be active), so no conservation or unclipped PDE accuracy claim. O(HW) time/memory. V is the main field; U is a separate validated array. One central patch or up to 64 seeded spots. Violet V intensity and teal U depletion. Inspect both fields.

### G4 — Exact local boid flocking

Continuous y/x positions on a torus, velocity vectors, fixed population N<=1024, dt=1. Each boid uses all distinct neighbors within perception radius (inclusive), using the minimal-image displacement; exactly half-box displacement chooses the negative image. Cohesion is mean displacement, alignment is mean velocity difference, separation is mean negative displacement divided by max(squared distance,1e-12) for noncoincident neighbors strictly within separation radius. Weighted sums are added to old velocity, speed is clipped by Euclidean norm, position advances and wraps. Empty neighborhoods contribute zero; coincident agents have no defined separation direction and contribute zero separation. All reads are from old arrays. Chunked 64-row vectorized exact all-pairs calculation, O(N²) work/O(64N+HW) scratch; this is not an asymptotically scalable spatial-index solver. N is capped before allocation. No forces, reproduction, food or energy claimed for boids. Background is normalized cell occupancy counts (sum=1 if N>0, else 0), with true position/velocity arrows. Polarization is norm of mean unit heading (stationary agents contribute zero), in [0,1] up to roundoff. No claim that polarization alone measures intelligence.

### G5–G7 — Heterogeneous resources, recombination and encoded genotype

`evolution` reuses v1 ecology movement, food sharing, predation, cost/age/death and accounting phases, and adds a distinct birth policy. Actual regrowth is clipped at rmax from g·M(y,x), where M=1+contrast·cos(2πy/H)·cos(2πx/W) and contrast in [0,1]. At contrast=0 the resource rule is homogeneous; no additional energy source is introduced. All actual regrowth enters the ledger. Resource multipliers are static, not a new random stream.

In `sexual` mode, eligible survivors meet the same full energy threshold as v1 (conservative eligibility). Seeded ordering pairs same-role, same-cell adults disjointly; each adult at most one pair per tick, unpaired adults do not reproduce. Capacity truncates accepted pairs before charging. Each parent pays half of offspring energy + overhead. For each of five genes, uniform crossover chooses one parent's expressed value with probability 0.5. Then existing independent mutation stream applies per-gene Bernoulli and Gaussian perturbation with clipping. This is haploid two-parent recombination, not biological gametes or differentiated sexes. Child has same role and location, age 0, depth=max(parent depths)+1; the deeper parent is primary, with seeded tie order. Both IDs are stored; each parent precedes child birth, has same role, and lower depth. CSV exports both parents and counts a birth for each contributor. Each child is counted once in `sexual_births_total`. In `asexual` mode the original reproduction policy applies and secondary parents are -1. No reproduction charge without a successful birth. Tick rollback covers both ancestry lists and all RNG streams. Original five phenotype-to-behavior mappings remain meaningful; there is no executable genotype.

`real` stores the five float64 genes. `fixed8` stores five actual uint8 alleles, phenotype=allele/255, with exact consistency validation on restore. Founders and offspring quantized with round-to-nearest (NumPy ties-to-even). Mutation operates in phenotype units, then requantizes, so mutation attempts need not change an allele. Zero mutation preserves clonal encoded genotype or selects exact parental alleles at crossover. Both modes use the same physics. The homogeneous real/clonal variant has exact state and RNG equivalence to v1 genetics on tested trajectories. Existing bounds and total-energy tolerance remain in force. Extra lineage memory O(total births), capped; pairing O(N) expected hash-map processing plus O(N+HW) array work. No global N² ecological comparisons.

## Presets, usage and artifacts

Eight additions: `lenia-duet`, `smoothlife-bloom`, `smoothlife-rings`, `gray-scott`, `gray-scott-garden`, `boid-flock`, `evolution-islands`, `evolution-clonal`. The previous seven remain, for fifteen total. All are available through the existing CLI and dashboard. Field/heading palettes, multi-channel inspector and metric selection are model-aware. Experiment comparison accepts categorical `mating`, `encoding` and `smooth_seed`, as well as validated numeric parameters. Example:

```sh
aetherlife run --preset gray-scott-garden --seed 42 --steps 1000 --stride 20 --style documentary --out runs/garden
aetherlife export --run runs/garden --format mp4 --fps 24
aetherlife run --preset evolution-islands --seed 42 --steps 200 --out runs/islands
aetherlife sweep --preset boid-flock --vary alignment=0,0.12 --seeds 1,2,3 --steps 100 --out runs/alignment
python -m examples.campaign_g_experiments runs/campaign-g
python -m benchmarks.campaign_g
```

Run only with fresh output directories. Complete artifact manifests include checkpoint, CSV metrics, actual config and RNG, seed, hashes, version and bounded frame recording. The experiment runner also includes a categorical mating and genotype comparison. No package dependencies beyond the original locks.

## Observed local results (exploratory, not scientific generalizations)

Full protocol and selected aggregates: `campaign-g-evidence/methodology.json`, `selected-results.json`, `visual-summary.json`. Local run completed all 66 nested manifests, with actual raw artifacts and 51-frame 1280×720 H.264 Gray–Scott video. `benchmark-results.json` includes five repeated trials, platform, CPU, configuration, warmups, raw per-tick times, p95 trial times, serialization and PNG timings. Full raw artifact archive delivered separately and regenerated in CI.

- Lenia q=.8 decayed to zero at 180 ticks in the tested ring configuration; q=0 and .35 retained field mass. Do not select only attractive outcomes.
- SmoothLife ring mass nearly vanished at both dt=.1 and .5. After inspecting this negative result, a patch-seeded initialization was explored separately; one matched configuration/seed retained mass 1683.36 at tick 180 on 64×64. This is explicitly post-hoc exploratory, not proof of persistent life or independent replicates.
- Gray–Scott V mass averaged 149.26 vs 167.14 after 600 ticks for feed .035 vs .055, three matched seeds. Multi-spot preset rendered actual pattern evolution.
- Flock mean polarization at tick 100 was .0612 vs .3507 under alignment 0 vs .12 (three matched seeds). No significance claim.
- Under the tested cap-600 ecology and five matched seeds, clonal vs two-parent mode ended with 398.2 vs 600 mean living agents and 0 vs 604.2 cumulative sexual births. Cap saturation limits interpretation. A separate encoding comparison retained both modes. Heterogeneous resources did not guarantee improved population size.
- Default evolution-islands seed 42 reached 1,213 live agents, 897 two-parent births and depth 8 at tick 200; clonal variant reached 3,582 agents and depth 20. These two defaults differ in both encoding and mating, so they are not an isolated comparison.

CPU performance on the local AMD EPYC environment: approximately 2412 ticks/s two-channel Lenia, 2084 SmoothLife, 5375 Gray–Scott, 231 for 180 boids, 7.23 for 1024 boids, 1016 evolution with 1000 initial/capped agents. These are medians, not UI rates, not target-hardware promises, and not SOTA comparisons. Flock throughput is constrained by exact quadratic work; use smaller flock size for real-time simulation. Visual interpolation does not alter the underlying field.

## Verification and release policy

Local full non-browser suite: 102 passed. Original v1.0 vs new 20 matched seed/model workloads of 100 ticks each, canonical state-array SHA256/metadata/RNG/metrics reports identical (`7359eb9c573f479b5f86462aba126fd99c6c96600b2aef2a718503fbf1bfe0ef`); rerun `examples/v1_regression.py` using old/new source on the same host. Four real legacy checkpoint fixtures (generated by unmodified v1 source) test forward restore/resume with exact discrete state and bounded floating tolerance. Browser JavaScript syntax checked. Actual Chromium browser test expanded to all new presets, inspections, categorical comparisons and screenshot evidence; remote full matrix must pass. Local execution cannot replace platform verification. If any gate fails, repair and rerun; do not merge on a failure or incomplete gate. Version remains release candidate pending owner acceptance. Frameworks were applied as bounded engineering/assurance procedures, not independent runtimes; no claim of independently executing agents. No H–K functionality claimed.

### Remote verification and visual repair

First full run [46992833991](https://github.com/SaridakisStamatisChristos/Aetherlife/actions/runs/46992833991) passed all six required jobs. Real Chromium exercised all new presets and categorical comparisons, then original flow; 10.13 s test, 59.88 median genetics redraw FPS, not snapshot arrival or measured FPS for every model. Visual review found uint8 wrap in saturated SmoothLife RGB. Fixed blue endpoint/clip and matched browser gamma; added saturated-field regression, 102 local tests pass. Re-executed affected experiments with identical seeds/configs: all summaries and aggregate/replicate CSVs byte-identical, checkpoint arrays exact. Corrected visuals and separate artifact archive retain original negative control. Final repair commit requires its own CI evidence; see PR #2.
