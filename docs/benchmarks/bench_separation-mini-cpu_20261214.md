Mini set: model bandit-plus, CPU, outputs in benchmarks/results/separation-mini/20261214T193511Z
== 1/2 built clip built-inakura-terraces
== 1/4 Separation environment (.venv-separation, extra separation-cpu)
Resolved 185 packages in 1ms
Checked 112 packages in 0.58ms
== 2/4 App environment (.venv)
Resolved 185 packages in 1ms
Checked 66 packages in 1ms
== 3/4 Public clips: skipped (SKIP_FETCH=1)
== 4/4 pewpew-syncro-bench --separation (the step fetches and verifies its weights first)
separation: built-inakura-terraces
<repo>/.venv/lib/python3.12/site-packages/torch/jit/_serialization.py:176: FutureWarning: `torch.jit.load` is deprecated. Please switch to `torch.export`.
  warnings.warn(

================================================================================
Paste everything between the two lines below (the whole report block) into the chat.
The block is also saved as benchmarks/results/separation/20261214T193511Z/report-block.txt
================================================================================
===== PEWPEW BENCH REPORT =====
status: ok
mode: separation quality (BandIt Plus worker of the pipeline step; metrics with Silero VAD on the CPU)
separation: extra cpu, parts of 300 s with 5 s overlap, language ja
commit: c9d80e2
date: 2026-12-14T20:43:37+01:00
GPU: unknown, VRAM unknown
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.8-1-cachyos

clip                    audio s  cues  leakage  mix_speech  RMS in cues dB  loss out of cues dB  leak_floor  voice_dB  wall s  peak VRAM GiB  peak RSS GiB  SI-SDR voice dB  SI-SDR bg dB  speech in bg dB
built-inakura-terraces     60.0     8    0.000       0.904            -7.5                -39.5       0.000      -0.9   500.2            n/a          1.77             24.0          18.3            -47.1
TOTAL                      60.0     8    0.000       0.904            -7.5                -39.5       0.000      -0.9   500.2            n/a          1.77             24.0          18.3            -47.1

leakage: share of the cue time with VAD speech in the background stem (0 = none left)
mix_speech: the same judge and settings on the original mix instead of the background stem (the most leakage there could be; the same for every model, computed once per clip)
RMS in cues: background relative to the mix inside the cues in dB (the voice removed lowers it)
loss out of cues: energy of mix - background relative to the mix outside the cues in dB (-120 = floor, nothing lost; 0 = all lost)
leak_floor: share of the time outside the cues with VAD speech in the background stem (the judge's false alarms)
voice_dB: voice stem relative to the mix inside the cues in dB (very negative = the voice stem is near silent)
TOTAL: the metrics are means over the clips, audio s and wall s sums, the peaks maxima; n/a = not measured
SI-SDR voice / bg: scale-invariant SDR of the voice stem against the true speech and of the background stem against the true background in dB (higher is better; clips without true stems: n/a)
speech in bg: energy of the projection of the background stem onto the true speech relative to the true speech in dB (about 0 = all the speech is still in the background, very low = none)
excerpts: 20 s of mix and background per clip from the start of its first cue (kept inside the clip) as excerpts/<clip>.mix.wav and <clip>.background.wav next to the result file

per stem (music and effects are the raw stems before they are added to the background)
clip                          stem  RMS in cues dB  leakage
built-inakura-terraces  background            -7.5    0.000
built-inakura-terraces       music           -10.0    0.033
built-inakura-terraces     effects           -11.3    0.000
TOTAL                   background            -7.5    0.000
TOTAL                        music           -10.0    0.033
TOTAL                      effects           -11.3    0.000
per stem: RMS in cues = the stem relative to the mix inside the cues in dB, leakage = the same judge on the stem; background = music + effects; absent = the stem was not written (older run, or a model without separate stems)

Results: benchmarks/results/separation/20261214T193511Z/result.json

result JSON (one line):
{"timestamp":"2026-12-14T19:35:11+00:00","mode":"separation","settings":{"separation_extra":"cpu","language":"ja","part_seconds":300.0,"overlap_seconds":5.0,"excerpt_seconds":20.0},"system":{"commit":"c9d80e2","date":"2026-12-14T20:43:37+01:00","gpu":"unknown","vram_total":"unknown","torch":"2.15.0+cu132","torch_hip":"none","torch_cuda":"13.2","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.8-1-cachyos","ollama":"unknown"},"clips":{"built-inakura-terraces":{"audio_seconds":60.0,"cues":8,"cue_seconds":39.4,"mix_speech_in_cues":0.9038071065989848,"voice_leakage":0.0,"rms_ratio_db":-7.461512385983321,"music_effects_loss_db":-39.530799860903194,"leakage_floor":0.0,"voice_rms_in_cues_db":-0.9022491760209592,"si_sdr_voice_db":23.99882234815553,"si_sdr_background_db":18.311918917253568,"speech_in_background_db":-47.14437175294676,"stems":{"background":{"rms_in_cues_db":-7.461512385983321,"leakage":0.0},"music":{"rms_in_cues_db":-9.999296838569471,"leakage":0.03299492385786802},"effects":{"rms_in_cues_db":-11.31178285438811,"leakage":0.0}},"wall_seconds":500.19,"extract_seconds":0.06,"model_seconds":500.01,"mix_seconds":0.1,"peak_vram_reserved_gib":null,"peak_vram_allocated_gib":null,"peak_rss_gib":1.77,"excerpt_start_s":1.8,"excerpts":{"mix":"excerpts/built-inakura-terraces.mix.wav","background":"excerpts/built-inakura-terraces.background.wav"}}},"total":{"clips":1,"audio_seconds":60.0,"cues":8,"mix_speech_in_cues":0.9038071065989848,"stems":{"background":{"rms_in_cues_db":-7.461512385983321,"leakage":0.0},"music":{"rms_in_cues_db":-9.999296838569471,"leakage":0.03299492385786802},"effects":{"rms_in_cues_db":-11.31178285438811,"leakage":0.0}},"voice_leakage":0.0,"rms_ratio_db":-7.461512385983321,"music_effects_loss_db":-39.530799860903194,"leakage_floor":0.0,"voice_rms_in_cues_db":-0.9022491760209592,"si_sdr_voice_db":23.99882234815553,"si_sdr_background_db":18.311918917253568,"speech_in_background_db":-47.14437175294676,"wall_seconds":500.19,"peak_vram_reserved_gib":null,"peak_vram_allocated_gib":null,"peak_rss_gib":1.77},"skipped":{},"failed":{}}
===== END REPORT =====
================================================================================
Listening excerpts (20 s per clip, mix and background, same offset):
  benchmarks/results/separation/20261214T193511Z/excerpts/<clip>.mix.wav
  benchmarks/results/separation/20261214T193511Z/excerpts/<clip>.background.wav
Result JSON: benchmarks/results/separation/20261214T193511Z/result.json
== 1/2 built clip built-inakura-terraces: 507 s (exit 0)
== 2/2 film window sisters-gion-1936
stem window: sisters-gion-1936
<repo>/.venv/lib/python3.12/site-packages/torch/jit/_serialization.py:176: FutureWarning: `torch.jit.load` is deprecated. Please switch to `torch.export`.
  warnings.warn(
clip                window s  cues  cue s     stem  RMS dB  silero  mix silero
sisters-gion-1936  44.2-74.2    12   23.8   speech    -5.8   0.312       0.953
sisters-gion-1936  44.2-74.2    12   23.8    music    -5.5   0.574       0.953
sisters-gion-1936  44.2-74.2    12   23.8  effects    -6.7   0.716       0.953

RMS dB: stem RMS in the cues relative to the mix RMS there; silero: share of the cue time with speech by the Silero judge
{"sisters-gion-1936":{"window_start_s":44.2,"window_end_s":74.2,"cues":12,"cue_seconds":23.8,"mix_silero_share":0.9529411764705886,"stems":{"speech":{"rms_in_cues_db":-5.826061954345887,"silero_share":0.3117647058823532},"music":{"rms_in_cues_db":-5.5483253142642655,"silero_share":0.573949579831933},"effects":{"rms_in_cues_db":-6.664608799534182,"silero_share":0.7159663865546219}},"worker":{"wall_seconds":284.48,"extract_seconds":0.13,"model_seconds":284.3,"mix_seconds":0.05,"peak_rss_gib":1.78,"rss_after_load_peak_gib":0.79,"rss_after_load_gib":0.76,"rss_after_first_part_peak_gib":1.78,"rss_after_first_part_gib":1.01},"outputs":"benchmarks/results/separation-mini/20261214T193511Z/stem-window/sisters-gion-1936"}}
== 2/2 film window sisters-gion-1936: 289 s (exit 0)
== Wall time per run
  1/2 built clip built-inakura-terraces: 507 s
  2/2 film window sisters-gion-1936: 289 s
  total: 796 s
Outputs: benchmarks/results/separation-mini/20261214T193511Z/built-clip.txt, benchmarks/results/separation-mini/20261214T193511Z/stem-window.md
exit 0
