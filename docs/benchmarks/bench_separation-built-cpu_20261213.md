===== PEWPEW BENCH REPORT =====
status: ok
mode: separation quality (BandIt Plus worker of the pipeline step; metrics with Silero VAD on the CPU)
separation: extra cpu, parts of 300 s with 5 s overlap, language ja
commit: 1b8da2e-dirty
modified: docs/benchmarks/open-measurements.md, scripts/founder-measure.sh
date: 2026-12-13T12:24:06+01:00
GPU: unknown, VRAM unknown
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos

clip                    audio s  cues  leakage  mix_speech  RMS in cues dB  loss out of cues dB  leak_floor  voice_dB  wall s  peak VRAM GiB  peak RSS GiB  SI-SDR voice dB  SI-SDR bg dB  speech in bg dB
built-inakura-terraces     60.0     8    0.000       0.904            -7.5                -39.5       0.000      -0.9   480.6            n/a          1.93             24.0          18.3            -47.1
TOTAL                      60.0     8    0.000       0.904            -7.5                -39.5       0.000      -0.9   480.6            n/a          1.93             24.0          18.3            -47.1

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

Results: benchmarks/results/built-clip-cpu/result.json

result JSON (one line):
{"timestamp":"2026-12-13T11:16:00+00:00","mode":"separation","settings":{"separation_extra":"cpu","language":"ja","part_seconds":300.0,"overlap_seconds":5.0,"excerpt_seconds":20.0},"system":{"commit":"1b8da2e-dirty","modified":"docs/benchmarks/open-measurements.md, scripts/founder-measure.sh","date":"2026-12-13T12:24:06+01:00","gpu":"unknown","vram_total":"unknown","torch":"2.15.0+cu132","torch_hip":"none","torch_cuda":"13.2","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"built-inakura-terraces":{"audio_seconds":60.0,"cues":8,"cue_seconds":39.4,"mix_speech_in_cues":0.9038071065989848,"voice_leakage":0.0,"rms_ratio_db":-7.461512385983321,"music_effects_loss_db":-39.530799860903194,"leakage_floor":0.0,"voice_rms_in_cues_db":-0.9022491760209592,"si_sdr_voice_db":23.99882234815553,"si_sdr_background_db":18.311918917253568,"speech_in_background_db":-47.14437175294676,"stems":{"background":{"rms_in_cues_db":-7.461512385983321,"leakage":0.0},"music":{"rms_in_cues_db":-9.999296838569471,"leakage":0.03299492385786802},"effects":{"rms_in_cues_db":-11.31178285438811,"leakage":0.0}},"wall_seconds":480.65,"extract_seconds":0.07,"model_seconds":480.48,"mix_seconds":0.09,"peak_vram_reserved_gib":null,"peak_vram_allocated_gib":null,"peak_rss_gib":1.93,"excerpt_start_s":1.8,"excerpts":{"mix":"excerpts/built-inakura-terraces.mix.wav","background":"excerpts/built-inakura-terraces.background.wav"}}},"total":{"clips":1,"audio_seconds":60.0,"cues":8,"mix_speech_in_cues":0.9038071065989848,"stems":{"background":{"rms_in_cues_db":-7.461512385983321,"leakage":0.0},"music":{"rms_in_cues_db":-9.999296838569471,"leakage":0.03299492385786802},"effects":{"rms_in_cues_db":-11.31178285438811,"leakage":0.0}},"voice_leakage":0.0,"rms_ratio_db":-7.461512385983321,"music_effects_loss_db":-39.530799860903194,"leakage_floor":0.0,"voice_rms_in_cues_db":-0.9022491760209592,"si_sdr_voice_db":23.99882234815553,"si_sdr_background_db":18.311918917253568,"speech_in_background_db":-47.14437175294676,"wall_seconds":480.65,"peak_vram_reserved_gib":null,"peak_vram_allocated_gib":null,"peak_rss_gib":1.93},"skipped":{},"failed":{}}
===== END REPORT =====
