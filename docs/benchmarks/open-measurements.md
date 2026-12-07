# Open RX 9070 measurements

The one list of every number or check that is still open on the founder's RX 9070 (AMD Radeon RX 9070, 15.9 GiB, ROCm, extra `rocm`). Each entry is a **part** with a stable id. A part names the existing bench mode or script that measures it, so nothing here needs new measurement code. Inventory made on 2026-12-07 from `docs/` and from earlier task results; the line numbers are those of that day.

## For future goals

**A goal that needs an RX 9070 number adds a part here and does not ask the founder for a run.** The founder rule is: no GPU run per issue. Measurements are collected, and the founder runs one committed script, [`scripts/founder-measure.sh`](bench.md#founder-measurement-script), which by default runs the parts of this file that are open and needed for current work (a `done` part, the frozen backlog and the parts on hold are left out, and the output says so), keeps the logs and result JSON in the git-ignored `benchmarks/results/founder-measure/`, saves each report block as `docs/benchmarks/bench_<mode>_<date>.md` and prints them to paste. It commits nothing. A new part is also a new line in the script's `PART_TABLE` (id, group, status, needs, mode, command), the one list in the script; when a part becomes `done`, set its `status` there too (a test keeps the script's group and status equal to the Overview table). A task finishes its code and tests, marks its numbers as open in its docs (`pending, see open-measurements.md#<part id>`), and adds the part. Never ask for a run that a `done` part or a recorded block already covers (see [Done](#done)).

A new part has these fields: **id** (short slug, never changed), **what it measures**, **command** (an existing bench mode or script, relative paths only), **inputs**, **docs to update** (page and line) and **status** (`open` or `done`). When the script has run a part and its block is committed, set the status to `done`, link the block and update the docs named in the entry. The block is committed in full and verbatim as `docs/benchmarks/bench_<mode>_<date>.md` ([Kept report blocks](bench.md#kept-report-blocks)), after the local paths and account names in it were replaced by a placeholder.

## Inputs shared by the parts

- **Environment.** `uv sync --extra rocm`; the commands below use `uv run --extra rocm`. No allocator variable is set (the [alpha run](presets.md#alpha-acceptance-run) ran that way; [usage.md](../usage.md#expandable-segments)). Ollama is running.
- **Public clips and models** (once): `uv run --extra rocm pewpew-syncro-fetch-clips`, `uv run --extra rocm pewpew-syncro-fetch-models`, `ollama pull qwen3.5:9b && ollama pull translategemma:4b` ([presets.md](presets.md#run-on-the-gpu), `docs/benchmarks/bench.md:68-73`). `scripts/bench-separation.sh` fetches its clips and weights itself.
- **Local-only clip `dbz-goku-vs-vegeta`.** No command fetches its video. Before a part marked *needs dbz*, copy `Vegeta-Vs-Goku.mp4` into `benchmarks/clips/dbz-goku-vs-vegeta/` of the checkout that runs, and check it: `sha256sum benchmarks/clips/dbz-goku-vs-vegeta/Vegeta-Vs-Goku.mp4` must print `69a4cabe7a1dda90c158bfbb7e34edb3336bee285c137438c5303cf9447f4259` (11712620 bytes, from `benchmarks/clips/dbz-goku-vs-vegeta/metadata.json`). `scripts/founder-measure.sh --dbz FILE` copies the file there if it is missing and checks the sha256 itself (against `metadata.json`); parts marked *needs dbz* are skipped with that reason if it is missing or wrong. A founder GPU run once failed because the file was missing there. The bench skips the clip without it, which breaks the comparison with a six-clip baseline.
- **Episode file.** The whole episode of the [alpha run](bench_episode_20261205.md) (`episode.mkv`, 1422.1 s), so the numbers compare with its 277.9 s `best` decode and 346.0 s total. The script takes its path as an argument.

## Overview

| Part id | Measures | Status | Group | Files of `scripts/founder-measure.sh` |
| --- | --- | --- | --- | --- |
| [`separation-clips`](#separation-clips) | Voice separation quality, cost and seams on the clips | done (clip run; [evaluation](separation-parts-eval.md)) | separation | `bench_separation_<date>.md` |
| [`separation-clips-bandit-v2`](#separation-clips-bandit-v2) | Voice separation quality, cost and seams of the opt-in `bandit-v2-multi` on the same six clips, next to BandIt Plus | open (not run; see [Next run](#next-run)) | separation | `bench_separation-bandit-v2_<date>.md` |
| [`separation-episode`](#separation-episode) | Voice separation of a whole episode with `best`, seam excerpts, ASR counts | open (not run: no episode file; see [Next run](#next-run)) | separation | `bench_separation-episode_<date>.md` and `bench_separation-episode_<date>.json` (the episode JSON); the clip file `bench_separation_<date>.md` is not written by this part |
| [`regression-baseline`](#regression-baseline) | Both presets against Baseline Stage 1 after the ASR changes | done | regression | `bench_fast_best_<date>.md` |
| [`vad-on-off-gpu`](#vad-on-off-gpu) | `--no-vad` against VAD on, on the two vocalization clips | done | backlog | `bench_vad-on_…`, `bench_vad-off_…` |
| [`vad-merge-gap-gpu`](#vad-merge-gap-gpu) | Merge gap 0, 1 and 30 s on the `transformers` backend | done | backlog | `bench_vad-merge-gap-0_…`, `-1_…`, `-30_…` |
| [`vad-pad-gpu`](#vad-pad-gpu) | VAD padding 200 ms against 30 ms | done | backlog | `bench_vad-pad-30-run1_…`, `vad-pad-200-run1_…`, `…-run2_…` |
| [`asr-split-gaps-gpu`](#asr-split-gaps-gpu) | `--asr-split-at-gaps` on and off on the `transformers` backend | open (the crash of both runs with the setting is fixed; the next run checks the fix on the GPU, see [Next run](#next-run)) | asr | `bench_split-off-run1_…`, `split-on-run1_…`, `…-run2_…` |
| [`vad-rescue-gpu`](#vad-rescue-gpu) | Opt-in VAD rescue pass (`--vad-rescue-threshold 0.3`) on and off, ASR only, on all clips including both fight clips | open (not run; pending, nothing waits for it) | asr | `bench_vad-rescue-off_<date>.md`, `bench_vad-rescue-on_<date>.md` |
| [`translation-vram-gpu`](#translation-vram-gpu) | Ollama VRAM, chrF and runtime of `translategemma:12b` and `qwen3:8b` | done | backlog | `bench_translate-translategemma-12b_…`, `translate-qwen3-8b_…` |
| [`translation-12b-quants`](#translation-12b-quants) | Two smaller 12b quants of `translategemma` | done | backlog | `bench_translate-12b-i1-IQ4_XS_…`, `translate-12b-i1-Q3_K_M_…` |
| [`translation-context-gpu`](#translation-context-gpu) | Translation context 3 against 0 | done | backlog | `bench_context-3-best_…`, `context-0-best_…`, `context-3-fast_…`, `context-0-fast_…` |
| [`translation-swap`](#translation-swap) | Translation model swapped between the presets | done | backlog | `bench_swap-best-4b_…`, `swap-fast-9b_…` |
| [`asr-beams-batch1`](#asr-beams-batch1) | `best` with 5 beams at batch size 1 | done | backlog | `bench_beams5-batch1_…` |
| [`batch-spread`](#batch-spread) | `--asr-batch-size 2` run, the spread between runs | done | backlog | `bench_fast_best-batch2_…` |
| [`episode-merge-gap-3`](#episode-merge-gap-3) | Episode ASR with merge gap 3 s | open, only on the founder's request | on hold | `bench_episode-merge-gap-3_<date>.md` and `.json` |

Groups: `separation` is the work of Phase 2 and comes first; `regression` is the check that every ASR change asks for ([run the bench only as a no-regression check](presets.md#baseline-stage-1)); `asr` holds an entry of the old backlog that is open again and needed now (`asr-split-gaps-gpu`, the GPU check of the fixed `--asr-split-at-gaps`, and `vad-rescue-gpu`, the rescue pass); `backlog` entries are the [frozen backlog](presets.md#pending) and decisions that rest on CPU runs, **only on the founder's request**. `on hold` is also only on request. What a run selects, with the script's flags:

- **Default run.** The parts whose status is `open` in the groups `separation`, `regression` and `asr`: today `separation-clips-bandit-v2`, `separation-episode`, `asr-split-gaps-gpu` and `vad-rescue-gpu`. A part that is `done` and not in the backlog (`separation-clips`, `regression-baseline`) is not repeated. The backlog and the part on hold are left out, and so are the extra Ollama models they need: the script pulls only the models of the presets that the selected parts name (the episode run is `--preset best`, so `qwen3.5:9b`; a run of only ASR parts and the clip bench pulls nothing). It prints one `Left out by default: backlog N, done N, hold N` line before the paste block, one grouped line per reason in the summary, and the reason of every part in the run-summary file (`backlog: pass --include-backlog`, `done: use --only ID to repeat`, `hold: pass --include-hold`).
- **`--include-backlog`** adds the whole frozen backlog, with the models it pulls. **`--include-hold`** adds the part on hold.
- **`--only ID[,ID]...`** runs just these parts, whatever their group or status: a single backlog part or a `done` part to repeat. **`--skip ID`** leaves one out of any selection.

`<date>` is `YYYYMMDD`; a file that exists is not overwritten (the script adds `_2`, `_3`). `separation-clips`, `separation-clips-bandit-v2` and `separation-episode` are three invocations of `scripts/bench-separation.sh`, each with its own status, exit code, summary entry and saved files: the clips one without `--episode`, the same clips with `--separation-model bandit-v2-multi`, and the episode one with `--episode-only --episode FILE` (setup and episode step, no clip bench). If only `separation-episode` is selected, no clip bench runs; if both are, the clip bench runs once.

## Parts

Every part with its command, inputs and status. `done` parts are covered by the committed blocks named in their status line; `open` ones are not.

### `separation-clips`

- **Measures.** The [separation quality](bench.md#separation-quality) of the pipeline's separation step on the clips with a `ja.srt` and a fetched video: `voice_leakage`, `rms_ratio_db`, `music_effects_loss_db`, the worker's runtime and phases, peak VRAM and RAM, and 20 s listening excerpts of mix and background. The script turns on the [seam comparison](bench.md#seam-comparison): each clip is separated a second time in parts of 45 s with 5 s overlap, which gives the metric deltas and the largest sample difference at each seam, and a seam excerpt `<clip>.background_seam1.wav`. It is the first GPU run of this mode.
- **Command.** `scripts/bench-separation.sh`. It runs `UV_PROJECT_ENVIRONMENT=.venv-separation uv sync --extra separation-rocm`, `uv sync --extra rocm`, the clip fetch and `pewpew-syncro-bench --separation --separation-extra rocm --seam-part-seconds 45 --seam-overlap-seconds 5 --output benchmarks/results/separation/<UTC time>/result.json` ([bench.md:293-321](bench.md#separation-script)). The sizes are `SEAM_PART_SECONDS` and `SEAM_OVERLAP_SECONDS`; no other variable is set.
- **Inputs.** The public clips (about 3.4 GB of sources on the first run) and the BandIt Plus weights, both fetched by the script; the separation environment `.venv-separation`. `dbz-goku-vs-vegeta` is optional: if its video is in place (copy and check step above), the bench includes it; without it the clip is skipped with a reason.
- **Docs to update.**
  - `docs/benchmarks/bench.md:264` and `:272` ("no measured range yet", "no GPU run"): the first measured range and the cost of the step.
  - `docs/benchmarks/bench.md:291` ("No run of it has been made yet") and `:321` ("Nobody has run the script on a GPU").
  - `docs/usage.md:303`: the sentence that the seams were not checked and wait for a founder run.
  - `docs/research/voice-separation-trial.md:367-371`: the criteria table.
  - New kept block `docs/benchmarks/bench_separation_<date>.md` ([bench.md:319](bench.md#separation-script)).
- **Status.** done (run of 2026-12-07 on commit `31c6130`). Block: [`bench_separation_20261207.md`](bench_separation_20261207.md), status `ok`, six clips, none skipped or failed; read in [separation-parts-eval.md](separation-parts-eval.md). The seams were measured with parts of 45 s, not 300 s. The listening verdict is **pending** (excerpts: [usage.md](../usage.md#voice-separation), [bench.md](bench.md#listening-pointers-pending)). Seams of the production size (300 s) are covered only by `separation-episode`.

### `separation-clips-bandit-v2`

- **Measures.** The opt-in model `bandit-v2-multi` (Bandit v2 `multi`, CC BY-SA 4.0 weights, see the [feasibility and licence check](../research/voice-separation-trial.md#bandit-v2-multi-feasibility-and-licence)) on the same six clips as `separation-clips`, so it can be read next to BandIt Plus: `voice_leakage`, `rms_ratio_db`, `music_effects_loss_db` and the other [separation metrics](bench.md#separation-quality), the worker's runtime and phases, peak VRAM and RAM, the [seam comparison](bench.md#seam-comparison) and the 20 s excerpts. The block names the model in its `mode:` line. The reference is [`bench_separation_20261207.md`](bench_separation_20261207.md) (BandIt Plus: leakage 0.755, 0.758, 0.920 and 0.789 on the four high-leakage clips, 0.97 GiB VRAM).
- **Command.** `scripts/bench-separation.sh --separation-model bandit-v2-multi`, which `scripts/founder-measure.sh` runs as its own invocation with its own status and its own file (it also runs `pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation` in its setup: 447 MB from `zenodo.org` and a 2 kB config from `raw.githubusercontent.com`; `SKIP_SETUP=1` leaves the fetch out, then the weights must be in the cache). The script passes the option to `pewpew-syncro-bench --separation --separation-extra rocm --seam-part-seconds 45 --seam-overlap-seconds 5 --separation-model bandit-v2-multi --output benchmarks/results/separation/<UTC time>/result.json`. With nothing else pending it runs only this part: `scripts/founder-measure.sh --only separation-clips-bandit-v2 --dbz Vegeta-Vs-Goku.mp4`.
- **Inputs.** The six clips of `separation-clips`, so **needs dbz**: copy `Vegeta-Vs-Goku.mp4` into `benchmarks/clips/dbz-goku-vs-vegeta/` (the shared-inputs step above; `--dbz FILE` does it and checks the sha256), otherwise the part is skipped with that reason and the totals would not compare. The public clips and the `.venv-separation` environment are set up by the script; the Bandit v2 weights by its setup.
- **Expectation (to check, not a result).** The four clips that BandIt Plus left with high leakage (`humanity-balloons-1937`, `mr-thank-you-1936`, `sisters-gion-1936`, `sisters-gion-quiet-1936`) fall **below 0.5** with `bandit-v2-multi`; the peak VRAM is **about 1 GiB** (BandIt Plus: 0.97 GiB reserved). Silero is the judge and may flag noise on the 1930s clips, so a value that stays high is not proof of audible speech; if it stays high the model is no better on this metric and `bandit-plus` stays the default.
- **Docs to update.**
  - `docs/usage.md` (Voice separation, "Bandit v2 `multi` (opt-in)": replace "not yet measured on the GPU" with the figures and the runtime next to BandIt Plus).
  - `docs/benchmarks/bench.md` (the `--separation-model` row and the [separation script](bench.md#separation-script) section).
  - `docs/research/voice-separation-trial.md` ([Bandit v2 `multi`](../research/voice-separation-trial.md#bandit-v2-multi-feasibility-and-licence): the GPU figures, the licence decision).
  - New kept block `docs/benchmarks/bench_separation-bandit-v2_<date>.md` ([bench.md](bench.md#kept-report-blocks)).
- **Status.** open. Not run on the GPU: the option, the fetch and the script part are built and tested with fakes only; nothing waits for this run (the default stays BandIt Plus).

### `separation-episode`

- **Measures.** The voice separation of a whole 24-minute episode as the pipeline builds it (parts of 300 s with 5 s overlap, so 5 parts): the worker's total, extract, model and mix seconds, peak VRAM (reserved and allocated) and peak RAM, with preset `best` only (separation does not depend on the preset, and `best` has the higher VRAM peak). Two 20 s excerpts of the episode's background stem, centred on its first two part seams, for listening. Because it is an episode run, its report block also has the [ASR counts](bench.md#asr-counts) (VAD windows, generate attempts, fallback windows) and the step times, which `docs/benchmarks/episode-asr-analysis.md:110` and `:178` name as unknown for the episode, and the decode time with the length-sorted windows against the 277.9 s of the [alpha run](bench_episode_20261205.md).
- **Command.** `scripts/bench-separation.sh --episode-only --episode FILE`, which `scripts/founder-measure.sh` runs as its own invocation with its own status (separate from `separation-clips`; the clip bench does not run). After the environment setup it runs `pewpew-syncro-bench --episode FILE --separate-voice --preset best --separation-extra rocm --output benchmarks/results/separation/<UTC time>/episode.json`, prints a block that starts with a line saying the clip bench was skipped, followed by the episode block, and writes `episode-best/` with the stem and `excerpts/<episode name>.background_seam1.wav` and `..._seam2.wav` (cut in Python, no system ffmpeg). It runs for a long time (ASR and translation of `best` and about 400 s of separation), but no longer repeats the clip bench.
- **Also delivered (episode separation metrics).** Because the run uses `--separate-voice`, its report and JSON also give the five stem metrics against the episode's own ASR cues (not a reference): `voice_leakage`, `leakage_floor`, `rms_ratio_db`, `voice_rms_in_cues_db` and `music_effects_loss_db`, with `audio_seconds`, `cues` and `cue_seconds`, in the block table `separation quality` and in `clips.<name>.separation_quality` and `total.separation_quality` of the JSON (or `not_computed` with a reason). Lines the VAD dropped count as outside the cues and raise `leakage_floor`. No extra command or script part: the values come from the same run.
- **Inputs.** The episode file (shared inputs above), Ollama with `qwen3.5:9b`, the separation environment and weights as for `separation-clips` (the setup of the script). No clip fetch and no dbz copy step needed.
- **Docs to update.**
  - `docs/benchmarks/bench.md` ([Episode separation metrics](bench.md#episode-separation-metrics): add the measured values and how they compare with the six-clip values; the section says now that none exist yet).
  - `docs/usage.md:303`: peak RAM beyond three parts and whether the seams can be heard.
  - `docs/research/voice-separation-trial.md:346` ("only 1 and 3 parts were run", the 24-minute episode not run), `:367-369` (runtime, VRAM and RAM of the step against the old whole-file 394.62 s, 0.97 GiB and 10.26 GiB).
  - `docs/benchmarks/bench.md:272` (the old trial figures as the only GPU values).
  - `docs/benchmarks/episode-asr-analysis.md:110` and `:178` (ASR counts of the episode) and `:170` (sorted windows on an episode).
  - The kept block `docs/benchmarks/bench_separation-episode_<date>.md` and the episode JSON `bench_separation-episode_<date>.json` (not the same file as `separation-clips`; the older `bench_separation-episode_20261206.md` is the history trial).
- **Status.** open, **re-added**. The run of 2026-12-07 held no episode: [`bench_separation_20261207.md`](bench_separation_20261207.md) has no `Episode run:` section and no episode JSON, and the cause is not in any committed file (the script marks the part skipped when `--episode FILE` is missing). Nothing was measured for the 5 parts of 300 s. [`bench_separation-episode_20261206.md`](bench_separation-episode_20261206.md) is the old whole-file trial run (394.62 s, 0.97 GiB reserved, 10.26 GiB RSS, before the step separated in parts) and does not cover this part. The next run needs `--episode FILE` ([Next run](#next-run)).

### `regression-baseline`

- **Measures.** "No regression against the Baseline Stage 1": both presets on the six clips, compared with CER, chrF, timing deviation, runtime and peak VRAM of [Baseline Stage 1](presets.md#baseline-stage-1). The ASR step changed after that baseline (commit `eea346d`): windows are decoded in length order (#189); `docs/benchmarks/episode-asr-analysis.md:166` shows no CER regression on the CPU only. This is the only bench check an ASR change needs.
- **Command.** `uv run --extra rocm pewpew-syncro-bench --preset fast best --output benchmarks/results/regression.json` (the command of [presets.md](presets.md#run-on-the-gpu); `--output` gives `regression-fast.json` and `regression-best.json`).
- **Inputs.** All six clips, **needs dbz** (the baseline has six clips; without it the totals do not compare), models fetched, Ollama with `qwen3.5:9b` and `translategemma:4b`. Compare with the baseline commit's settings: transformers backend, batch 4 (`best`) and 8 (`fast`), no allocator variable.
- **Docs to update.** `docs/benchmarks/presets.md` (a line under [Baseline Stage 1](presets.md#baseline-stage-1) and the repeat-run note of `:152`), `docs/benchmarks/episode-asr-analysis.md:172` ("comes with the founder's next regular bench run"), the kept blocks `docs/benchmarks/bench_best_<date>.md` and `bench_fast_<date>.md` if it deviates, otherwise a single line "no regression".
- **Status.** done (run of 2026-12-07 on commit `31c6130`). Block: [`bench_fast_best_20261207.md`](bench_fast_best_20261207.md), status `ok`. Verdict (no CER or chrF regression; the block's runtimes are a cold first run, warm blocks compared) is in [presets.md](presets.md#no-regression-check-2026-12-07).

### `vad-on-off-gpu`

- **Measures.** `--no-vad` against VAD on, `best`, on the two clips with a `vocalizations.tsv`: speech false-drop, unmatched cues by class, CER and ASR decode time. Neither mode has GPU numbers.
- **Command.** Two runs on the same commit and machine ([bench.md:66-91](bench.md#vad-on-and-off-gpu-comparison)):
  `uv run --extra rocm pewpew-syncro-fetch-clips --only priest-of-darkness-fight-1936`, then
  `uv run --extra rocm pewpew-syncro-bench --preset best --clips dbz-goku-vs-vegeta priest-of-darkness-fight-1936 --output benchmarks/results/vad-on.json` and the same with `--no-vad --output benchmarks/results/vad-off.json`.
- **Inputs.** Both clips fetched, **needs dbz**, models, Ollama. Check that both clips are under `clips` and `settings.vad` is `true` and `false`.
- **Docs to update.** `docs/benchmarks/bench.md:68` ("No GPU numbers exist yet"), `docs/usage.md:145` ("A GPU comparison of both modes is still to be run"), `docs/benchmarks/vad-sweep.md:297`, `docs/benchmarks/presets.md:168` (finding 1: "Next: the GPU comparison").
- **Status.** done (run of 2026-12-07 on commit `31c6130`). Blocks: [`bench_vad-on_20261207.md`](bench_vad-on_20261207.md), [`bench_vad-off_20261207.md`](bench_vad-off_20261207.md), both `ok`. Figures read into [bench.md](bench.md#vad-on-and-off-gpu-comparison), [usage.md](../usage.md#without-vad), [vad-sweep.md](vad-sweep.md#reading-these-results), [presets.md](presets.md#findings-and-next-steps) and [known-limitations.md](../known-limitations.md#missing-lines-in-fast-fight-heavy-scenes). Decision: the default stays VAD on (`--no-vad`: false-drop 0.227 to 0.091, but CER 0.347 to 0.531 and 7.7 times the decode time).

### `vad-merge-gap-gpu`

- **Measures.** The GPU confirmation of the `vad_merge_gap_s = 1` default against 0 and 30 s on the `transformers` backend (`total.cer`, `speech_false_drop_rate`, `asr_decode_seconds`, `timing`).
- **Command.** `for GAP in 0 1 30; do uv run --extra rocm pewpew-syncro-bench --asr-only --preset best --vad-merge-gap-s $GAP --output benchmarks/results/merge-gap-$GAP.json; done` ([vad-sweep.md:657-670](vad-sweep.md#confirm-on-a-gpu)). Keep 1 s only if CER and false-drop are not worse than with 0, decode time falls and timing stays good enough.
- **Inputs.** All clips, **needs dbz**, the Whisper model; no Ollama (`--asr-only`).
- **Docs to update.** `docs/benchmarks/vad-sweep.md:657-670` and the decision at `:640`, `docs/usage.md:126` ("the confirmation on a GPU is pending").
- **Status.** done (run of 2026-12-07 on commit `31c6130`). Blocks: [`bench_vad-merge-gap-0_20261207.md`](bench_vad-merge-gap-0_20261207.md), [`-1_`](bench_vad-merge-gap-1_20261207.md), [`-30_`](bench_vad-merge-gap-30_20261207.md), all `ok`. The `--asr-redecode` half still needs an NVIDIA GPU, see [Not on the RX 9070](#not-on-the-rx-9070). Figures and decision in [vad-sweep.md](vad-sweep.md#confirm-on-a-gpu) and [usage.md](../usage.md#merging-spans): the rule is met, 1 s stays the default (CER 0.345 against 0.378 with merging off, same false-drop 0.227, ASR decode 44.2 s against 84.9 s; timing is worse, mean 0.71 / 0.69 s against 0.42 / 0.37 s).

### `vad-pad-gpu`

- **Measures.** `vad_pad_ms` 200 against the default 30 on the `transformers` backend, `fast` and `best`, two passes of each value. A CPU run missed the decision rule only narrowly.
- **Command.** `uv run --extra rocm pewpew-syncro-bench --asr-only --preset fast best --vad-pad-ms 30 --output benchmarks/results/vad-pad-30.json` and the same with `200` in both places, each twice (`docs/benchmarks/presets.md:153`). Judge it by the rule of [the decision](vad-sweep.md#decision-the-default-stays-vad_pad_ms--30); the CER over all clips, including those the bench `TOTAL` leaves out, is computed from the subtitle files.
- **Inputs.** All clips, **needs dbz**, the Whisper models.
- **Docs to update.** `docs/benchmarks/presets.md:153`, `docs/benchmarks/vad-sweep.md:979` ("a GPU run of 200 against 30 is pending") and the decision at `:964`.
- **Status.** done (run of 2026-12-07 on commit `31c6130`). Blocks: [`pad-30 run1`](bench_vad-pad-30-run1_20261207.md), [`pad-200 run1`](bench_vad-pad-200-run1_20261207.md), [`pad-30 run2`](bench_vad-pad-30-run2_20261207.md), [`pad-200 run2`](bench_vad-pad-200-run2_20261207.md), all `ok`. Judged by the [decision rule](vad-sweep.md#decision-the-default-stays-vad_pad_ms--30): not met, so `Config.vad_pad_ms` stays 30. `fast` gets worse (bench `TOTAL` CER 0.333 to 0.347, both mean deviations worse), `best` better (0.345 to 0.313). Figures in [vad-sweep.md](vad-sweep.md#gpu-confirmation-200-against-30) and [presets.md](presets.md#pending). The speech-only CER over all clips the rule also names is not computed: the subtitle files of the run are not committed.

### `asr-split-gaps-gpu`

- **Measures.** `--asr-split-at-gaps` off and on at the preset batch size, `best`, `transformers` backend: `total.timing`, `total.cer`, `total.asr_decode_seconds`, the `transcribe` VRAM against the 8 GiB bar and host memory.
- **Command.** For the `transformers` backend (the only one on ROCm), two passes each: `uv run --extra rocm pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --output benchmarks/results/split-off-transformers.json` and the same with `--asr-split-at-gaps --output benchmarks/results/split-on-transformers.json` ([vad-sweep.md:526-536](vad-sweep.md#with-splitting-at-silent-gaps)).
- **Inputs.** All clips, the Whisper model. Risk: on the CPU the setting multiplied host memory (29.9 GiB when it was stopped, `docs/usage.md:134`); the setting has no finished GPU run yet. The peak ASR VRAM with the setting is the other thing this run reads (note below).
- **Docs to update.** `docs/benchmarks/vad-sweep.md:526` and the decision at `:516`, `docs/usage.md:132-134`.
- **Status.** open, **re-added**. Of the four runs of 2026-12-07 only the two without the setting finished: [`split-off-run1`](bench_split-off-run1_20261207.md) and [`split-off-run2`](bench_split-off-run2_20261207.md), `ok`. Both runs with `--asr-split-at-gaps` have `status: CRASHED`: [`split-on-run1`](bench_split-on-run1_20261207.md) and [`split-on-run2`](bench_split-on-run2_20261207.md), in preset `best`, clip `humanity-balloons-1937`, step transcribe (`IndexError` in `_extract_token_timestamps` of the Whisper generation; details in [separation-parts-eval.md](separation-parts-eval.md#4-failures)). It crashed in both runs on the same clip. **Fixed since commit `9d6884e`:** `_guard_token_timestamps` in `steps/asr.py` extracts the words of a batch whose windows were partly decoded again without the window lengths, and gives zero timestamps with a warning if the extraction still fails; the regression test is `tests/test_asr.py::test_word_timestamps_survive_a_retry_of_part_of_a_batch` (the fallback cases are in the same file). Since commit `b28a1ac` a GPU out-of-memory in that extraction is no longer swallowed there: it reaches the batch-size fallback (`test_an_out_of_memory_in_the_token_timestamp_extraction_lowers_the_batch_size`). The fix is tested on a tiny model, not on the GPU. The `on` half stays open: the next collected run checks on the RX 9070 that both `on` passes finish ([Next run](#next-run)). The crash above is the historical record of the 2026-12-07 run.
- **Re-measure the peak ASR VRAM with the setting (added after the VRAM change).** The two `on` runs peaked at 15.89 and 15.12 GiB against 6.34 GiB `off`, but only because batch size 4 ran out of memory and the figure includes that failed attempt; the cause is the encoder self-attention that word timestamps kept (2.68 GiB per window for `large-v3`), see [usage.md](../usage.md#word-timestamps). `_skip_encoder_attentions` (`steps/asr.py`) removes it; **the new peak is not measured**. No new part and no script change is needed: this existing part measures it, with the same command, on the same clips (the `on` pass, `best`, batch size 4, `--asr-only`). Read `steps.transcribe.vram_gib` of `split-on-transformers.json` (and that no "ASR batch size lowered" line appears) against the 6.34 GiB `off` figure and the 8 GiB bar, then update the "GPU memory on `transformers`" paragraph of `docs/usage.md` (Word timestamps). The same two `on` passes show whether the crash is gone (`status: ok`, no `CRASH` line) and whether a batch with an out-of-memory in the extraction lowers the batch size instead of stopping. The part's inputs, command and docs lines above stay as they are.

### `vad-rescue-gpu`

- **Measures.** The opt-in second VAD pass (`--vad-rescue-threshold P`, off by default) on and off at `0.3`, on the GPU, `best`, `transformers` backend, `--asr-only`: lost lines (`speech_false_drop_rate` and the unmatched cues by class on the two fight clips, `priest-of-darkness-fight-1936` and `dbz-goku-vs-vegeta`), `total.cer` and the speech-only CER over the six clips, `total.asr_decode_seconds`, and the counts of rescued spans and kept segments that the report names. The question is whether the pass recovers lines that the first pass drops in fight-heavy scenes without raising CER or decode time.
- **Command.** Two runs on the same commit and machine, each over all fetched clips (the six clips and the priest fight clip, so both fight clips are in it): `uv run --extra rocm pewpew-syncro-bench --asr-only --preset best --asr-backend transformers --output benchmarks/results/vad-rescue-off.json` and the same with `--vad-rescue-threshold 0.3 --output benchmarks/results/vad-rescue-on.json`. With nothing else pending it runs only this part: `scripts/founder-measure.sh --only vad-rescue-gpu --dbz Vegeta-Vs-Goku.mp4`.
- **Fixed pass.** The `on` run measures the pass with the rescue keep rule (drop when `avg_logprob < -0.7` or `no_speech_prob > 0.3`, plus the hallucination filter) applied on the `transformers` path too: per rescued window, scored once after decoding. No new part is needed for it.
- **Inputs.** All clips, **needs dbz** (the six-clip totals compare with the other `--asr-only` parts only with it), the public clips fetched (the script's setup fetches `priest-of-darkness-fight-1936` with the rest), the Whisper model; no Ollama (`--asr-only`).
- **Docs to update.**
  - `docs/known-limitations.md` ([Missing lines in fast, fight-heavy scenes](../known-limitations.md#missing-lines-in-fast-fight-heavy-scenes)): whether the rescue pass recovers lines, and what it costs.
  - `docs/benchmarks/vad-sweep.md`: a section with the on and off figures next to the other VAD settings.
  - New kept blocks `docs/benchmarks/bench_vad-rescue-off_<date>.md` and `bench_vad-rescue-on_<date>.md` ([bench.md](bench.md#kept-report-blocks)).
- **Status.** open. Pending, see this entry: the flag is built and tested with fakes only, no GPU number exists, and nothing waits for it (the default stays off).

### `translation-vram-gpu`

- **Measures.** The peak `size_vram` that Ollama reports, chrF and runtime on the GPU for the translation models that have no GPU number yet, `translategemma:12b` and `qwen3:8b`. The two preset models already have theirs from the [GPU results](presets.md#results-gpu) and the baseline (`qwen3.5:9b` 5.22 GiB, `translategemma:4b` 2.68 GiB, `docs/benchmarks/presets.md:127`), so they are not run again.
- **Command.** `ollama pull translategemma:12b && ollama pull qwen3:8b`, then for each of the two: `uv run --extra rocm pewpew-syncro-bench --translate-only --translation-model "$model" --output "benchmarks/results/translate-${model//[:\/]/-}.json"` ([translation-models.md](translation-models.md#measured-on-gpu)).
- **Inputs.** The four clips with a `de.srt` (`dbz-goku-vs-vegeta` has none, no dbz step), Ollama.
- **Docs to update.** `docs/benchmarks/translation-models.md:75-85` (the section "GPU VRAM (pending)" and the per-model table above it).
- **Status.** done (run of 2026-12-07 on commit `31c6130`). Blocks: [`bench_translate-translategemma-12b_20261207.md`](bench_translate-translategemma-12b_20261207.md), [`bench_translate-qwen3-8b_20261207.md`](bench_translate-qwen3-8b_20261207.md), both `ok`. Figures read into [translation-models.md](translation-models.md#measured-on-gpu), [usage.md](../usage.md#larger-translation-model), [install-rocm.md](../install-rocm.md) and [install-cuda.md](../install-cuda.md). Result: `translategemma:12b` peaks at 7.50 GiB with no offload, so it fits the 8 GiB bar (0.50 GiB left; the CPU-era "does not fit" came from adding a KV estimate to Ollama's `size`); chrF 53.8 against 57.3 for `qwen3.5:9b`. `qwen3:8b`: 5.20 GiB, chrF 51.4. Decision: no default changes; the 12b stays opt-in, `qwen3:8b` is not recommended ([decision](translation-models.md#decision-model-choice)).

### `translation-12b-quants`

- **Measures.** Peak VRAM and chrF of two smaller community quants of `translategemma:12b` (`i1-IQ4_XS` 6.55 GB, `i1-Q3_K_M` 6.01 GB), to see whether the 12b can fit 8 GiB.
- **Command.** `ollama pull hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS` and `...:i1-Q3_K_M`, then for each `uv run --extra rocm pewpew-syncro-bench --translate-only --translation-model hf.co/mradermacher/translategemma-12b-it-i1-GGUF:<quant> --output benchmarks/results/translate-12b-<quant>.json` ([translation-models.md](translation-models.md#smaller-12b-quants-gpu)).
- **Inputs.** `hf.co` must be reachable from the founder's machine; the four clips with a `de.srt`.
- **Docs to update.** `docs/benchmarks/translation-models.md:63-65` ("They were not measured") and `:87-97`.
- **Status.** done (run of 2026-12-07 on commit `31c6130`). Blocks: [`bench_translate-12b-i1-IQ4_XS_20261207.md`](bench_translate-12b-i1-IQ4_XS_20261207.md), [`bench_translate-12b-i1-Q3_K_M_20261207.md`](bench_translate-12b-i1-Q3_K_M_20261207.md), both `ok`. Figures read into [translation-models.md](translation-models.md#smaller-12b-quants-gpu). `i1-IQ4_XS`: 6.69 GiB, chrF 52.4; `i1-Q3_K_M`: 6.18 GiB, chrF 53.2; the default 12b tag already fits at 7.50 GiB (chrF 53.8). Decision: no quant is adopted (none beats a preset model; both need an `hf.co` pull); no default changes.

### `translation-context-gpu`

- **Measures.** Translation with 3 lines of earlier context against none, on the GPU: chrF and runtime. Measured on the CPU only (55.90 against 54.61 `best`, 51.90 against 51.40 `fast`); the default stays 0.
- **Command.** For each preset: `uv run --extra rocm pewpew-syncro-bench --translate-only --preset best --translation-context 3 --output benchmarks/results/context-3-best.json` and the same with `--translation-context 0` (`docs/benchmarks/translation-context.md:13`), then `--preset fast`.
- **Inputs.** The four clips with a `de.srt`, Ollama with both translation models.
- **Docs to update.** `docs/benchmarks/translation-context.md:13` and the limits at `:105` ("no GPU was measured").
- **Status.** done (run of 2026-12-07 on commit `31c6130`). Blocks: [`context-3-best`](bench_context-3-best_20261207.md), [`context-0-best`](bench_context-0-best_20261207.md), [`context-3-fast`](bench_context-3-fast_20261207.md), [`context-0-fast`](bench_context-0-fast_20261207.md), all `ok`. Figures read into [translation-context.md](translation-context.md#gpu-run) and [usage.md](../usage.md#translation-context). Decision: the default stays 0 for both presets (context 3 gives chrF 56.2 against 57.3 for `best` and 51.5 against 51.8 for `fast`; runtime unchanged).

### `translation-swap`

- **Measures.** Whether the `best` over `fast` chrF gain (+1.3 to +8.1) comes from ASR or from the translation model: each preset with the other's translation model.
- **Command.** `uv run --extra rocm pewpew-syncro-bench --preset best --translation-model translategemma:4b --output benchmarks/results/swap-best-4b.json` and `uv run --extra rocm pewpew-syncro-bench --preset fast --translation-model qwen3.5:9b --output benchmarks/results/swap-fast-9b.json` (`docs/benchmarks/presets.md:151`; finding 5 at `:176` asks to repeat once for the spread).
- **Inputs.** All clips (the dbz copy step if the six-clip totals are to be compared with the baseline), Ollama with both models.
- **Docs to update.** `docs/benchmarks/presets.md:151` and `:176`.
- **Status.** done (run of 2026-12-07 on commit `31c6130`). Blocks: [`bench_swap-best-4b_20261207.md`](bench_swap-best-4b_20261207.md), [`bench_swap-fast-9b_20261207.md`](bench_swap-fast-9b_20261207.md), both `ok`. Figures read into [presets.md](presets.md#translation-model-swap). Of the 3.9 chrF gap of `best` over `fast`, 2.5 to 2.9 come from the translation model and 1.0 to 1.4 from the ASR model; the spread of the preset setups between two runs is 0.1 and 0.8. Decision: no preset changes.

### `asr-beams-batch1`

- **Measures.** VRAM headroom of `best` with more beams at batch size 1 (the 8 GB verdict rests on 1 beam).
- **Command.** `uv run --extra rocm pewpew-syncro-bench --preset best --asr-beams 5 --asr-batch-size 1 --output benchmarks/results/beams5-batch1.json` (`docs/benchmarks/presets.md:150`, finding 4 at `:175`).
- **Inputs.** All clips, models, Ollama.
- **Docs to update.** `docs/benchmarks/presets.md:141` (limits of the 8 GB verdict), `:150` and `:175`; `docs/usage.md:159`.
- **Status.** done (run of 2026-12-07 on commit `31c6130`). Block: [`bench_beams5-batch1_20261207.md`](bench_beams5-batch1_20261207.md), `ok`. Figures read into [presets.md](presets.md#more-beams-at-batch-1) and [usage.md](../usage.md#vram-on-16-gb-cards). Result: 5 beams at batch 1 peak at 6.21 GiB (1.79 GiB under the 8 GiB bar); CER 0.340 against 0.345 and chrF 53.3 against 53.3, with 106.3 s of ASR against 50.7 to 80.0 s at the preset. Decision: no default changes; 1 beam at batch 4 stays, 5 beams stay an opt-in.

### `batch-spread`

- **Measures.** The spread between runs and the batch size choice, with `--asr-batch-size 2` against the preset sizes.
- **Command.** `uv run --extra rocm pewpew-syncro-bench --preset fast best --asr-batch-size 2 --output benchmarks/results/batch2.json`. The repeat at the preset batch sizes is `regression-baseline`, so it is not run again here (`docs/benchmarks/presets.md:152`).
- **Inputs.** All clips, models, Ollama.
- **Docs to update.** `docs/benchmarks/presets.md:152` and the [chosen batch sizes](presets.md#chosen-batch-sizes), `docs/usage.md:159` ("no size was run twice").
- **Status.** done (run of 2026-12-07 on commit `31c6130`). Block: [`bench_fast_best-batch2_20261207.md`](bench_fast_best-batch2_20261207.md), `ok`; the other half of the spread is the run of `regression-baseline`. Figures read into [presets.md](presets.md#batch-size-2-against-the-preset-sizes-2026-12-07) and [usage.md](../usage.md#vram-on-16-gb-cards). Result: `fast` at batch 2 has CER 0.330 and chrF 48.7 against 0.333 and 49.4 at batch 8 (peak 2.99 against 3.55 GiB); `best` at batch 2 equals batch 4 on every clip (CER 0.345, chrF 53.3; peak 5.37 against 6.65 GiB). A setting repeated on the same commit gave the same CER; only the ASR time varied (5.1 s for `fast`, 14.6 s for `best`). Decision by the rule of the [chosen batch sizes](presets.md#chosen-batch-sizes): no default changes, `best` stays 4 and `fast` stays 8.

### `episode-merge-gap-3`

- **Measures.** Whether merging VAD spans across 3 s instead of 1 s makes `best` decode the episode faster (136 windows become 68); it would show the saving, not the timing cost.
- **Command.** `uv run --extra rocm pewpew-syncro-bench --episode FILE --preset best --vad-merge-gap-s 3 --output benchmarks/results/episode-merge3.json`, to compare with the 277.9 s decode of the [episode run](bench_episode_20261205.md) (`docs/benchmarks/episode-asr-analysis.md:194`).
- **Inputs.** The episode file.
- **Docs to update.** `docs/benchmarks/episode-asr-analysis.md:186-194`.
- **Status.** open, **on hold**: the runtime target is met (346.0 s against about 350 s), the analysis "neither runs nor requests that test", and new sweeps need an explicit founder request. It is listed so that it is not asked for twice; the script never runs it by default.

## Next run

The next collected run of `scripts/founder-measure.sh` covers only what is open by default: `separation-clips-bandit-v2` (it needs the dbz clip, `--dbz FILE` if it is not in place), `separation-episode` (it needs `--episode FILE`), the `on` half of `asr-split-gaps-gpu` (it checks the fix of the earlier crash, see its status) and `vad-rescue-gpu` (it needs the dbz clip, as the first one). The script keeps every part in its `PART_TABLE`, but a plain run selects exactly these four (the `done` parts and the backlog stay out):

```bash
scripts/founder-measure.sh --episode FILE --dbz Vegeta-Vs-Goku.mp4
```

With this selection `separation-episode` runs as `scripts/bench-separation.sh --episode-only --episode FILE`: the clip bench does not run again. The `done` parts are not asked for again ([Done](#done)).

## Done

Covered by a recorded founder run; listed with the block, not run again.

| Topic | Evidence | Block |
| --- | --- | --- |
| Founder run `scripts/founder-measure.sh` of 2026-12-07 (commit `31c6130`) on the RX 9070: parts `separation-clips`, `regression-baseline`, `vad-on-off-gpu`, `vad-merge-gap-gpu`, `vad-pad-gpu`, `translation-vram-gpu`, `translation-12b-quants`, `translation-context-gpu`, `translation-swap`, `asr-beams-batch1`, `batch-spread`, and the `off` half of `asr-split-gaps-gpu` | [parts above](#parts), [separation-parts-eval.md](separation-parts-eval.md) | the blocks named in each part's status line, all listed in [bench.md](bench.md#kept-report-blocks) |
| Whole episode through both presets, runtime and peak VRAM on the RX 9070 (2026-12-05, commit `7849865`): `fast` 178.3 s, `best` 346.0 s, peak VRAM 6.68 GiB, no offload, no allocator variable | [presets.md](presets.md#alpha-acceptance-run), [alpha-acceptance.md](../alpha-acceptance.md) | [bench_episode_20261205.md](bench_episode_20261205.md) |
| Baseline Stage 1: both presets on six clips, CER, chrF, timing, VRAM | [presets.md](presets.md#baseline-stage-1) | [bench_best_20261205.md](bench_best_20261205.md), [bench_fast_20261205.md](bench_fast_20261205.md) |
| No allocator default: both presets run without crash with no variable set | the alpha run (`env: none`), [usage.md](../usage.md#expandable-segments) | [bench_episode_20261205.md](bench_episode_20261205.md) |
| First GPU run, both presets (2026-12-02) and batch sizes 2, 4 and 8 (2026-12-03) | [presets.md](presets.md#results-gpu), [batch size](presets.md#batch-size-gpu) | [bench_result.md](bench_result.md); the batch-size blocks are not kept |
| Fresh install on the RX 9070 | [alpha-acceptance.md](../alpha-acceptance.md) criterion 2 | [install-rocm.md](../install-rocm.md#fresh-install-check-2026-12-05) |
| Old whole-file voice separation trial on the RX 9070 (394.62 s, 0.97 GiB VRAM, 10.26 GiB RSS); history, not the pipeline step | [voice-separation-trial.md](../research/voice-separation-trial.md) | [bench_separation-episode_20261206.md](bench_separation-episode_20261206.md) |
| `best` at batch 8 with expandable segments: crashed on ROCm, the run is dropped | [presets.md](presets.md#dropped-for-rocm-best-at-batch-8-with-expandable-segments) | none |
| Temperature fallback of `best`: ruled out on the CPU count, no GPU run (decision of the CEO) | [episode-asr-analysis.md](episode-asr-analysis.md#temperature-fallback-cpu-count-on-best) | none |

## Not on the RX 9070

These are open in the docs but no part of this list can run them. They are named so that nobody asks the founder for them.

| Topic | Why not a part | Where |
| --- | --- | --- |
| `ctranslate2` on a GPU (transcribe time, CER against the span loop, peak VRAM), the per-backend `compression_ratio_threshold` effect, `--asr-redecode`, `--asr-split-at-gaps` on `ctranslate2` | Needs an NVIDIA GPU; ROCm runs `transformers` only | `docs/benchmarks/presets.md:154-161`, `docs/install-cuda.md:111`, `docs/benchmarks/vad-sweep.md:755-768` |
| CUDA and `expandable_segments` on CUDA, the whole NVIDIA install | Needs an NVIDIA GPU; documented as untested | `docs/usage.md:178`, `docs/known-limitations.md:17-19` |
| Both presets on a real 8 GB card (RX 9060 XT), other AMD cards (gfx1200, gfx1100/1101/1102) | Needs other hardware; outside the alpha acceptance scope | `docs/benchmarks/presets.md:149`, `docs/install-rocm.md:42-45`, `docs/known-limitations.md:21-23` |
| The founder's listening rating of the separation (voice clean, artefacts, dialogue kept out, overall), and whether the seams can be heard | A person listening, not a measurement. The excerpts of `separation-clips` and `separation-episode` are its input. It is not a script part, but the sheet is prepared by the script: when a separation part ran, `scripts/founder-measure.sh` writes `docs/benchmarks/listening-sheet_<date>.md` (an existing name gets `_2`, `_3`) and names it in its summary under `== Listening sheet` and under "Files written". It has one row per excerpt and model (mix, background, seam 1, 2 …, seam max) with the metrics already filled in; **to fill in** per row: `speech audible in background (yes/no)`, `artefacts 1–5` (1 = clean, 5 = very disturbing) and, on `seam` rows, `seam audible (yes/no)`. Open the file in a text editor and save it under the same name; nothing is typed in a terminal and no extra run is asked. **Where the verdict goes:** into the sheet file itself, committed as it is (or the filled table pasted into the chat for an agent to commit). An agent then carries it into [separation-parts-eval.md, section 5](separation-parts-eval.md#5-listening-verdict) and into [voice-separation-trial.md](../research/voice-separation-trial.md#founder-listening-rating). How the sheet is built: [bench.md](bench.md#listening-sheet) | `docs/research/voice-separation-trial.md:348-377`, `docs/benchmarks/bench.md:272`, `docs/usage.md:303` |
| Listening check of the annotated fight-clip lines; references of the clips checked by a Japanese speaker | A person listening. `scripts/check-lines.sh` prepares it and runs on any machine; it is not a GPU run and no script part yet | `docs/benchmarks/vocalizations.md:33`, `docs/benchmarks/clips.md:46` |
| German naturalness and translation quality read by a German speaker; speech removal on anime judged by ear | A person reading or listening; no script part yet | `docs/benchmarks/translation-models.md:73`, `docs/research/local-ai-stack.md:284` |
