# Campaign J — creative integration (v1.4.0rc1)

## Scope and evidence ledger

Base: merged Campaign I `de6ccc1d93a3deef45e0e6b3ad9b738a70c0d11f`, tested source tree `59d51f77bd37d928cd569fff42816778c5967d77`. No model kernel, checkpoint schema, existing experiment algorithm, API ownership or RNG changes. Original handoff §13 defines the campaign. The successor stays offline-first and CPU-only by default, with no additional runtime dependencies or paid services.

| Requirement | Implemented | Acceptance evidence |
|---|---|---|
| J1 clean frame sequence | Manifest-verified recorded PNGs; separate clean camera export | All nine model IDs, malformed/modified recording rejection; pixel oracle, repeat byte equality, source immutability |
| J2 frame-exact timeline | Up to 20 explicit shots, recorded tick intervals, smoothstep pan/zoom, integer sample mapping, cuts, fit placement | Independent expected tick list, exact first/last tick, continuous offsets, source hashes and pixel tests |
| J3 creative media | 1920×1080 and 1080×1920 silent H.264; 640×360 preview; standalone PNGs | Two observed 192-frame, 24 fps films; full FFmpeg decode; actual FFprobe dimensions, codec, frame count |
| J4 JSON scene interchange | Portable relative paths, timeline, captions, source provenance, receiver narration inputs and standalone renderer entries | Five exported plans accepted by locally isolated receiver validator; Node syntax checks; native receiver runtime **unverified** |
| J5 narration-ready research | Sweeps, discovery archives, paired hypotheses and ablations; verified artifacts, cross-check effect sizes/holdout means/coverage against underlying records | Real A–I evidence, matched seeds and declared family retained; undefined, null, tamper and recomputed-effect tests |
| J6 regression, packaging, full CI | Prior tests/CI preserved; add Campaign J tests and full scientific demo | 240 local non-browser tests with pure fallback; exact-head remote matrix required |

## Use

First record a **clean** run. The source must have complete status, version 1 model schema, matching config hash, finite metrics with consecutive ticks and the exact declared set of RGB PNG frames. Source dimensions must match the renderer's documented 5x default, capped by the 2048-pixel model bound. A resumed run is supported; initial tick need not be zero. A stride need not divide the run length: the final simulation state is not invented as a frame when it wasn't recorded. Existing documentary-styled recordings are intentionally rejected, because their UI/text cannot be separated from their pixels. Regenerate clean recordings from the original config/seed or a suitable initial checkpoint. The exporter does not replay simulations or modify the source. Checksums prove integrity relative to the supplied manifest, not authenticity from an untrusted author.

```bash
aetherlife run --preset gray-scott-garden --steps 1000 --stride 20 --seed 42 --out runs/garden
aetherlife cinema --run runs/garden --plan examples/plans/cinema-gray-scott.json --out runs/film --video
# Default camera plan without explicit JSON:
aetherlife cinema --run runs/garden --format portrait --fps 24 --out runs/portrait --video
# No FFmpeg needed for lossless frame-only bundle:
aetherlife cinema --run runs/garden --format preview --out runs/preview
```

`--video` requires `ffmpeg` with libx264 and `ffprobe` on PATH. It fails explicitly when unavailable; the frame-only command is the fallback. No silent audio track is synthesized. The two example videos deliberately have no audio. `--format`/`--fps` are mutually exclusive with `--plan`; put them in the plan itself when using explicit shots. Output must be a new directory outside the source. A failed/interrupted output is not complete: its manifest remains `failed`/`running`; choose a fresh destination on retry.

## Timeline and camera contract

```json
{
  "schema": 1,
  "format": "landscape",
  "fps": 24,
  "shots": [
    {"first_tick": 0, "last_tick": 500, "frames": 96,
     "camera_start": [0.5, 0.5, 1.0], "camera_end": [0.5, 0.5, 1.35]},
    {"first_tick": 500, "last_tick": 1000, "frames": 96,
     "camera_start": [0.5, 0.5, 1.35], "camera_end": [0.65, 0.42, 1.8]}
  ]
}
```

The frame rate is an integer 1–60. Output shot intervals are half-open `[start_frame,end_frame)`, contiguous and nonoverlapping. Each shot has at least two output frames and both source tick endpoints must exist among the recorded samples. For output index `i` in a shot of `n` frames, between recorded indices `a` and `b`, select `a + floor(i*(b-a)/(n-1) + 1/2)` using integer arithmetic, with ties to the later sample. Repeats, skips and cuts are editorial operations, not simulated intermediate states. Source intervals are forward within each shot; a later shot may revisit an earlier observation. First and last frame always show the specified samples. Camera interpolates each normalized `(x,y,zoom)` component with smoothstep `u²(3−2u)`. Center is clamped so the crop remains inside the frame; zoom 1–4. Resize uses nearest-neighbor and fits without stretching; letterbox/pillarbox leaves room for editorial titles. No overlays or false interpolation are added to the clean footage.

Bounds: at most 501 recorded source frames, 256 MiB compressed source-frame budget, 1.2 billion source decoded pixels, 20 shots, 900 output frames, 1.2 billion output pixels, 512 MiB output-frame and separate encoded-video byte limits. At 1080p this limits a single clip to 578 frames (roughly 24 s at 24 fps); assemble longer documentaries from multiple clips. A source may be valid for simulation but exceed the cinema-specific bounds. Plan JSON is at most 256 KiB with strict duplicate-key and nonfinite-number rejection. Input frame directories and files cannot be symlinks. Video has process timeouts and full decoding verification; render and encode are bounded, not unbounded batch work.

### Bundle

- `frames/000000.png` … contiguous zero-based, clean lossless output.
- `frame-map.csv`: output frame, shot, recorded source tick, camera coordinates, source frame SHA-256.
- `timeline.json`: dimensions, fps, frame count and exact shot intervals; `scene-interchange.json`: `aetherlife.scene.v1` relative paths, adapters and source-manifest SHA-256.
- `captions.srt` / `narration.json`: editorial observations with frame-based cues. They are **not** speech-aligned subtitles and may be too short to speak at the selected playback speed. Do not trim speech to fit; use receiving engine measured narration or adjust the edit.
- `aetherrendering-plan-00.json` (and numbered chunks if required): actual compatible text/storyboard schema, 2–30 scenes, <=180 planned seconds per part, safe visual/motion enums. Narration durations are estimates only; no fabricated speech measurements.
- `aethermotion-script.txt`: complete source-based English narration suitable for the existing Director supplied-script path.
- `remotion-entry.mjs` and, with `--video`, `hyperframes-entry.html` / `hyperframes.json`: optional standalone composition adapters, generated from fixed templates and numerical metadata, not arbitrary supplied code.
- `film.mp4` when requested: H.264 yuv420p, no audio, exact frame count and dimensions verified by ffprobe, all frames decoded by FFmpeg with error exit. PNG pixel hashes are deterministic in the same software environment; H.264 bytes and cross-platform Pillow encoding are not promised identical across toolchain versions.
- `manifest.json`: status, source hash, model/seed/stride/config hash, actual media verification and per-file SHA-256s. Treat anything except complete as incomplete.

## Sibling engine handoff

Inspected AetherRendering `src/ai_director.py` (blob `35cdd1fc643409ec090fb122518c7dfebcc2fc0c`), `src/visual_scenes.py`, `src/hyperframes_pipeline.py`, and AetherMotionStudio `docs/DIRECTOR.md`, `docs/TIMELINE_V2.md`, `docs/CINEMATIC_GRAPH.md`, `package.json` from their current main branches. AetherRendering uses constrained JSON and local GSAP/HyperFrames; AetherMotionStudio uses registered scene templates and Remotion plus Kokoro. Neither inspected template contract exposes a documented arbitrary simulation video asset. Do not pass `scene-interchange.json` directly into either native scene validator; it is an AetherLife interchange contract, not their native schema.

**AetherRendering**: the numbered `aetherrendering-plan-*.json` documents are valid input for `write_project`/`validate_plan` in its existing Python compiler. Use them for a narration or explanatory composition. The five plans from the actual demo suite passed the isolated receiver validation function with its enum constants. The text plans contain abstract visual treatments and do not ingest the footage automatically. For actual simulation images, use `film.mp4` in an external edit, or copy `hyperframes-entry.html` to `index.html` in a new local HyperFrames project directory alongside `film.mp4` and `hyperframes.json`; copy the receiver's installed GSAP `node_modules/gsap/dist/gsap.min.js` into `assets/vendor/gsap.min.js`. The generated entry uses its documented composition IDs, timed video clip metadata and paused GSAP timeline pattern. It is an optional standalone entry, not a patch to the receiver compiler. Actual HyperFrames runtime render has **not** been verified here; review the target runtime's media/render support and test before production.

**AetherMotionStudio**: use the existing supplied-script Director interface, e.g. from its root (with dependencies installed):

```sh
npm run director -- --topic "Artificial life experiment" --seconds 60 --script-file /absolute/path/to/aethermotion-script.txt --backend cpu --profile polished
```

Choose a duration fitting the supplied text; actual Kokoro timing may need a longer cut. Use `--render` only after review. This is an explanatory composition, not native simulation-footage import. To use the actual image sequence without that template registry, copy `remotion-entry.mjs` into the receiver project root, copy the numbered PNGs to `public/aetherlife/frames/`, and try its installed Remotion CLI:

```sh
npx --no-install remotion render remotion-entry.mjs AetherLifeFilm out/aetherlife-film.mp4
```

Use a new/staging project to avoid overwriting receiver files. Both generated entry modules passed Node 22 syntax verification. They use the inspected pinned Remotion 4 dependency's standard Composition/Img/staticFile/useCurrentFrame interface; actual Remotion render is **unverified** in this environment. No receiver repository changes or runtime installations were performed. The independently FFmpeg-verified `film.mp4` and PNG sequence are the production-ready external editing assets; separate adapters are integration candidates.

## Research narration

`aetherlife brief --experiment <complete sweep/discovery/hypotheses directory> --out <new directory> [--metric alive]` validates manifest checksums and recomputes descriptive means/SD for sweeps from the individual final-tick replicates, cross-checks paired changes and Holm decisions for hypotheses, and cross-checks training/held-out seed records, held-out candidate quality and archive coverage for discovery. It does not recompute the full sign-flip p-values or bootstrap intervals, or claim new inference. Preserve the source test family, undefined metrics, sample counts, non-significant outcomes and limited simulation interpretation. Optional `--metric` applies only to sweeps; defaults to alive if available, otherwise mass. Reports produce `brief.json`, narration text and both receiver narration inputs, not invented media or synthetic results.

## Observed local results

Two fresh deterministic seed-42 simulations and actual encoded films: Gray–Scott garden 1000 ticks, recorded every 20 ticks; evolutionary islands 160 ticks, recorded every four ticks. Both 192 frames / 24 fps / 8 seconds, landscape 1920×1080 and portrait 1080×1920, respectively. Both full FFmpeg decode and actual counted frames pass. Evolution at tick 160: 718 living agents, 714 foragers, 4 predators, maximum living generation 5, 397 cumulative two-parent births. Gray–Scott field mass 982.7872197884146 at tick 1000 (not organism counts). Six-run matched regrowth sweep: mean final populations 234.333 and 300 at regrowth .01/.08, n=3 each; the latter hits the model cap, not evidence of unrestricted growth. Campaign I's 316-simulation research artifacts yielded the original H held-out means and all four Holm-adjusted results, with one result meeting the declared threshold. No SOTA or biological claim. [Observed report](campaign-j-evidence/report.json).

The first combined demo command was interrupted by the local 45-second tool limit after successful landscape encoding and completion of the portrait source simulation. Retained the incomplete output separately; reran only portrait to a fresh destination, then completed the sweep and H briefs. No partial output treated as verified. Receiver schema and JS checks are local isolated verification, not full sibling CI. Actual CUDA execution remains unverified from Campaign I. Full remote CI required before merge. Plugins used as engineering review conventions, not separate independent agents.

Final local regression: 240 tests passed with pure fallback and 240 with a freshly rebuilt native extension (Numba installed); three final briefs byte-identical to the earlier exports from the same input artifacts. Pure wheel built, installed outside checkout; installed cinema and brief commands both completed. Exact-head CI is tracked on the PR.
