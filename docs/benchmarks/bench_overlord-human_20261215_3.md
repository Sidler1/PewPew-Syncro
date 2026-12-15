Subtitle offset per clip (python -m pewpew_syncro.benchmarks.overlord_prepare; the offset is in benchmarks/clips/overlord-ranges.json):
overlord-dialogue: applied offset +0.00 s, best +0.58 s, overlap at applied 82%, at best 84%: WARNING shift beyond 0.3 s, not applied; rerun with --offset overlord-dialogue 0.58; offset left unset
overlord-fight: applied offset +0.36 s, best +0.16 s, overlap at applied 85%, at best 86%: ok (within 0.3 s); offset +0.36 s written to overlord-ranges.json
overlord-quiet: applied offset +0.00 s, best -1.34 s, overlap at applied 84%, at best 86%: WEAK estimate (low or flat overlap, the VAD is less reliable here), not applied; check by ear; offset +0.00 s written to overlord-ranges.json
overlord-music: applied offset +0.00 s, best -1.20 s, overlap at applied 58%, at best 58%: WEAK estimate (low or flat overlap, the VAD is less reliable here), not applied; check by ear; offset +0.00 s written to overlord-ranges.json

===== PEWPEW BENCH REPORT =====
status: ok
commit: a6db2b2-dirty
modified: benchmarks/clips/overlord-ranges.json
date: 2026-12-15T13:05:32+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.8-1-cachyos
Ollama: 0.40.21

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3         qwen3.5:9b      1      4

preset: best

human reference clips (CER against the human Japanese subtitles, chrF against the human German subtitles); own totals, not part of the TOTAL above or of the baseline comparison
note: chrF against the human German translation is not comparable with the machine-reference baseline (freer translation, different segmentation)
clip            scene    CER  chrF  time s
overlord-fight  fight  0.764  33.6    10.0
overlord-music  music  0.986   1.6     5.1
overlord-quiet  quiet  0.520  23.3     5.8
HUMAN TOTAL            0.891  17.0    21.0

skipped overlord-dialogue: range of overlord-dialogue not set up in benchmarks/clips/overlord-ranges.json: offset not set

Results: benchmarks/results/founder-measure/20261215T120458Z/overlord-human.json
Subtitles: benchmarks/results/founder-measure/20261215T120458Z/overlord-human-best/

result JSON (one line per preset):
{"timestamp":"2026-12-15T12:05:09+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"vad_rescue_threshold":null,"vad_extra":null,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"separation_model":"bandit-plus","asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"a6db2b2-dirty","modified":"benchmarks/clips/overlord-ranges.json","date":"2026-12-15T13:05:32+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.8-1-cachyos","ollama":"0.40.21"},"clips":{},"total":null,"skipped":{"overlord-dialogue":"range of overlord-dialogue not set up in benchmarks/clips/overlord-ranges.json: offset not set"},"failed":{},"over_limit":false,"offload":false,"human_reference":{"reference":"human","note":"note: chrF against the human German translation is not comparable with the machine-reference baseline (freer translation, different segmentation)","clips":{"overlord-fight":{"scene":"fight","cer":0.7639,"chrf":33.59,"seconds":9.997,"over_limit":false,"offload":false},"overlord-music":{"scene":"music","cer":0.9864,"chrf":1.65,"seconds":5.14,"over_limit":false,"offload":false},"overlord-quiet":{"scene":"quiet","cer":0.5205,"chrf":23.33,"seconds":5.837,"over_limit":false,"offload":false}},"total":{"cer":0.891,"chrf":16.99,"seconds":20.974,"over_limit":false,"offload":false}}}
===== END REPORT =====
