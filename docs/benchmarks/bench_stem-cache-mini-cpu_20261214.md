== Run A (cold): empty cache folder benchmarks/results/stem-cache, BandIt Plus, CPU, stem_window with the cache on
== Command 1/2: .venv/bin/python -m pewpew_syncro.benchmarks.stem_window --clips built-inakura-terraces --window-seconds 60 --separation-model bandit-plus --out benchmarks/results/stem-cache-mini/A/stem-window-built
== started 2026-12-14T21:07:32Z, wall 461 s, exit 0
Stem cache: benchmarks/results/stem-cache
stem window: built-inakura-terraces
<repo>/.venv/lib/python3.12/site-packages/torch/jit/_serialization.py:176: FutureWarning: `torch.jit.load` is deprecated. Please switch to `torch.export`.
  warnings.warn(
stem window: built-inakura-terraces: separated (stored in the cache)
clip                    window s  cues  cue s     stem  RMS dB  silero  mix silero
built-inakura-terraces  0.0-60.0     8   39.4   speech    -0.9   0.911       0.904
built-inakura-terraces  0.0-60.0     8   39.4    music   -10.0   0.033       0.904
built-inakura-terraces  0.0-60.0     8   39.4  effects   -11.3   0.000       0.904

RMS dB: stem RMS in the cues relative to the mix RMS there; silero: share of the cue time with speech by the Silero judge
stems of built-inakura-terraces: separated (stored in the cache)
{"built-inakura-terraces":{"window_start_s":0.0,"window_end_s":60.0,"cues":8,"cue_seconds":39.4,"mix_silero_share":0.9038071065989848,"stems":{"speech":{"rms_in_cues_db":-0.9022491760209592,"silero_share":0.9114213197969543},"music":{"rms_in_cues_db":-9.999296838569471,"silero_share":0.03299492385786802},"effects":{"rms_in_cues_db":-11.31178285438811,"silero_share":0.0}},"stems_from":"separated","cache":"stored in the cache","worker":{"wall_seconds":455.4,"extract_seconds":0.13,"model_seconds":455.18,"mix_seconds":0.1,"peak_rss_gib":1.89,"rss_after_load_peak_gib":0.79,"rss_after_load_gib":0.76,"rss_after_first_part_peak_gib":1.89,"rss_after_first_part_gib":1.11},"outputs":"benchmarks/results/stem-cache-mini/A/stem-window-built/built-inakura-terraces"}}
== Command 2/2: .venv/bin/python -m pewpew_syncro.benchmarks.stem_window --clips sisters-gion-1936 --separation-model bandit-plus --out benchmarks/results/stem-cache-mini/A/stem-window-film
== started 2026-12-14T21:15:15Z, wall 266 s, exit 0
Stem cache: benchmarks/results/stem-cache
stem window: sisters-gion-1936
<repo>/.venv/lib/python3.12/site-packages/torch/jit/_serialization.py:176: FutureWarning: `torch.jit.load` is deprecated. Please switch to `torch.export`.
  warnings.warn(
stem window: sisters-gion-1936: separated (stored in the cache)
clip                window s  cues  cue s     stem  RMS dB  silero  mix silero
sisters-gion-1936  44.2-74.2    12   23.8   speech    -5.8   0.312       0.953
sisters-gion-1936  44.2-74.2    12   23.8    music    -5.5   0.574       0.953
sisters-gion-1936  44.2-74.2    12   23.8  effects    -6.7   0.716       0.953

RMS dB: stem RMS in the cues relative to the mix RMS there; silero: share of the cue time with speech by the Silero judge
stems of sisters-gion-1936: separated (stored in the cache)
{"sisters-gion-1936":{"window_start_s":44.2,"window_end_s":74.2,"cues":12,"cue_seconds":23.8,"mix_silero_share":0.9529411764705886,"stems":{"speech":{"rms_in_cues_db":-5.826061954345887,"silero_share":0.3117647058823532},"music":{"rms_in_cues_db":-5.5483253142642655,"silero_share":0.573949579831933},"effects":{"rms_in_cues_db":-6.664608799534182,"silero_share":0.7159663865546219}},"stems_from":"separated","cache":"stored in the cache","worker":{"wall_seconds":261.35,"extract_seconds":0.14,"model_seconds":261.16,"mix_seconds":0.05,"peak_rss_gib":1.79,"rss_after_load_peak_gib":0.79,"rss_after_load_gib":0.76,"rss_after_first_part_peak_gib":1.79,"rss_after_first_part_gib":1.01},"outputs":"benchmarks/results/stem-cache-mini/A/stem-window-film/sisters-gion-1936"}}
== Run A total: 727 s (12 min 7 s). Cache after run A: 8 files in 2 entries, 95258696 bytes (91 MB by du -sh)
== Run B (cached): the same two commands, same cache folder, --out benchmarks/results/stem-cache-mini/B/...
== Command 1/2 started 2026-12-14T21:19:50Z, wall 5 s, exit 0
Stem cache: benchmarks/results/stem-cache
stem window: built-inakura-terraces
<repo>/.venv/lib/python3.12/site-packages/torch/jit/_serialization.py:176: FutureWarning: `torch.jit.load` is deprecated. Please switch to `torch.export`.
  warnings.warn(
stem window: built-inakura-terraces: from the cache (from cache, not measured: no separation time, no memory figure)
clip                    window s  cues  cue s     stem  RMS dB  silero  mix silero
built-inakura-terraces  0.0-60.0     8   39.4   speech    -0.9   0.911       0.904
built-inakura-terraces  0.0-60.0     8   39.4    music   -10.0   0.033       0.904
built-inakura-terraces  0.0-60.0     8   39.4  effects   -11.3   0.000       0.904

RMS dB: stem RMS in the cues relative to the mix RMS there; silero: share of the cue time with speech by the Silero judge
stems of built-inakura-terraces: from the cache (from cache, not measured: no separation time, no memory figure)
{"built-inakura-terraces":{"window_start_s":0.0,"window_end_s":60.0,"cues":8,"cue_seconds":39.4,"mix_silero_share":0.9038071065989848,"stems":{"speech":{"rms_in_cues_db":-0.9022491760209592,"silero_share":0.9114213197969543},"music":{"rms_in_cues_db":-9.999296838569471,"silero_share":0.03299492385786802},"effects":{"rms_in_cues_db":-11.31178285438811,"silero_share":0.0}},"stems_from":"cache","cache":"hit","worker":null,"timing":"from cache, not measured","outputs":"benchmarks/results/stem-cache-mini/B/stem-window-built/built-inakura-terraces"}}
== Command 2/2 started 2026-12-14T21:19:55Z, wall 4 s, exit 0
Stem cache: benchmarks/results/stem-cache
stem window: sisters-gion-1936
<repo>/.venv/lib/python3.12/site-packages/torch/jit/_serialization.py:176: FutureWarning: `torch.jit.load` is deprecated. Please switch to `torch.export`.
  warnings.warn(
stem window: sisters-gion-1936: from the cache (from cache, not measured: no separation time, no memory figure)
clip                window s  cues  cue s     stem  RMS dB  silero  mix silero
sisters-gion-1936  44.2-74.2    12   23.8   speech    -5.8   0.312       0.953
sisters-gion-1936  44.2-74.2    12   23.8    music    -5.5   0.574       0.953
sisters-gion-1936  44.2-74.2    12   23.8  effects    -6.7   0.716       0.953

RMS dB: stem RMS in the cues relative to the mix RMS there; silero: share of the cue time with speech by the Silero judge
stems of sisters-gion-1936: from the cache (from cache, not measured: no separation time, no memory figure)
{"sisters-gion-1936":{"window_start_s":44.2,"window_end_s":74.2,"cues":12,"cue_seconds":23.8,"mix_silero_share":0.9529411764705886,"stems":{"speech":{"rms_in_cues_db":-5.826061954345887,"silero_share":0.3117647058823532},"music":{"rms_in_cues_db":-5.5483253142642655,"silero_share":0.573949579831933},"effects":{"rms_in_cues_db":-6.664608799534182,"silero_share":0.7159663865546219}},"stems_from":"cache","cache":"hit","worker":null,"timing":"from cache, not measured","outputs":"benchmarks/results/stem-cache-mini/B/stem-window-film/sisters-gion-1936"}}
== Run B total: 9 s. No separation worker was started (no worker.log under benchmarks/results/stem-cache-mini/B)
== Compare (metric JSON of A and B without stems_from, cache, worker, timing, outputs):
==   diff <(python3 norm.py A-built.txt) <(python3 norm.py B-built.txt)   -> no output (identical)
==   diff <(python3 norm.py A-film.txt) <(python3 norm.py B-film.txt)     -> no output (identical)
==   cmp of speech.wav, stems/music.wav, stems/effects.wav of the film window A vs B -> byte-identical
