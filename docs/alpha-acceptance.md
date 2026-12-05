# Alpha acceptance

The criteria and the scope line are quoted from the company direction (Current focus).

"Phase 1 (subtitles) is accepted when all of the following hold, all on the founder's RX 9070 (ROCm):"

1. A whole episode runs through without errors.
   - Evidence: open
2. A fresh install following docs/install-rocm.md works.
   - Evidence: [Fresh-install check 2026-12-05](install-rocm.md#fresh-install-check-2026-12-05): steps 2-6 and one episode run succeeded from a new clone with an empty uv cache and new `.venv`. Step 1 was not part of it; the usual Hugging Face and Ollama stores were used, so model downloads from empty were not shown.
3. Runtime per episode is under about 5 min with `best` and under about 3 min with `fast`.
   - Evidence: 2.7 min in the [`best` bench report](benchmarks/bench_best_20261205.md) and 1.8 min in the [`fast` bench report](benchmarks/bench_fast_20261205.md) per 24-minute episode, [derived](benchmarks/bench.md#realtime-factor) from the bench clips, not measured on a whole episode.
4. The pipeline's peak VRAM stays under 8 GiB, with no Ollama offload.
   - Evidence: [Baseline Stage 1](benchmarks/presets.md#baseline-stage-1), measured on the bench clips: at most 6.12 GiB with `best` and 3.68 GiB with `fast`, no Ollama offload.
5. The frozen Stage 1 baseline is recorded in docs/benchmarks/presets.md ("Baseline Stage 1").
   - Evidence: [Baseline Stage 1](benchmarks/presets.md#baseline-stage-1)
6. The founder's verdict is "good enough to watch" (given).
   - Evidence: given; recorded in the company direction (2026-12-05)
7. The known limitations are documented.
   - Evidence: [Known limitations (alpha)](known-limitations.md)

Scope, from the same source: "Anything that needs another GPU is not part of the acceptance: CUDA/NVIDIA tests and tests on real 8 GB cards. Those stay documented as 'untested, feedback welcome'."
