# Alpha acceptance

The criteria and the scope line are quoted from the company direction (Current focus).

"Phase 1 (subtitles) is accepted when all of the following hold, all on the founder's RX 9070 (ROCm):"

**Status: Phase 1 is accepted** (founder decision of 2026-12-06). All seven criteria are met or given; the runtime target for `best` was relaxed from about 300 s to about 350 s per episode (criterion 3). Work moves on to Phase 2 (voice separation).

1. A whole episode runs through without errors.
   - Evidence: met. [Alpha acceptance run](benchmarks/presets.md#alpha-acceptance-run) (2026-12-05, commit `7849865`, RX 9070): a whole episode of 1422.1 s went through with both `best` and `fast`, exit 0.
2. A fresh install following docs/install-rocm.md works.
   - Evidence: met. [Fresh-install check 2026-12-05](install-rocm.md#fresh-install-check-2026-12-05): steps 2-6 and one episode run succeeded from a new clone with an empty uv cache and new `.venv`. Step 1 was not part of it; the usual Hugging Face and Ollama stores were used, so model downloads from empty were not shown.
3. Runtime per episode is about 350 s or less with `best` and under about 3 min with `fast`. The target for `best` was about 300 s (about 5 min) and was relaxed to about 350 s by founder decision on 2026-12-06.
   - Evidence: met. [Episode run of 2026-12-05](benchmarks/bench_episode_20261205.md) (commit `7849865`); `best` is met at 346.0 s, within the relaxed target of about 350 s. [Alpha acceptance run](benchmarks/presets.md#alpha-acceptance-run), total runtime on the 1422.1 s episode: `best` 346.0 s (about 5.8 min), within the relaxed target of about 350 s (it would have been over the earlier target of about 300 s); `fast` 178.3 s (about 3.0 min), which is at the target of about 3 min, not clearly under it. Secondary, earlier figures: 2.7 min ([`best` bench report](benchmarks/bench_best_20261205.md)) and 1.8 min ([`fast` bench report](benchmarks/bench_fast_20261205.md)) per 24-minute episode, [derived](benchmarks/bench.md#realtime-factor) from the bench clips; about 6 min 17 s of wall time for one `best` run on an episode of unknown length ([fresh-install check](install-rocm.md#fresh-install-check-2026-12-05)).
   - Analysis: [ASR speed on the episode against the clips](benchmarks/episode-asr-analysis.md).
4. The pipeline's peak VRAM stays under 8 GiB, with no Ollama offload.
   - Evidence: met. [Alpha acceptance run](benchmarks/presets.md#alpha-acceptance-run): peak VRAM at most 6.68 GiB across both presets, under 8 GiB, and no Ollama offload. Measured on a 15.9 GiB card (RX 9070). Secondary: [Baseline Stage 1](benchmarks/presets.md#baseline-stage-1), measured on the bench clips: at most 6.12 GiB with `best` and 3.68 GiB with `fast`, no Ollama offload.
5. The frozen Stage 1 baseline is recorded in docs/benchmarks/presets.md ("Baseline Stage 1").
   - Evidence: [Baseline Stage 1](benchmarks/presets.md#baseline-stage-1)
6. The founder's verdict is "good enough to watch" (given).
   - Evidence: given; recorded in the company direction (2026-12-05)
7. The known limitations are documented.
   - Evidence: [Known limitations (alpha)](known-limitations.md)

Scope, from the same source: "Anything that needs another GPU is not part of the acceptance: CUDA/NVIDIA tests and tests on real 8 GB cards. Those stay documented as 'untested, feedback welcome'."
