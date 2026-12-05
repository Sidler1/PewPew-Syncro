===== PEWPEW BENCH REPORT =====
status: ok
commit: a311235
date: 2026-12-06T00:14:39+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
mode: ASR only (no translation, no Ollama)
GPU: unknown, VRAM unknown
torch: 2.15.0+cu132 (HIP none, CUDA 13.2), system ROCm 10.1.0 (/opt/rocm, not the torch HIP)
env: CUDA_VISIBLE_DEVICES=
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.3-1-cachyos
Ollama: unknown

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3                n/a      1      4

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.352   n/a           4374.6                      n/a             4375.3                  n/a                          n/a

CER / chrF per clip
Clip                                   best
humanity-balloons-1937          0.586 / n/a
mr-thank-you-1936               0.219 / n/a
priest-of-darkness-fight-1936  1.403* / n/a
sisters-gion-1936               0.293 / n/a
sisters-gion-quiet-1936        0.869* / n/a
TOTAL                           0.352 / n/a
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 140.4 (derived: 24 min / measured total realtime factor 0.2, ASR only)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
humanity-balloons-1937          0.586   n/a             0.94/8.40           0.96/7.70          0  1568.6    n/a   n/a  n/a  n/a
mr-thank-you-1936               0.219   n/a             0.69/5.85           0.95/5.15          2   886.6    n/a   n/a  n/a  n/a
priest-of-darkness-fight-1936  1.403*   n/a             2.22/4.40           0.80/1.40          7   474.6    n/a   n/a  n/a  n/a
sisters-gion-1936               0.293   n/a             0.60/4.87           0.61/4.59          0   679.2    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.869*   n/a             0.57/1.99           0.38/1.64          0   766.2    n/a   n/a  n/a  n/a
TOTAL                           0.352   n/a             0.74/8.40           0.72/7.70          9  4375.3    n/a   n/a  n/a  n/a

unmatched cues by cause
clip                           no VAD span  span, empty text  text, unmatched
humanity-balloons-1937                   0                 0                0
mr-thank-you-1936                        0                 0                2
priest-of-darkness-fight-1936            7                 0                0
sisters-gion-1936                        0                 0                0
sisters-gion-quiet-1936                  0                 0                0
TOTAL                                    7                 0                2

ASR filter: segments dropped and shortened
clip                           dropped  shortened
humanity-balloons-1937               0          1
mr-thank-you-1936                    2          0
priest-of-darkness-fight-1936        0          1
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                                2          2

ASR guards of the batched ctranslate2 path: spans dropped as silence and decoded again
clip                           silence_dropped  redecoded
humanity-balloons-1937                       0          0
mr-thank-you-1936                            0          0
priest-of-darkness-fight-1936                0          0
sisters-gion-1936                            0          0
sisters-gion-quiet-1936                      0          0
TOTAL                                        0          0

ASR counts: VAD windows fed to Whisper; windows decoded, generate attempts and windows retried at temperature > 0 (transformers only, n/a with ctranslate2)
clip                           vad_windows  vad_window_seconds  windows_decoded  generate_attempts  fallback_windows
humanity-balloons-1937                  11                94.2               11                  7                 1
mr-thank-you-1936                       13                61.7               13                  5                 1
priest-of-darkness-fight-1936            8                16.2                8                  2                 0
sisters-gion-1936                       10               124.6               10                  3                 0
sisters-gion-quiet-1936                 12                63.5               12                  3                 0
TOTAL                                   54               360.2               54                 20                 2

clip                                    step  time s  peak RSS MiB  VRAM GiB  
humanity-balloons-1937         extract_audio     0.1           n/a       n/a  
humanity-balloons-1937            transcribe  1568.5         12540       n/a  
mr-thank-you-1936              extract_audio     0.1           n/a       n/a  
mr-thank-you-1936                 transcribe   886.5         12772       n/a  
priest-of-darkness-fight-1936  extract_audio     0.1           n/a       n/a  
priest-of-darkness-fight-1936     transcribe   474.5         12772       n/a  
sisters-gion-1936              extract_audio     0.1           n/a       n/a  
sisters-gion-1936                 transcribe   679.1         12772       n/a  
sisters-gion-quiet-1936        extract_audio     0.1           n/a       n/a  
sisters-gion-quiet-1936           transcribe   766.1         12772       n/a  
TOTAL                          extract_audio     0.7           n/a       n/a  
TOTAL                             transcribe  4374.6         12772       n/a  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
humanity-balloons-1937                 n/a     n/a         n/a       n/a         n/a       n/a           n/a
mr-thank-you-1936                      n/a     n/a         n/a       n/a         n/a       n/a           n/a
priest-of-darkness-fight-1936          n/a     n/a         n/a       n/a         n/a       n/a           n/a
sisters-gion-1936                      n/a     n/a         n/a       n/a         n/a       n/a           n/a
sisters-gion-quiet-1936                n/a     n/a         n/a       n/a         n/a       n/a           n/a
TOTAL                                  n/a     n/a         n/a       n/a         n/a       n/a           n/a

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                           audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
humanity-balloons-1937           150.0         6.5        1561.0            0.1           n/a       0.1
mr-thank-you-1936                150.0         1.0         884.6            0.2           n/a       0.2
priest-of-darkness-fight-1936    150.0         1.1         472.5            0.3           n/a       0.3
sisters-gion-1936                150.0         0.9         677.4            0.2           n/a       0.2
sisters-gion-quiet-1936          150.0         0.9         764.2            0.2           n/a       0.2
TOTAL                            750.0        10.3        4359.7            0.2           n/a       0.2

clip                              source  vocalizations  recall  speech  false-drop
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference              6   0.667       6       0.000
TOTAL                                asr              6   0.833       6       0.333

skipped dbz-goku-vs-vegeta: not fetched (<cache>/pps/media/dbz-goku-vs-vegeta/clip.mkv missing); run pewpew-syncro-fetch-clips

Results: benchmarks/results/asr-cpu4/asr-cpu-best.json
Subtitles: benchmarks/results/asr-cpu4/asr-cpu-best-best/

result JSON (one line per preset):
{"timestamp":"2026-12-05T22:01:41+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"asr_device":"cpu","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+cu132","torch_hip":null,"torch_cuda":"13.2","gpu":null,"ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"a311235","date":"2026-12-06T00:14:39+01:00","gpu":"unknown","vram_total":"unknown","torch":"2.15.0+cu132","torch_hip":"none","torch_cuda":"13.2","rocm":"10.1.0","env":"CUDA_VISIBLE_DEVICES=","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.3-1-cachyos","ollama":"unknown"},"clips":{"humanity-balloons-1937":{"cer":0.5858,"chrf":null,"timing":{"mean_start":0.9396296296296293,"max_start":8.399999999999999,"mean_end":0.9614814814814816,"max_end":7.700000000000003,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":11,"vad_window_seconds":94.2,"windows_decoded":11,"generate_attempts":7,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":6.491,"asr_decode_seconds":1561.042,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":1568.584,"audio_seconds":150.001,"realtime":{"transcribe":0.096,"translate":null,"total":0.096},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.129,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":1568.456,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12539.6}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2186,"chrf":null,"timing":{"mean_start":0.6936363636363634,"max_start":5.850000000000001,"mean_end":0.9509090909090916,"max_end":5.150000000000006,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":2,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":13,"vad_window_seconds":61.7,"windows_decoded":13,"generate_attempts":5,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":0.954,"asr_decode_seconds":884.606,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":886.618,"audio_seconds":150.016,"realtime":{"transcribe":0.17,"translate":null,"total":0.169},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.139,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":886.479,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12771.8}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.4032,"chrf":null,"timing":{"mean_start":2.22,"max_start":4.400000000000006,"mean_end":0.8000000000000028,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":8,"vad_window_seconds":16.2,"windows_decoded":8,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.125,"asr_decode_seconds":472.465,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":474.636,"audio_seconds":150.001,"realtime":{"transcribe":0.317,"translate":null,"total":0.316},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.133,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":474.503,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12771.8}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2935,"chrf":null,"timing":{"mean_start":0.5970175438596497,"max_start":4.87,"mean_end":0.6064912280701752,"max_end":4.590000000000003,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":124.6,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":0.864,"asr_decode_seconds":677.386,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":679.239,"audio_seconds":150.016,"realtime":{"transcribe":0.221,"translate":null,"total":0.221},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.141,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":679.098,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12771.8}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8686,"chrf":null,"timing":{"mean_start":0.5683333333333339,"max_start":1.9899999999999949,"mean_end":0.3805555555555544,"max_end":1.6399999999999864,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":63.5,"windows_decoded":12,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":0.909,"asr_decode_seconds":764.218,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":766.201,"audio_seconds":150.016,"realtime":{"transcribe":0.196,"translate":null,"total":0.196},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.129,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":766.072,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12771.8}},"cer_comparable":false}},"total":{"cer":0.3523,"chrf":null,"timing":{"mean_start":0.7441085271317831,"max_start":8.399999999999999,"mean_end":0.7155038759689922,"max_end":7.700000000000003,"matched":129,"unmatched":9},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":2,"shortened":2},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":54,"vad_window_seconds":360.2,"windows_decoded":54,"generate_attempts":20,"fallback_windows":2},"asr_batch_size_used":4,"asr_load_seconds":10.343,"asr_decode_seconds":4359.718,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":4375.279,"audio_seconds":750.05,"realtime":{"transcribe":0.172,"translate":null,"total":0.171},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.671,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":4374.608,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12771.8}}},"skipped":{"dbz-goku-vs-vegeta":"not fetched (<cache>/pps/media/dbz-goku-vs-vegeta/clip.mkv missing); run pewpew-syncro-fetch-clips"},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
