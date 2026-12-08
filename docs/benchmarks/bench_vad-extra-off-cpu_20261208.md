===== PEWPEW BENCH REPORT =====
status: ok
commit: ff2cc68
date: 2026-12-08T05:22:10+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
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
best    0.343   n/a           4661.0                      n/a             4661.9                  n/a                          n/a

CER / chrF per clip
Clip                                   best
humanity-balloons-1937          0.550 / n/a
mr-thank-you-1936               0.219 / n/a
priest-of-darkness-fight-1936  1.403* / n/a
sisters-gion-1936               0.293 / n/a
sisters-gion-quiet-1936        0.869* / n/a
TOTAL                           0.343 / n/a
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 149.1 (derived: 24 min / measured total realtime factor 0.2, ASR only)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
humanity-balloons-1937          0.550   n/a             0.95/8.40           1.00/7.70          0  1998.8    n/a   n/a  n/a  n/a
mr-thank-you-1936               0.219   n/a             0.69/5.85           0.95/5.15          2   859.6    n/a   n/a  n/a  n/a
priest-of-darkness-fight-1936  1.403*   n/a             2.22/4.40           0.80/1.40          7   445.8    n/a   n/a  n/a  n/a
sisters-gion-1936               0.293   n/a             0.60/4.87           0.61/4.59          0   641.3    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.869*   n/a             0.57/1.99           0.38/1.64          0   716.4    n/a   n/a  n/a  n/a
TOTAL                           0.343   n/a             0.75/8.40           0.72/7.70          9  4661.9    n/a   n/a  n/a  n/a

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
humanity-balloons-1937                  11                94.2               11                  8                 1
mr-thank-you-1936                       13                61.7               13                  5                 1
priest-of-darkness-fight-1936            8                16.2                8                  2                 0
sisters-gion-1936                       10               124.6               10                  3                 0
sisters-gion-quiet-1936                 12                63.5               12                  3                 0
TOTAL                                   54               360.2               54                 21                 2

clip                                    step  time s  peak RSS MiB  VRAM GiB  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe  1998.6         12521       n/a  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe   859.4         14373       n/a  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe   445.6         14373       n/a  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe   641.2         14373       n/a  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe   716.2         14373       n/a  
TOTAL                          extract_audio     0.9           n/a       n/a  
TOTAL                             transcribe  4661.0         14373       n/a  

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
humanity-balloons-1937           150.0         5.5        1992.0            0.1           n/a       0.1
mr-thank-you-1936                150.0         1.1         857.4            0.2           n/a       0.2
priest-of-darkness-fight-1936    150.0         0.8         444.0            0.3           n/a       0.3
sisters-gion-1936                150.0         0.8         639.5            0.2           n/a       0.2
sisters-gion-quiet-1936          150.0         0.8         714.6            0.2           n/a       0.2
TOTAL                            750.0         9.0        4647.5            0.2           n/a       0.2

clip                              source  vocalizations  recall  speech  false-drop
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference              6   0.667       6       0.000
TOTAL                                asr              6   0.833       6       0.333

skipped dbz-goku-vs-vegeta: not fetched (<media>/dbz-goku-vs-vegeta/clip.mkv missing); run pewpew-syncro-fetch-clips

Results: benchmarks/results/vad-extra-off-cpu.json
Subtitles: benchmarks/results/vad-extra-off-cpu-best/

result JSON (one line per preset):
{"timestamp":"2026-12-08T03:04:26+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"vad_rescue_threshold":null,"vad_extra":null,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"separation_model":"bandit-plus","asr_device":"cpu","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+cu132","torch_hip":null,"torch_cuda":"13.2","gpu":null,"ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"ff2cc68","date":"2026-12-08T05:22:10+01:00","gpu":"unknown","vram_total":"unknown","torch":"2.15.0+cu132","torch_hip":"none","torch_cuda":"13.2","rocm":"10.2.0","env":"CUDA_VISIBLE_DEVICES=","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"humanity-balloons-1937":{"cer":0.5503,"chrf":null,"timing":{"mean_start":0.9537037037037032,"max_start":8.399999999999999,"mean_end":0.9962962962962953,"max_end":7.700000000000003,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":11,"vad_window_seconds":94.2,"windows_decoded":11,"generate_attempts":8,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":5.454,"asr_decode_seconds":1991.98,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":1998.784,"audio_seconds":150.001,"realtime":{"transcribe":0.075,"translate":null,"total":0.075},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.163,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":1998.621,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12521.4}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2186,"chrf":null,"timing":{"mean_start":0.6936363636363634,"max_start":5.850000000000001,"mean_end":0.9509090909090916,"max_end":5.150000000000006,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":2,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":13,"vad_window_seconds":61.7,"windows_decoded":13,"generate_attempts":5,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.148,"asr_decode_seconds":857.372,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":859.566,"audio_seconds":150.016,"realtime":{"transcribe":0.175,"translate":null,"total":0.175},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.193,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":859.374,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":14373.4}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.4032,"chrf":null,"timing":{"mean_start":2.22,"max_start":4.400000000000006,"mean_end":0.8000000000000028,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":8,"vad_window_seconds":16.2,"windows_decoded":8,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":0.808,"asr_decode_seconds":444.016,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":445.804,"audio_seconds":150.001,"realtime":{"transcribe":0.338,"translate":null,"total":0.336},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.166,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":445.639,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":14373.4}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2935,"chrf":null,"timing":{"mean_start":0.5970175438596497,"max_start":4.87,"mean_end":0.6064912280701752,"max_end":4.590000000000003,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":124.6,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":0.806,"asr_decode_seconds":639.54,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":641.346,"audio_seconds":150.016,"realtime":{"transcribe":0.235,"translate":null,"total":0.234},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.175,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":641.171,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":14373.4}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8686,"chrf":null,"timing":{"mean_start":0.5683333333333339,"max_start":1.9899999999999949,"mean_end":0.3805555555555544,"max_end":1.6399999999999864,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":63.5,"windows_decoded":12,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":0.814,"asr_decode_seconds":714.558,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":716.359,"audio_seconds":150.016,"realtime":{"transcribe":0.21,"translate":null,"total":0.209},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.177,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":716.182,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":14373.4}},"cer_comparable":false}},"total":{"cer":0.343,"chrf":null,"timing":{"mean_start":0.7470542635658917,"max_start":8.399999999999999,"mean_end":0.7227906976744184,"max_end":7.700000000000003,"matched":129,"unmatched":9},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":2,"shortened":2},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":54,"vad_window_seconds":360.2,"windows_decoded":54,"generate_attempts":21,"fallback_windows":2},"asr_batch_size_used":4,"asr_load_seconds":9.032,"asr_decode_seconds":4647.466,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":4661.86,"audio_seconds":750.05,"realtime":{"transcribe":0.161,"translate":null,"total":0.161},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.874,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":4660.986,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":14373.4}}},"skipped":{"dbz-goku-vs-vegeta":"not fetched (<media>/dbz-goku-vs-vegeta/clip.mkv missing); run pewpew-syncro-fetch-clips"},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
