===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T16:28:38+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: 0.40.21

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3         qwen3.5:9b      5      1

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.340  53.3            106.3                     40.6              148.0                 6.21                         5.22

CER / chrF per clip
Clip                                    best
dbz-goku-vs-vegeta               0.342 / n/a
humanity-balloons-1937          0.550 / 43.9
mr-thank-you-1936               0.279 / 45.0
priest-of-darkness-fight-1936   1.290* / n/a
sisters-gion-1936               0.265 / 50.4
sisters-gion-quiet-1936        0.860* / 36.5
TOTAL                           0.340 / 53.3
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 3.8 (derived: 24 min / measured total realtime factor 6.4)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half  fb  req
dbz-goku-vs-vegeta              0.342   n/a             0.50/2.10           0.72/3.20         10    25.7      1     0   0    1
humanity-balloons-1937          0.550  43.9             1.07/8.40           1.00/7.70          0    39.9      3     0   0    3
mr-thank-you-1936               0.279  45.0             0.69/5.85           0.74/5.15          2    17.1      2     0   0    2
priest-of-darkness-fight-1936  1.290*   n/a             2.02/3.40           0.86/1.40          7    10.9      1     0   0    1
sisters-gion-1936               0.265  50.4             0.67/4.87           0.63/4.79          0    33.0      4     0   0    4
sisters-gion-quiet-1936        0.860*  36.5             0.57/1.99           0.38/1.64          0    21.3      3     0   0    3
TOTAL                           0.340  53.3             0.77/8.40           0.70/7.70         19   148.0     14     0   0   14

unmatched cues by cause
clip                           no VAD span  span, empty text  text, unmatched
dbz-goku-vs-vegeta                       9                 0                1
humanity-balloons-1937                   0                 0                0
mr-thank-you-1936                        0                 0                2
priest-of-darkness-fight-1936            7                 0                0
sisters-gion-1936                        0                 0                0
sisters-gion-quiet-1936                  0                 0                0
TOTAL                                   16                 0                3

ASR filter: segments dropped and shortened
clip                           dropped  shortened
dbz-goku-vs-vegeta                   0          0
humanity-balloons-1937               2          0
mr-thank-you-1936                    3          0
priest-of-darkness-fight-1936        0          0
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                                5          0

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
dbz-goku-vs-vegeta                      10                40.8               10                 10                 0
humanity-balloons-1937                  11                94.2               11                 14                 1
mr-thank-you-1936                       13                61.7               13                 13                 0
priest-of-darkness-fight-1936            8                16.2                8                  8                 0
sisters-gion-1936                       10               124.6               10                 10                 0
sisters-gion-quiet-1936                 12                63.5               12                 12                 0
TOTAL                                   64               401.0               64                 67                 1

clip                                    step  time s  peak RSS MiB  VRAM GiB  
dbz-goku-vs-vegeta             extract_audio     0.2           n/a       n/a  
dbz-goku-vs-vegeta                transcribe    21.1          4031      5.41  
dbz-goku-vs-vegeta                 translate     4.4           n/a      5.22  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe    31.6          6033      6.21  
humanity-balloons-1937             translate     8.1           n/a      5.22  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe    11.6          6698      5.48  
mr-thank-you-1936                  translate     5.4           n/a      5.22  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe     7.1          6717      5.47  
priest-of-darkness-fight-1936      translate     3.7           n/a      5.22  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe    21.2          6717      5.54  
sisters-gion-1936                  translate    11.6           n/a      5.22  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe    13.7          6717      5.52  
sisters-gion-quiet-1936            translate     7.5           n/a      5.22  
TOTAL                          extract_audio     1.1           n/a       n/a  
TOTAL                             transcribe   106.3          6717      6.21  
TOTAL                              translate    40.6           n/a      5.22  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
dbz-goku-vs-vegeta                     4.4     1.5         270       0.2         187       2.6          70.7
humanity-balloons-1937                 8.1     1.5         744       0.5         446       6.1          73.5
mr-thank-you-1936                      5.4     1.5         450       0.3         249       3.5          71.1
priest-of-darkness-fight-1936          3.7     1.5         213       0.2         127       1.9          65.5
sisters-gion-1936                     11.6     1.5        1123       0.6         706       9.4          75.0
sisters-gion-quiet-1936                7.5     1.5         680       0.4         402       5.5          73.4
TOTAL                                 40.6     9.2        3480       2.2        2117      29.0          72.9

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                           audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
dbz-goku-vs-vegeta               195.3         9.8          10.3           18.9          44.4       7.6
humanity-balloons-1937           150.0         1.5          29.4            5.1          18.5       3.8
mr-thank-you-1936                150.0         1.5           9.2           16.3          27.9       8.8
priest-of-darkness-fight-1936    150.0         1.5           4.8           31.3          41.0      13.7
sisters-gion-1936                150.0         1.4          18.9            7.9          12.9       4.6
sisters-gion-quiet-1936          150.0         1.6          11.3           13.3          20.1       7.0
TOTAL                            945.4        17.4          83.9           11.3          23.3       6.4

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   1.000      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.929      22       0.227

Results: benchmarks/results/founder-measure/20261207T143321Z/beams5-batch1.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/beams5-batch1-best/

result JSON (one line per preset):
{"timestamp":"2026-12-07T15:26:09+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":5,"asr_batch_size":1,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:28:38+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"0.40.21"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3423,"chrf":null,"timing":{"mean_start":0.5014285714285726,"max_start":2.0999999999999943,"mean_end":0.7242857142857149,"max_end":3.200000000000003,"matched":14,"unmatched":10},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":40.8,"windows_decoded":10,"generate_attempts":10,"fallback_windows":0},"asr_batch_size_used":1,"asr_load_seconds":9.83,"asr_decode_seconds":10.309,"translate":{"batches":1,"half_retries":0,"line_fallbacks":0,"requests":1},"translate_timing":{"load_seconds":1.527,"prompt_tokens":270,"prompt_seconds":0.212,"output_tokens":187,"output_seconds":2.643,"output_tokens_per_second":70.744},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":8,"vocalizations_without_text":7,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":1.0,"speech_false_drop_rate":0.1875}},"seconds":25.731,"audio_seconds":195.303,"realtime":{"transcribe":18.945,"translate":44.441,"total":7.59},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.208,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":21.129,"vram_bytes":5813305344,"vram_gib":5.414,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":4677995520,"vram_reserved_bytes":5165285376,"vram_device_used_bytes":5813305344,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":4031.2},"translate":{"seconds":4.395,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.5503,"chrf":43.85,"timing":{"mean_start":1.0722222222222217,"max_start":8.399999999999999,"mean_end":1.0037037037037029,"max_end":7.700000000000003,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":2,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":11,"vad_window_seconds":94.2,"windows_decoded":11,"generate_attempts":14,"fallback_windows":1},"asr_batch_size_used":1,"asr_load_seconds":1.485,"asr_decode_seconds":29.365,"translate":{"batches":3,"half_retries":0,"line_fallbacks":0,"requests":3},"translate_timing":{"load_seconds":1.545,"prompt_tokens":744,"prompt_seconds":0.455,"output_tokens":446,"output_seconds":6.069,"output_tokens_per_second":73.487},"vocalization":null,"seconds":39.926,"audio_seconds":150.001,"realtime":{"transcribe":5.108,"translate":18.489,"total":3.757},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.174,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":31.64,"vram_bytes":6664749056,"vram_gib":6.207,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5251296768,"vram_reserved_bytes":5987368960,"vram_device_used_bytes":6664749056,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":6033.3},"translate":{"seconds":8.113,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2794,"chrf":45.01,"timing":{"mean_start":0.6936363636363634,"max_start":5.850000000000001,"mean_end":0.7409090909090907,"max_end":5.150000000000006,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":3,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":13,"vad_window_seconds":61.7,"windows_decoded":13,"generate_attempts":13,"fallback_windows":0},"asr_batch_size_used":1,"asr_load_seconds":1.528,"asr_decode_seconds":9.228,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.538,"prompt_tokens":450,"prompt_seconds":0.313,"output_tokens":249,"output_seconds":3.504,"output_tokens_per_second":71.061},"vocalization":null,"seconds":17.12,"audio_seconds":150.016,"realtime":{"transcribe":16.256,"translate":27.866,"total":8.763},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.177,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":11.56,"vram_bytes":5886705664,"vram_gib":5.482,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":4677995520,"vram_reserved_bytes":5209325568,"vram_device_used_bytes":5886705664,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":6698.4},"translate":{"seconds":5.384,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.2903,"chrf":null,"timing":{"mean_start":2.0200000000000005,"max_start":3.4000000000000057,"mean_end":0.8600000000000023,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":8,"vad_window_seconds":16.2,"windows_decoded":8,"generate_attempts":8,"fallback_windows":0},"asr_batch_size_used":1,"asr_load_seconds":1.52,"asr_decode_seconds":4.791,"translate":{"batches":1,"half_retries":0,"line_fallbacks":0,"requests":1},"translate_timing":{"load_seconds":1.519,"prompt_tokens":213,"prompt_seconds":0.185,"output_tokens":127,"output_seconds":1.938,"output_tokens_per_second":65.525},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":10.929,"audio_seconds":150.001,"realtime":{"transcribe":31.306,"translate":41.041,"total":13.724},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.179,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.096,"vram_bytes":5874122752,"vram_gib":5.471,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":4677995520,"vram_reserved_bytes":5196742656,"vram_device_used_bytes":5874122752,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":6717.0},"translate":{"seconds":3.655,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2647,"chrf":50.36,"timing":{"mean_start":0.6689473684210531,"max_start":4.87,"mean_end":0.6299999999999998,"max_end":4.790000000000006,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":124.6,"windows_decoded":10,"generate_attempts":10,"fallback_windows":0},"asr_batch_size_used":1,"asr_load_seconds":1.443,"asr_decode_seconds":18.93,"translate":{"batches":4,"half_retries":0,"line_fallbacks":0,"requests":4},"translate_timing":{"load_seconds":1.514,"prompt_tokens":1123,"prompt_seconds":0.607,"output_tokens":706,"output_seconds":9.417,"output_tokens_per_second":74.968},"vocalization":null,"seconds":32.95,"audio_seconds":150.016,"realtime":{"transcribe":7.925,"translate":12.923,"total":4.553},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.171,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":21.171,"vram_bytes":5951717376,"vram_gib":5.543,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":4814896128,"vram_reserved_bytes":5291114496,"vram_device_used_bytes":5951717376,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":6717.0},"translate":{"seconds":11.608,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8602,"chrf":36.55,"timing":{"mean_start":0.5694444444444441,"max_start":1.9899999999999949,"mean_end":0.3772222222222214,"max_end":1.6399999999999864,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":63.5,"windows_decoded":12,"generate_attempts":12,"fallback_windows":0},"asr_batch_size_used":1,"asr_load_seconds":1.612,"asr_decode_seconds":11.32,"translate":{"batches":3,"half_retries":0,"line_fallbacks":0,"requests":3},"translate_timing":{"load_seconds":1.517,"prompt_tokens":680,"prompt_seconds":0.437,"output_tokens":402,"output_seconds":5.477,"output_tokens_per_second":73.397},"vocalization":null,"seconds":21.346,"audio_seconds":150.016,"realtime":{"transcribe":13.253,"translate":20.052,"total":7.028},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.164,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":13.701,"vram_bytes":5922357248,"vram_gib":5.516,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":4764704256,"vram_reserved_bytes":5261754368,"vram_device_used_bytes":5922357248,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":6717.0},"translate":{"seconds":7.481,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false}},"total":{"cer":0.3395,"chrf":53.34,"timing":{"mean_start":0.7672027972027974,"max_start":8.399999999999999,"mean_end":0.7030769230769228,"max_end":7.700000000000003,"matched":143,"unmatched":19},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":3},"asr_filter":{"dropped":5,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":64,"vad_window_seconds":401.0,"windows_decoded":64,"generate_attempts":67,"fallback_windows":1},"asr_batch_size_used":1,"asr_load_seconds":17.419,"asr_decode_seconds":83.943,"translate":{"batches":14,"half_retries":0,"line_fallbacks":0,"requests":14},"translate_timing":{"load_seconds":9.16,"prompt_tokens":3480,"prompt_seconds":2.209,"output_tokens":2117,"output_seconds":29.049,"output_tokens_per_second":72.877},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":13,"vocalizations_without_text":12,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.9286,"speech_false_drop_rate":0.2273}},"seconds":148.004,"audio_seconds":945.353,"realtime":{"transcribe":11.262,"translate":23.264,"total":6.387},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.072,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":106.296,"vram_bytes":6664749056,"vram_gib":6.207,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5251296768,"vram_reserved_bytes":5987368960,"vram_device_used_bytes":6664749056,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":6717.0},"translate":{"seconds":40.635,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
