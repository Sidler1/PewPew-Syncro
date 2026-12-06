===== PEWPEW BENCH REPORT =====
status: ok
mode: VAD only (CPU, no ASR, no translation)
episode: Arifureta S01-E1 EngSub - Prox.de.mkv (no references: cues n/a)
commit: 186dbd6
date: 2026-12-06T13:47:07+01:00
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.3-1-cachyos

clip                               threshold  pad ms  min speech ms  gap s  cues  cues without span  spans  span s  audio s
Arifureta S01-E1 EngSub - Prox.de        0.5      30            250      0   n/a                n/a    335   457.2   1422.1
Arifureta S01-E1 EngSub - Prox.de        0.5      30            250      1   n/a                n/a    136   556.5   1422.1
Arifureta S01-E1 EngSub - Prox.de        0.5      30            250      3   n/a                n/a     68   686.1   1422.1
Arifureta S01-E1 EngSub - Prox.de        0.5      30            250     30   n/a                n/a     40   968.1   1422.1
TOTAL                                    0.5      30            250      0   n/a                n/a    335   457.2   1422.1
TOTAL                                    0.5      30            250      1   n/a                n/a    136   556.5   1422.1
TOTAL                                    0.5      30            250      3   n/a                n/a     68   686.1   1422.1
TOTAL                                    0.5      30            250     30   n/a                n/a     40   968.1   1422.1

Results: benchmarks/results/vad-episode.json

result JSON (one line):
{"timestamp":"2026-12-06T12:46:34+00:00","mode":"vad_only","episode":"Arifureta S01-E1 EngSub - Prox.de.mkv","system":{"commit":"186dbd6","date":"2026-12-06T13:47:07+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.1.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.3-1-cachyos","ollama":"unknown"},"clips":{"Arifureta S01-E1 EngSub - Prox.de":[{"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":0.0,"cues":null,"cues_without_span":null,"spans":335,"span_seconds":457.2,"audio_seconds":1422.144,"annotation":null},{"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"cues":null,"cues_without_span":null,"spans":136,"span_seconds":556.5,"audio_seconds":1422.144,"annotation":null},{"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":3.0,"cues":null,"cues_without_span":null,"spans":68,"span_seconds":686.1,"audio_seconds":1422.144,"annotation":null},{"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":30.0,"cues":null,"cues_without_span":null,"spans":40,"span_seconds":968.1,"audio_seconds":1422.144,"annotation":null}]},"total":[{"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":0.0,"cues":null,"cues_without_span":null,"spans":335,"span_seconds":457.2,"audio_seconds":1422.144,"annotation":null},{"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"cues":null,"cues_without_span":null,"spans":136,"span_seconds":556.5,"audio_seconds":1422.144,"annotation":null},{"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":3.0,"cues":null,"cues_without_span":null,"spans":68,"span_seconds":686.1,"audio_seconds":1422.144,"annotation":null},{"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":30.0,"cues":null,"cues_without_span":null,"spans":40,"span_seconds":968.1,"audio_seconds":1422.144,"annotation":null}],"skipped":{},"failed":{}}
===== END REPORT =====
