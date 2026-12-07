===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T16:26:07+01:00
presets: fast
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: 0.40.21

Preset                      ASR model  Translation model  Beams  Batch
fast    openai/whisper-large-v3-turbo         qwen3.5:9b      1      8

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
fast    0.333  51.9             36.4                     40.8               78.2                 3.55                         5.22

CER / chrF per clip
Clip                                    fast
dbz-goku-vs-vegeta               0.351 / n/a
humanity-balloons-1937          0.476 / 40.8
mr-thank-you-1936               0.279 / 41.5
priest-of-darkness-fight-1936   1.129* / n/a
sisters-gion-1936               0.278 / 48.1
sisters-gion-quiet-1936        0.898* / 40.2
TOTAL                           0.333 / 51.9
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

fast: minutes per 24-min episode 2.0 (derived: 24 min / measured total realtime factor 12.1)

preset: fast
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half  fb  req
dbz-goku-vs-vegeta              0.351   n/a             0.69/4.70           0.52/1.70          9    12.6      2     0   0    2
humanity-balloons-1937          0.476  40.8             0.64/2.90           0.49/2.50          0    14.8      3     0   0    3
mr-thank-you-1936               0.279  41.5             0.38/1.93           0.55/3.47          2    12.1      2     0   0    2
priest-of-darkness-fight-1936  1.129*   n/a             1.89/3.40           0.78/1.40          7    10.1      1     0   0    1
sisters-gion-1936               0.278  48.1             0.68/4.87           0.67/4.79          0    15.4      4     0   0    4
sisters-gion-quiet-1936        0.898*  40.2             0.52/1.35           0.67/2.41          0    13.3      3     0   0    3
TOTAL                           0.333  51.9             0.65/4.87           0.60/4.79         18    78.2     15     0   0   15

unmatched cues by cause
clip                           no VAD span  span, empty text  text, unmatched
dbz-goku-vs-vegeta                       9                 0                0
humanity-balloons-1937                   0                 0                0
mr-thank-you-1936                        0                 0                2
priest-of-darkness-fight-1936            7                 0                0
sisters-gion-1936                        0                 0                0
sisters-gion-quiet-1936                  0                 0                0
TOTAL                                   16                 0                2

ASR filter: segments dropped and shortened
clip                           dropped  shortened
dbz-goku-vs-vegeta                   0          0
humanity-balloons-1937               2          1
mr-thank-you-1936                    3          1
priest-of-darkness-fight-1936        0          1
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                                5          3

ASR guards of the batched ctranslate2 path: spans dropped as silence and decoded again
clip                           silence_dropped  redecoded
dbz-goku-vs-vegeta                           0          0
humanity-balloons-1937                       0          0
mr-thank-you-1936                            0          0
priest-of-darkness-fight-1936                0          0
sisters-gion-1936                            0          0
sisters-gion-quiet-1936                      0          0
TOTAL                                        0          0

ASR counts: VAD windows fed to Whisper; windows decoded, generate attempts and windows retried at temperature > 0 (transformers only, n/a with ctranslate2)
clip                           vad_windows  vad_window_seconds  windows_decoded  generate_attempts  fallback_windows
dbz-goku-vs-vegeta                      10                40.8               10                  2                 0
humanity-balloons-1937                  11                94.2               11                  4                 4
mr-thank-you-1936                       13                61.7               13                 12                 2
priest-of-darkness-fight-1936            8                16.2                8                  6                 3
sisters-gion-1936                       10               124.6               10                  2                 0
sisters-gion-quiet-1936                 12                63.5               12                  8                 2
TOTAL                                   64               401.0               64                 34                11

clip                                    step  time s  peak RSS MiB  VRAM GiB  
dbz-goku-vs-vegeta             extract_audio     0.2           n/a       n/a  
dbz-goku-vs-vegeta                transcribe     7.7          3255      3.00  
dbz-goku-vs-vegeta                 translate     4.7           n/a      5.22  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe     6.2          4734      3.49  
humanity-balloons-1937             translate     8.4           n/a      5.22  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe     6.4          5751      3.07  
mr-thank-you-1936                  translate     5.5           n/a      5.22  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe     6.6          5753      3.55  
priest-of-darkness-fight-1936      translate     3.3           n/a      5.22  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe     3.7          5753      3.15  
sisters-gion-1936                  translate    11.5           n/a      5.22  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe     5.8          5753      3.08  
sisters-gion-quiet-1936            translate     7.3           n/a      5.22  
TOTAL                          extract_audio     1.0           n/a       n/a  
TOTAL                             transcribe    36.4          5753      3.55  
TOTAL                              translate    40.8           n/a      5.22  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
dbz-goku-vs-vegeta                     4.7     1.5         385       0.3         197       2.9          68.6
humanity-balloons-1937                 8.4     1.7         728       0.5         460       6.2          73.9
mr-thank-you-1936                      5.5     1.5         420       0.3         257       3.6          71.1
priest-of-darkness-fight-1936          3.3     1.5         193       0.2         101       1.6          64.0
sisters-gion-1936                     11.5     1.5        1125       0.6         700       9.3          75.2
sisters-gion-quiet-1936                7.3     1.5         667       0.4         383       5.3          72.8
TOTAL                                 40.8     9.4        3518       2.3        2098      28.9          72.7

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                           audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
dbz-goku-vs-vegeta               195.3         3.1           3.6           54.2          41.1      15.5
humanity-balloons-1937           150.0         0.8           4.6           32.7          17.8      10.1
mr-thank-you-1936                150.0         0.8           4.9           30.7          27.4      12.4
priest-of-darkness-fight-1936    150.0         0.8           5.1           29.7          45.3      14.8
sisters-gion-1936                150.0         0.8           2.1           71.8          13.0       9.8
sisters-gion-quiet-1936          150.0         0.8           4.3           34.9          20.6      11.3
TOTAL                            945.4         7.1          24.5           38.6          23.2      12.1

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   0.750      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.786      22       0.227

Results: benchmarks/results/founder-measure/20261207T143321Z/swap-fast-9b.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/swap-fast-9b-fast/

result JSON (one line per preset):
{"timestamp":"2026-12-07T15:24:47+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"fast","asr_model":"openai/whisper-large-v3-turbo","asr_num_beams":1,"asr_batch_size":8,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:26:07+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"0.40.21"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3514,"chrf":null,"timing":{"mean_start":0.693333333333333,"max_start":4.7,"mean_end":0.5173333333333328,"max_end":1.7000000000000028,"matched":15,"unmatched":9},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":40.8,"windows_decoded":10,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":8,"asr_load_seconds":3.09,"asr_decode_seconds":3.605,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.533,"prompt_tokens":385,"prompt_seconds":0.311,"output_tokens":197,"output_seconds":2.872,"output_tokens_per_second":68.588},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":6,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":0.75,"speech_false_drop_rate":0.1875}},"seconds":12.614,"audio_seconds":195.303,"realtime":{"transcribe":54.176,"translate":41.141,"total":15.484},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.175,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.691,"vram_bytes":3225419776,"vram_gib":3.004,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2283386880,"vram_reserved_bytes":2646605824,"vram_device_used_bytes":3225419776,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":3255.3},"translate":{"seconds":4.747,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.4763,"chrf":40.8,"timing":{"mean_start":0.6396296296296293,"max_start":2.9000000000000057,"mean_end":0.4903703703703703,"max_end":2.5,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":2,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":11,"vad_window_seconds":94.2,"windows_decoded":11,"generate_attempts":4,"fallback_windows":4},"asr_batch_size_used":8,"asr_load_seconds":0.803,"asr_decode_seconds":4.584,"translate":{"batches":3,"half_retries":0,"line_fallbacks":0,"requests":3},"translate_timing":{"load_seconds":1.719,"prompt_tokens":728,"prompt_seconds":0.452,"output_tokens":460,"output_seconds":6.226,"output_tokens_per_second":73.886},"vocalization":null,"seconds":14.789,"audio_seconds":150.001,"realtime":{"transcribe":32.722,"translate":17.761,"total":10.143},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.17,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":6.173,"vram_bytes":3751804928,"vram_gib":3.494,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2856208384,"vram_reserved_bytes":3149922304,"vram_device_used_bytes":3751804928,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":4733.9},"translate":{"seconds":8.445,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2794,"chrf":41.55,"timing":{"mean_start":0.3759090909090906,"max_start":1.9299999999999997,"mean_end":0.5459090909090902,"max_end":3.470000000000013,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":3,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":13,"vad_window_seconds":61.7,"windows_decoded":13,"generate_attempts":12,"fallback_windows":2},"asr_batch_size_used":8,"asr_load_seconds":0.796,"asr_decode_seconds":4.891,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.535,"prompt_tokens":420,"prompt_seconds":0.296,"output_tokens":257,"output_seconds":3.613,"output_tokens_per_second":71.13},"vocalization":null,"seconds":12.101,"audio_seconds":150.016,"realtime":{"transcribe":30.669,"translate":27.397,"total":12.397},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.179,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":6.447,"vram_bytes":3292528640,"vram_gib":3.066,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2283386880,"vram_reserved_bytes":2646605824,"vram_device_used_bytes":3292528640,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5750.7},"translate":{"seconds":5.476,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.129,"chrf":null,"timing":{"mean_start":1.8920000000000017,"max_start":3.4000000000000057,"mean_end":0.780000000000004,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":8,"vad_window_seconds":16.2,"windows_decoded":8,"generate_attempts":6,"fallback_windows":3},"asr_batch_size_used":8,"asr_load_seconds":0.809,"asr_decode_seconds":5.051,"translate":{"batches":1,"half_retries":0,"line_fallbacks":0,"requests":1},"translate_timing":{"load_seconds":1.524,"prompt_tokens":193,"prompt_seconds":0.171,"output_tokens":101,"output_seconds":1.578,"output_tokens_per_second":64.009},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":10.103,"audio_seconds":150.001,"realtime":{"transcribe":29.698,"translate":45.286,"total":14.847},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.167,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":6.624,"vram_bytes":3810525184,"vram_gib":3.549,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2856208384,"vram_reserved_bytes":3164602368,"vram_device_used_bytes":3810525184,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5752.7},"translate":{"seconds":3.312,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2777,"chrf":48.08,"timing":{"mean_start":0.6801754385964919,"max_start":4.87,"mean_end":0.6654385964912276,"max_end":4.790000000000006,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":124.6,"windows_decoded":10,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":8,"asr_load_seconds":0.789,"asr_decode_seconds":2.091,"translate":{"batches":4,"half_retries":0,"line_fallbacks":0,"requests":4},"translate_timing":{"load_seconds":1.543,"prompt_tokens":1125,"prompt_seconds":0.614,"output_tokens":700,"output_seconds":9.31,"output_tokens_per_second":75.192},"vocalization":null,"seconds":15.378,"audio_seconds":150.016,"realtime":{"transcribe":71.759,"translate":13.005,"total":9.755},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.167,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":3.676,"vram_bytes":3376414720,"vram_gib":3.145,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2431224832,"vram_reserved_bytes":2730491904,"vram_device_used_bytes":3376414720,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5752.7},"translate":{"seconds":11.536,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8983,"chrf":40.21,"timing":{"mean_start":0.5172222222222227,"max_start":1.3500000000000085,"mean_end":0.66944444444444,"max_end":2.4099999999999966,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":63.5,"windows_decoded":12,"generate_attempts":8,"fallback_windows":2},"asr_batch_size_used":8,"asr_load_seconds":0.784,"asr_decode_seconds":4.298,"translate":{"batches":3,"half_retries":0,"line_fallbacks":0,"requests":3},"translate_timing":{"load_seconds":1.524,"prompt_tokens":667,"prompt_seconds":0.423,"output_tokens":383,"output_seconds":5.264,"output_tokens_per_second":72.761},"vocalization":null,"seconds":13.264,"audio_seconds":150.016,"realtime":{"transcribe":34.907,"translate":20.647,"total":11.31},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.164,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":5.835,"vram_bytes":3309305856,"vram_gib":3.082,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2346034688,"vram_reserved_bytes":2646605824,"vram_device_used_bytes":3309305856,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5752.7},"translate":{"seconds":7.266,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false}},"total":{"cer":0.3329,"chrf":51.94,"timing":{"mean_start":0.6491666666666669,"max_start":4.87,"mean_end":0.603402777777777,"max_end":4.790000000000006,"matched":144,"unmatched":18},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":5,"shortened":3},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":64,"vad_window_seconds":401.0,"windows_decoded":64,"generate_attempts":34,"fallback_windows":11},"asr_batch_size_used":8,"asr_load_seconds":7.072,"asr_decode_seconds":24.519,"translate":{"batches":15,"half_retries":0,"line_fallbacks":0,"requests":15},"translate_timing":{"load_seconds":9.377,"prompt_tokens":3518,"prompt_seconds":2.266,"output_tokens":2098,"output_seconds":28.862,"output_tokens_per_second":72.69},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":11,"vocalizations_without_text":11,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.7857,"speech_false_drop_rate":0.2273}},"seconds":78.248,"audio_seconds":945.353,"realtime":{"transcribe":38.555,"translate":23.181,"total":12.081},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.021,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":36.445,"vram_bytes":3810525184,"vram_gib":3.549,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2856208384,"vram_reserved_bytes":3164602368,"vram_device_used_bytes":3810525184,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5752.7},"translate":{"seconds":40.782,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
