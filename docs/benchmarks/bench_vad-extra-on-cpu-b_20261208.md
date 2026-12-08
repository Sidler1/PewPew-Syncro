===== PEWPEW BENCH REPORT =====
status: ok
commit: ff2cc68
date: 2026-12-08T08:37:45+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms, extra pass firered
mode: ASR only (no translation, no Ollama)
GPU: unknown, VRAM unknown
torch: 2.15.0+cu132 (HIP none, CUDA 13.2), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: CUDA_VISIBLE_DEVICES=
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: unknown

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3                n/a      1      4

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.414   n/a           3525.3                      n/a             3525.7                  n/a                          n/a

CER / chrF per clip
Clip                           best
humanity-balloons-1937  0.556 / n/a
mr-thank-you-1936       0.219 / n/a
TOTAL                   0.414 / n/a

best: minutes per 24-min episode 282.4 (derived: 24 min / measured total realtime factor 0.1, ASR only)

preset: best

clip                      CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
humanity-balloons-1937  0.556   n/a             0.95/8.40           1.00/7.70          0  2476.6    n/a   n/a  n/a  n/a
mr-thank-you-1936       0.219   n/a             0.69/5.85           0.95/5.15          2  1049.1    n/a   n/a  n/a  n/a
TOTAL                   0.414   n/a             0.84/8.40           0.98/7.70          2  3525.7    n/a   n/a  n/a  n/a

unmatched cues by cause
clip                    no VAD span  span, empty text  text, unmatched
humanity-balloons-1937            0                 0                0
mr-thank-you-1936                 0                 0                2
TOTAL                             0                 0                2

ASR filter: segments dropped and shortened
clip                    dropped  shortened
humanity-balloons-1937        0          1
mr-thank-you-1936             2          0
TOTAL                         2          1

ASR guards of the batched ctranslate2 path: spans dropped as silence and decoded again
clip                    silence_dropped  redecoded
humanity-balloons-1937                0          0
mr-thank-you-1936                     0          0
TOTAL                                 0          0

ASR counts: VAD windows fed to Whisper; windows decoded, generate attempts and windows retried at temperature > 0 (transformers only, n/a with ctranslate2)
clip                    vad_windows  vad_window_seconds  windows_decoded  generate_attempts  fallback_windows
humanity-balloons-1937           11                94.2               11                  8                 1
mr-thank-you-1936                13                61.7               13                  5                 1
TOTAL                            24               155.9               24                 13                 2

Extra speech pass: spans found, extra windows decoded and segments kept
clip                    extra_found  extra_spans  extra_segments
humanity-balloons-1937           43            4               1
mr-thank-you-1936                34            2               0
TOTAL                            77            6               1

clip                             step  time s  peak RSS MiB  VRAM GiB  
humanity-balloons-1937  extract_audio     0.2           n/a       n/a  
humanity-balloons-1937     transcribe  2476.4         12142       n/a  
mr-thank-you-1936       extract_audio     0.2           n/a       n/a  
mr-thank-you-1936          transcribe  1048.9         12491       n/a  
TOTAL                   extract_audio     0.4           n/a       n/a  
TOTAL                      transcribe  3525.3         12491       n/a  

Ollama timings of translation, summed over its chat requests
clip                    translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
humanity-balloons-1937          n/a     n/a         n/a       n/a         n/a       n/a           n/a
mr-thank-you-1936               n/a     n/a         n/a       n/a         n/a       n/a           n/a
TOTAL                           n/a     n/a         n/a       n/a         n/a       n/a           n/a

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                    audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
humanity-balloons-1937    150.0         6.4        2467.7            0.1           n/a       0.1
mr-thank-you-1936         150.0         1.3        1045.9            0.1           n/a       0.1
TOTAL                     300.0         7.7        3513.6            0.1           n/a       0.1

Results: benchmarks/results/vad-extra-on-cpu-b.json
Subtitles: benchmarks/results/vad-extra-on-cpu-b-best/

result JSON (one line per preset):
{"timestamp":"2026-12-08T06:38:57+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"vad_rescue_threshold":null,"vad_extra":"firered","ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"separation_model":"bandit-plus","asr_device":"cpu","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+cu132","torch_hip":null,"torch_cuda":"13.2","gpu":null,"ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"ff2cc68","date":"2026-12-08T08:37:45+01:00","gpu":"unknown","vram_total":"unknown","torch":"2.15.0+cu132","torch_hip":"none","torch_cuda":"13.2","rocm":"10.2.0","env":"CUDA_VISIBLE_DEVICES=","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"humanity-balloons-1937":{"cer":0.5562,"chrf":null,"timing":{"mean_start":0.9537037037037032,"max_start":8.399999999999999,"mean_end":0.9962962962962953,"max_end":7.700000000000003,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":43,"extra_spans":4,"extra_segments":1},"asr_counts":{"vad_windows":11,"vad_window_seconds":94.2,"windows_decoded":11,"generate_attempts":8,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":6.357,"asr_decode_seconds":2467.699,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":2476.617,"audio_seconds":150.001,"realtime":{"transcribe":0.061,"translate":null,"total":0.061},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.193,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":2476.424,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12141.7}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2186,"chrf":null,"timing":{"mean_start":0.6936363636363634,"max_start":5.850000000000001,"mean_end":0.9509090909090916,"max_end":5.150000000000006,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":2,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":34,"extra_spans":2,"extra_segments":0},"asr_counts":{"vad_windows":13,"vad_window_seconds":61.7,"windows_decoded":13,"generate_attempts":5,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.294,"asr_decode_seconds":1045.885,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":1049.119,"audio_seconds":150.016,"realtime":{"transcribe":0.143,"translate":null,"total":0.143},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.195,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":1048.925,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12490.9}},"cer_comparable":true}},"total":{"cer":0.4137,"chrf":null,"timing":{"mean_start":0.8369387755102036,"max_start":8.399999999999999,"mean_end":0.9759183673469386,"max_end":7.700000000000003,"matched":49,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":2,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":77,"extra_spans":6,"extra_segments":1},"asr_counts":{"vad_windows":24,"vad_window_seconds":155.9,"windows_decoded":24,"generate_attempts":13,"fallback_windows":2},"asr_batch_size_used":4,"asr_load_seconds":7.65,"asr_decode_seconds":3513.584,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":3525.736,"audio_seconds":300.017,"realtime":{"transcribe":0.085,"translate":null,"total":0.085},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.388,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":3525.348,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12490.9}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
