# Release experiments

Exact reproducible command: `python -m examples.release_experiments runs/release` with a new directory. Fixed seed sets in source, no post-hoc reseeding. Individual run artifacts include config and checkpoint, raw per-tick metrics and manifests. Replicate and summary CSVs from the actual local run are in `docs/experiments/`. Full artifact archive is supplied separately and regenerated in CI. Comparisons use final-tick outcomes across independent seeds, not ticks as independent samples. Sample std uses n-1 (zero for n=1). Extinction frequency calculated for alive counts. No causal inference or significance claims.

- CA: blinker and glider 12 ticks, seed 42. Exact oscillator/glider displacements validated separately by tests.
- Lenia: mu .12 vs .15, 3 matched seeds, 100 ticks. Ring patterns may disappear or change mass; no stable-creature claim.
- Scarcity: regrowth .01 vs .08, 5 matched seeds, 100 ticks. Population cap can dominate outcome.
- Predators: 0 vs 20, 100 matched initial foragers, 5 seeds, 100 ticks. Added predators have energy, so total initial energy differs by design. Founder forager positions/genes verified equal; subsequent random draw sequences can diverge.
- Mutation: p=0 vs .2, 5 matched seeds, 100 ticks. Count attempted mutations and compare variance; not evidence of adaptation by itself.
- Film: 96x96 predator/prey, 120 ticks, stride 2, seed 42, 24 fps. Real H.264 encode, verified with FFprobe (61 frames, 1280x720). Documentary-style field-notes overlay, not a narrated documentary.

Workloads and exact measurements in `benchmark-results.json`. Timings exclude visualization and metrics serialization except separately timed checkpoint and PNG. Dense workload 10,000 stationary foragers in one cell, no energy costs to retain population; mixed predator crowding tested separately for conservation but not a dedicated 10,000-agent predator benchmark. Not a SOTA comparison.

## Campaign G experimental suite

Run `python -m examples.campaign_g_experiments runs/campaign-g` and `python -m benchmarks.campaign_g`. Fixed seed/config definitions and measured aggregates are in [Campaign G](campaign-g.md) and `campaign-g-evidence/`. Ring-to-patch initialization was an explicitly exploratory follow-up after the ring control decayed; keep the negative control. Categorical and numeric comparisons, per-run manifests, all raw metrics, and video frames are regenerated in CI. Do not treat deterministic ring seeds as independent replicates.
