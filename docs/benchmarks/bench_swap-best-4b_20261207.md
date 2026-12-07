===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T16:24:46+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: 0.40.21

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3  translategemma:4b      1      4

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.345  50.4             62.8                     27.8               91.6                 6.61                         2.68

CER / chrF per clip
Clip                                    best
dbz-goku-vs-vegeta               0.347 / n/a
humanity-balloons-1937          0.556 / 39.8
mr-thank-you-1936               0.223 / 35.3
priest-of-darkness-fight-1936   1.403* / n/a
sisters-gion-1936               0.293 / 44.9
sisters-gion-quiet-1936        0.869* / 41.8
TOTAL                           0.345 / 50.4
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 2.3 (derived: 24 min / measured total realtime factor 10.3)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half  fb  req
dbz-goku-vs-vegeta              0.347   n/a             0.37/1.52           0.47/1.70         10    20.1      1     0   0    1
humanity-balloons-1937          0.556  39.8             0.95/8.40           0.93/7.70          0    25.1      3     0   0    3
mr-thank-you-1936               0.223  35.3             0.69/5.85           0.95/5.15          2    10.9      2     0   0    2
priest-of-darkness-fight-1936  1.403*   n/a             2.22/4.40           0.80/1.40          7     7.7      1     0   0    1
sisters-gion-1936               0.293  44.9             0.60/4.87           0.61/4.59          0    15.3      4     0   0    4
sisters-gion-quiet-1936        0.869*  41.8             0.57/1.99           0.38/1.64          0    12.4      3     0   0    3
TOTAL                           0.345  50.4             0.71/8.40           0.69/7.70         19    91.6     14     0   0   14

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
humanity-balloons-1937               0          1
mr-thank-you-1936                    2          0
priest-of-darkness-fight-1936        0          1
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                                2          2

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
dbz-goku-vs-vegeta                      10                40.8               10                  3                 0
humanity-balloons-1937                  11                94.2               11                  6                 1
mr-thank-you-1936                       13                61.7               13                  5                 1
priest-of-darkness-fight-1936            8                16.2                8                  2                 0
sisters-gion-1936                       10               124.6               10                  3                 0
sisters-gion-quiet-1936                 12                63.5               12                  3                 0
TOTAL                                   64               401.0               64                 22                 2

clip                                    step  time s  peak RSS MiB  VRAM GiB  
dbz-goku-vs-vegeta             extract_audio     0.2           n/a       n/a  
dbz-goku-vs-vegeta                transcribe    16.6          5049      5.96  
dbz-goku-vs-vegeta                 translate     3.3           n/a      2.68  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe    19.3          7042      6.61  
humanity-balloons-1937             translate     5.6           n/a      2.68  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe     6.8          8004      6.00  
mr-thank-you-1936                  translate     3.9           n/a      2.68  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe     4.8          8004      6.00  
priest-of-darkness-fight-1936      translate     2.7           n/a      2.68  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe     7.8          8004      6.12  
sisters-gion-1936                  translate     7.3           n/a      2.68  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe     7.4          8004      6.09  
sisters-gion-quiet-1936            translate     4.9           n/a      2.68  
TOTAL                          extract_audio     1.1           n/a       n/a  
TOTAL                             transcribe    62.8          8004      6.61  
TOTAL                              translate    27.8           n/a      2.68  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
dbz-goku-vs-vegeta                     3.3     1.5         242       0.1         175       1.7         104.0
humanity-balloons-1937                 5.6     1.5         656       0.3         442       3.8         117.5
mr-thank-you-1936                      3.9     1.5         368       0.2         242       2.2         108.9
priest-of-darkness-fight-1936          2.7     1.5         188       0.1         109       1.1          96.9
sisters-gion-1936                      7.3     1.5        1016       0.3         650       5.4         121.0
sisters-gion-quiet-1936                4.9     1.5         575       0.2         359       3.1         116.6
TOTAL                                 27.8     9.0        3045       1.2        1977      17.2         114.7

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                           audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
dbz-goku-vs-vegeta               195.3        10.0           5.7           34.4          58.8       9.7
humanity-balloons-1937           150.0         1.3          17.2            8.7          26.6       6.0
mr-thank-you-1936                150.0         1.5           4.6           32.8          38.1      13.7
priest-of-darkness-fight-1936    150.0         1.5           2.6           58.8          54.9      19.5
sisters-gion-1936                150.0         1.5           5.6           26.7          20.6       9.8
sisters-gion-quiet-1936          150.0         1.5           5.1           29.1          30.9      12.1
TOTAL                            945.4        17.1          40.8           23.2          34.1      10.3

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   1.000      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.929      22       0.227

Results: benchmarks/results/founder-measure/20261207T143321Z/swap-best-4b.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/swap-best-4b-best/

result JSON (one line per preset):
{"timestamp":"2026-12-07T15:23:13+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"translategemma:4b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"translategemma:4b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:24:46+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"0.40.21"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3468,"chrf":null,"timing":{"mean_start":0.37285714285714416,"max_start":1.5200000000000102,"mean_end":0.4728571428571426,"max_end":1.7000000000000028,"matched":14,"unmatched":10},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":40.8,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":9.963,"asr_decode_seconds":5.685,"translate":{"batches":1,"half_retries":0,"line_fallbacks":0,"requests":1},"translate_timing":{"load_seconds":1.498,"prompt_tokens":242,"prompt_seconds":0.126,"output_tokens":175,"output_seconds":1.682,"output_tokens_per_second":104.024},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":8,"vocalizations_without_text":7,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":1.0,"speech_false_drop_rate":0.1875}},"seconds":20.127,"audio_seconds":195.303,"realtime":{"transcribe":34.352,"translate":58.825,"total":9.704},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.18,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":16.626,"vram_bytes":6398410752,"vram_gib":5.959,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5800722432,"vram_device_used_bytes":6398410752,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5048.6},"translate":{"seconds":3.32,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.5562,"chrf":39.82,"timing":{"mean_start":0.9499999999999997,"max_start":8.399999999999999,"mean_end":0.9333333333333328,"max_end":7.700000000000003,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":11,"vad_window_seconds":94.2,"windows_decoded":11,"generate_attempts":6,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.313,"asr_decode_seconds":17.223,"translate":{"batches":3,"half_retries":0,"line_fallbacks":0,"requests":3},"translate_timing":{"load_seconds":1.542,"prompt_tokens":656,"prompt_seconds":0.253,"output_tokens":442,"output_seconds":3.762,"output_tokens_per_second":117.497},"vocalization":null,"seconds":25.119,"audio_seconds":150.001,"realtime":{"transcribe":8.709,"translate":26.603,"total":5.972},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.164,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":19.317,"vram_bytes":7092568064,"vram_gib":6.605,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7092568064,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7041.7},"translate":{"seconds":5.639,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2227,"chrf":35.33,"timing":{"mean_start":0.6936363636363634,"max_start":5.850000000000001,"mean_end":0.9509090909090916,"max_end":5.150000000000006,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":2,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":13,"vad_window_seconds":61.7,"windows_decoded":13,"generate_attempts":5,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.472,"asr_decode_seconds":4.572,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.502,"prompt_tokens":368,"prompt_seconds":0.174,"output_tokens":242,"output_seconds":2.221,"output_tokens_per_second":108.936},"vocalization":null,"seconds":10.927,"audio_seconds":150.016,"realtime":{"transcribe":32.811,"translate":38.084,"total":13.729},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.178,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":6.81,"vram_bytes":6440353792,"vram_gib":5.998,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5827985408,"vram_device_used_bytes":6440353792,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8004.0},"translate":{"seconds":3.939,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.4032,"chrf":null,"timing":{"mean_start":2.22,"max_start":4.400000000000006,"mean_end":0.8000000000000028,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":8,"vad_window_seconds":16.2,"windows_decoded":8,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.453,"asr_decode_seconds":2.553,"translate":{"batches":1,"half_retries":0,"line_fallbacks":0,"requests":1},"translate_timing":{"load_seconds":1.495,"prompt_tokens":188,"prompt_seconds":0.104,"output_tokens":109,"output_seconds":1.125,"output_tokens_per_second":96.88},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":7.709,"audio_seconds":150.001,"realtime":{"transcribe":58.761,"translate":54.85,"total":19.458},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.173,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":4.801,"vram_bytes":6442450944,"vram_gib":6.0,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5830082560,"vram_device_used_bytes":6442450944,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8004.0},"translate":{"seconds":2.735,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2935,"chrf":44.86,"timing":{"mean_start":0.5970175438596497,"max_start":4.87,"mean_end":0.6064912280701752,"max_end":4.590000000000003,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":124.6,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.467,"asr_decode_seconds":5.625,"translate":{"batches":4,"half_retries":0,"line_fallbacks":0,"requests":4},"translate_timing":{"load_seconds":1.499,"prompt_tokens":1016,"prompt_seconds":0.322,"output_tokens":650,"output_seconds":5.371,"output_tokens_per_second":121.013},"vocalization":null,"seconds":15.301,"audio_seconds":150.016,"realtime":{"transcribe":26.668,"translate":20.648,"total":9.804},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.188,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.848,"vram_bytes":6568280064,"vram_gib":6.117,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5955911680,"vram_device_used_bytes":6568280064,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8004.0},"translate":{"seconds":7.266,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8686,"chrf":41.8,"timing":{"mean_start":0.5683333333333339,"max_start":1.9899999999999949,"mean_end":0.3783333333333323,"max_end":1.6399999999999864,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":63.5,"windows_decoded":12,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.473,"asr_decode_seconds":5.148,"translate":{"batches":3,"half_retries":0,"line_fallbacks":0,"requests":3},"translate_timing":{"load_seconds":1.501,"prompt_tokens":575,"prompt_seconds":0.219,"output_tokens":359,"output_seconds":3.08,"output_tokens_per_second":116.565},"vocalization":null,"seconds":12.439,"audio_seconds":150.016,"realtime":{"transcribe":29.139,"translate":30.91,"total":12.06},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.178,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.408,"vram_bytes":6538919936,"vram_gib":6.09,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5926551552,"vram_device_used_bytes":6538919936,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8004.0},"translate":{"seconds":4.853,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false}},"total":{"cer":0.3455,"chrf":50.36,"timing":{"mean_start":0.7097202797202801,"max_start":8.399999999999999,"mean_end":0.686153846153846,"max_end":7.700000000000003,"matched":143,"unmatched":19},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":3},"asr_filter":{"dropped":2,"shortened":2},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":64,"vad_window_seconds":401.0,"windows_decoded":64,"generate_attempts":22,"fallback_windows":2},"asr_batch_size_used":4,"asr_load_seconds":17.142,"asr_decode_seconds":40.807,"translate":{"batches":14,"half_retries":0,"line_fallbacks":0,"requests":14},"translate_timing":{"load_seconds":9.036,"prompt_tokens":3045,"prompt_seconds":1.198,"output_tokens":1977,"output_seconds":17.242,"output_tokens_per_second":114.663},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":13,"vocalizations_without_text":12,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.9286,"speech_false_drop_rate":0.2273}},"seconds":91.622,"audio_seconds":945.353,"realtime":{"transcribe":23.167,"translate":34.065,"total":10.318},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.06,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":62.811,"vram_bytes":7092568064,"vram_gib":6.605,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7092568064,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8004.0},"translate":{"seconds":27.751,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
