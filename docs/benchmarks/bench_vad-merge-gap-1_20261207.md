===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T15:59:19+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
mode: ASR only (no translation, no Ollama)
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: unknown

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3                n/a      1      4

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.345   n/a             61.9                      n/a               64.0                 6.36                          n/a

CER / chrF per clip
Clip                                   best
dbz-goku-vs-vegeta              0.347 / n/a
humanity-balloons-1937          0.556 / n/a
mr-thank-you-1936               0.223 / n/a
priest-of-darkness-fight-1936  1.403* / n/a
sisters-gion-1936               0.293 / n/a
sisters-gion-quiet-1936        0.869* / n/a
TOTAL                           0.345 / n/a
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 1.6 (derived: 24 min / measured total realtime factor 14.8, ASR only)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
dbz-goku-vs-vegeta              0.347   n/a             0.37/1.52           0.47/1.70         10    11.4    n/a   n/a  n/a  n/a
humanity-balloons-1937          0.556   n/a             0.95/8.40           0.93/7.70          0    21.1    n/a   n/a  n/a  n/a
mr-thank-you-1936               0.223   n/a             0.69/5.85           0.95/5.15          2     7.5    n/a   n/a  n/a  n/a
priest-of-darkness-fight-1936  1.403*   n/a             2.22/4.40           0.80/1.40          7     5.8    n/a   n/a  n/a  n/a
sisters-gion-1936               0.293   n/a             0.60/4.87           0.61/4.59          0     8.6    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.869*   n/a             0.57/1.99           0.38/1.64          0     9.5    n/a   n/a  n/a  n/a
TOTAL                           0.345   n/a             0.71/8.40           0.69/7.70         19    64.0    n/a   n/a  n/a  n/a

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
dbz-goku-vs-vegeta             extract_audio     1.0           n/a       n/a  
dbz-goku-vs-vegeta                transcribe    10.4          5045      5.96  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe    20.9          7039      6.36  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe     7.3          8381      6.01  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe     5.6          8381      6.02  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe     8.4          8381      6.12  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe     9.3          8381      6.09  
TOTAL                          extract_audio     2.1           n/a       n/a  
TOTAL                             transcribe    61.9          8381      6.36  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
dbz-goku-vs-vegeta                     n/a     n/a         n/a       n/a         n/a       n/a           n/a
humanity-balloons-1937                 n/a     n/a         n/a       n/a         n/a       n/a           n/a
mr-thank-you-1936                      n/a     n/a         n/a       n/a         n/a       n/a           n/a
priest-of-darkness-fight-1936          n/a     n/a         n/a       n/a         n/a       n/a           n/a
sisters-gion-1936                      n/a     n/a         n/a       n/a         n/a       n/a           n/a
sisters-gion-quiet-1936                n/a     n/a         n/a       n/a         n/a       n/a           n/a
TOTAL                                  n/a     n/a         n/a       n/a         n/a       n/a           n/a

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                           audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
dbz-goku-vs-vegeta               195.3         3.7           5.7           34.5           n/a      17.1
humanity-balloons-1937           150.0         1.6          18.6            8.1           n/a       7.1
mr-thank-you-1936                150.0         1.6           4.7           31.7           n/a      20.0
priest-of-darkness-fight-1936    150.0         1.9           2.6           57.7           n/a      25.8
sisters-gion-1936                150.0         1.5           6.1           24.7           n/a      17.4
sisters-gion-quiet-1936          150.0         1.9           6.5           22.9           n/a      15.8
TOTAL                            945.4        12.1          44.2           21.4           n/a      14.8

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   1.000      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.929      22       0.227

Results: benchmarks/results/founder-measure/20261207T143321Z/vad-merge-gap-1.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/vad-merge-gap-1-best/

result JSON (one line per preset):
{"timestamp":"2026-12-07T14:58:12+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T15:59:19+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3468,"chrf":null,"timing":{"mean_start":0.37285714285714416,"max_start":1.5200000000000102,"mean_end":0.4728571428571426,"max_end":1.7000000000000028,"matched":14,"unmatched":10},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":40.8,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":3.685,"asr_decode_seconds":5.662,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":8,"vocalizations_without_text":7,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":1.0,"speech_false_drop_rate":0.1875}},"seconds":11.416,"audio_seconds":195.303,"realtime":{"transcribe":34.494,"translate":null,"total":17.108},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.015,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":10.401,"vram_bytes":6398410752,"vram_gib":5.959,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5800722432,"vram_device_used_bytes":6398410752,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5045.4}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.5562,"chrf":null,"timing":{"mean_start":0.9499999999999997,"max_start":8.399999999999999,"mean_end":0.9333333333333328,"max_end":7.700000000000003,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":11,"vad_window_seconds":94.2,"windows_decoded":11,"generate_attempts":6,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.564,"asr_decode_seconds":18.554,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":21.084,"audio_seconds":150.001,"realtime":{"transcribe":8.084,"translate":null,"total":7.114},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.193,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":20.891,"vram_bytes":6826229760,"vram_gib":6.357,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":6826229760,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7038.8}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2227,"chrf":null,"timing":{"mean_start":0.6936363636363634,"max_start":5.850000000000001,"mean_end":0.9509090909090916,"max_end":5.150000000000006,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":2,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":13,"vad_window_seconds":61.7,"windows_decoded":13,"generate_attempts":5,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.567,"asr_decode_seconds":4.737,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":7.494,"audio_seconds":150.016,"realtime":{"transcribe":31.669,"translate":null,"total":20.017},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.221,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.273,"vram_bytes":6457131008,"vram_gib":6.014,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5827985408,"vram_device_used_bytes":6457131008,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8381.4}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.4032,"chrf":null,"timing":{"mean_start":2.22,"max_start":4.400000000000006,"mean_end":0.8000000000000028,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":8,"vad_window_seconds":16.2,"windows_decoded":8,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.926,"asr_decode_seconds":2.599,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":5.823,"audio_seconds":150.001,"realtime":{"transcribe":57.713,"translate":null,"total":25.758},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.207,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":5.616,"vram_bytes":6459228160,"vram_gib":6.016,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5830082560,"vram_device_used_bytes":6459228160,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8381.4}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2935,"chrf":null,"timing":{"mean_start":0.5970175438596497,"max_start":4.87,"mean_end":0.6064912280701752,"max_end":4.590000000000003,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":124.6,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.505,"asr_decode_seconds":6.075,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":8.622,"audio_seconds":150.016,"realtime":{"transcribe":24.694,"translate":null,"total":17.398},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.197,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":8.426,"vram_bytes":6568280064,"vram_gib":6.117,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5955911680,"vram_device_used_bytes":6568280064,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8381.4}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8686,"chrf":null,"timing":{"mean_start":0.5683333333333339,"max_start":1.9899999999999949,"mean_end":0.3783333333333323,"max_end":1.6399999999999864,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":63.5,"windows_decoded":12,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.898,"asr_decode_seconds":6.545,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":9.521,"audio_seconds":150.016,"realtime":{"transcribe":22.921,"translate":null,"total":15.756},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.22,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":9.301,"vram_bytes":6541017088,"vram_gib":6.092,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5926551552,"vram_device_used_bytes":6541017088,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8381.4}},"cer_comparable":false}},"total":{"cer":0.3455,"chrf":null,"timing":{"mean_start":0.7097202797202801,"max_start":8.399999999999999,"mean_end":0.686153846153846,"max_end":7.700000000000003,"matched":143,"unmatched":19},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":3},"asr_filter":{"dropped":2,"shortened":2},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":64,"vad_window_seconds":401.0,"windows_decoded":64,"generate_attempts":22,"fallback_windows":2},"asr_batch_size_used":4,"asr_load_seconds":12.143,"asr_decode_seconds":44.172,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":13,"vocalizations_without_text":12,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.9286,"speech_false_drop_rate":0.2273}},"seconds":63.961,"audio_seconds":945.353,"realtime":{"transcribe":21.402,"translate":null,"total":14.78},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":2.054,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":61.908,"vram_bytes":6826229760,"vram_gib":6.357,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":6826229760,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8381.4}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
