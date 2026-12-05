===== PEWPEW BENCH REPORT =====
status: ok
mode: VAD only (CPU, no ASR, no translation)
commit: 9ec64c4
date: 2026-12-05T20:48:59+01:00
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.3-1-cachyos

clip                           threshold  pad ms  min speech ms  gap s  cues  cues without span  spans  span s
priest-of-darkness-fight-1936        0.5      30            250      1    12                  9      2     5.1
TOTAL                                0.5      30            250      1    12                  9      2     5.1

annotated lines without a span
clip                           threshold  pad ms  min speech ms  gap s  speech  no span  false-drop  vocalizations  no span  drop ratio
priest-of-darkness-fight-1936        0.5      30            250      1       6        3       0.500              6        6       1.000
TOTAL                                0.5      30            250      1       6        3       0.500              6        6       1.000

Results: benchmarks/results/vad-stem-norm/vad-stem-normalised.json

result JSON (one line):
{"timestamp":"2026-12-05T19:48:56+00:00","mode":"vad_only","system":{"commit":"9ec64c4","date":"2026-12-05T20:48:59+01:00","gpu":"unknown","vram_total":"unknown","torch":"2.11.0+cpu","torch_hip":"none","torch_cuda":"none","rocm":"10.1.0","env":"CUDA_VISIBLE_DEVICES=","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.3-1-cachyos","ollama":"unknown"},"clips":{"priest-of-darkness-fight-1936":[{"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"cues":12,"cues_without_span":9,"spans":2,"span_seconds":5.1,"annotation":{"speech":6,"speech_without_span":3,"speech_false_drop_ratio":0.5,"vocalizations":6,"vocalizations_without_span":6,"vocalization_drop_ratio":1.0}}]},"total":[{"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"cues":12,"cues_without_span":9,"spans":2,"span_seconds":5.1,"annotation":{"speech":6,"speech_without_span":3,"speech_false_drop_ratio":0.5,"vocalizations":6,"vocalizations_without_span":6,"vocalization_drop_ratio":1.0}}],"skipped":{},"failed":{}}
===== END REPORT =====
