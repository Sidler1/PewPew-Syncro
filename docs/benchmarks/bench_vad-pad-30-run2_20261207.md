===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T16:05:54+01:00
presets: fast, best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
mode: ASR only (no translation, no Ollama)
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: unknown

Preset                      ASR model  Translation model  Beams  Batch
fast    openai/whisper-large-v3-turbo                n/a      1      8
best          openai/whisper-large-v3                n/a      1      4

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
fast    0.333   n/a             44.3                      n/a               45.6                 3.55                          n/a
best    0.345   n/a             65.3                      n/a               66.6                 6.66                          n/a

CER / chrF per clip
Clip                                   fast          best
dbz-goku-vs-vegeta              0.351 / n/a   0.347 / n/a
humanity-balloons-1937          0.476 / n/a   0.556 / n/a
mr-thank-you-1936               0.279 / n/a   0.223 / n/a
priest-of-darkness-fight-1936  1.129* / n/a  1.403* / n/a
sisters-gion-1936               0.278 / n/a   0.293 / n/a
sisters-gion-quiet-1936        0.898* / n/a  0.869* / n/a
TOTAL                           0.333 / n/a   0.345 / n/a
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

fast: minutes per 24-min episode 1.2 (derived: 24 min / measured total realtime factor 20.7, ASR only)
best: minutes per 24-min episode 1.7 (derived: 24 min / measured total realtime factor 14.2, ASR only)

preset: fast
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
dbz-goku-vs-vegeta              0.351   n/a             0.69/4.70           0.52/1.70          9     8.3    n/a   n/a  n/a  n/a
humanity-balloons-1937          0.476   n/a             0.64/2.90           0.49/2.50          0     7.6    n/a   n/a  n/a  n/a
mr-thank-you-1936               0.279   n/a             0.38/1.93           0.55/3.47          2     7.2    n/a   n/a  n/a  n/a
priest-of-darkness-fight-1936  1.129*   n/a             1.89/3.40           0.78/1.40          7     7.7    n/a   n/a  n/a  n/a
sisters-gion-1936               0.278   n/a             0.68/4.87           0.67/4.79          0     5.7    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.898*   n/a             0.52/1.35           0.67/2.41          0     9.2    n/a   n/a  n/a  n/a
TOTAL                           0.333   n/a             0.65/4.87           0.60/4.79         18    45.6    n/a   n/a  n/a  n/a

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
dbz-goku-vs-vegeta                transcribe     8.1          3250      3.01  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe     7.4          4758      3.49  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe     7.0          5749      3.07  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe     7.5          5917      3.55  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe     5.5          5949      3.15  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe     9.0          5949      3.07  
TOTAL                          extract_audio     1.3           n/a       n/a  
TOTAL                             transcribe    44.3          5949      3.55  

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
dbz-goku-vs-vegeta               195.3         2.8           4.0           48.5           n/a      23.5
humanity-balloons-1937           150.0         1.1           5.4           28.0           n/a      19.7
mr-thank-you-1936                150.0         1.0           5.2           28.9           n/a      20.9
priest-of-darkness-fight-1936    150.0         1.0           5.6           26.9           n/a      19.5
sisters-gion-1936                150.0         1.3           3.1           47.9           n/a      26.4
sisters-gion-quiet-1936          150.0         1.2           5.5           27.2           n/a      16.4
TOTAL                            945.4         8.5          28.8           32.8           n/a      20.7

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   0.750      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.786      22       0.227

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
dbz-goku-vs-vegeta              0.347   n/a             0.37/1.52           0.47/1.70         10     7.9    n/a   n/a  n/a  n/a
humanity-balloons-1937          0.556   n/a             0.95/8.40           0.93/7.70          0    24.6    n/a   n/a  n/a  n/a
mr-thank-you-1936               0.223   n/a             0.69/5.85           0.95/5.15          2     8.4    n/a   n/a  n/a  n/a
priest-of-darkness-fight-1936  1.403*   n/a             2.22/4.40           0.80/1.40          7     7.4    n/a   n/a  n/a  n/a
sisters-gion-1936               0.293   n/a             0.60/4.87           0.61/4.59          0     8.7    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.869*   n/a             0.57/1.99           0.38/1.64          0     9.5    n/a   n/a  n/a  n/a
TOTAL                           0.345   n/a             0.71/8.40           0.69/7.70         19    66.6    n/a   n/a  n/a  n/a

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
dbz-goku-vs-vegeta             extract_audio     0.3           n/a       n/a  
dbz-goku-vs-vegeta                transcribe     7.7          7116      6.00  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe    24.4          7116      6.66  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe     8.2          7431      6.04  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe     7.1          7431      6.05  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe     8.5          7431      6.15  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe     9.4          7431      6.14  
TOTAL                          extract_audio     1.3           n/a       n/a  
TOTAL                             transcribe    65.3          7431      6.66  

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
dbz-goku-vs-vegeta               195.3         2.2           4.3           45.6           n/a      24.6
humanity-balloons-1937           150.0         1.7          21.8            6.9           n/a       6.1
mr-thank-you-1936                150.0         1.8           5.2           29.1           n/a      17.8
priest-of-darkness-fight-1936    150.0         2.2           2.8           53.3           n/a      20.4
sisters-gion-1936                150.0         1.6           6.1           24.8           n/a      17.2
sisters-gion-quiet-1936          150.0         1.5           7.0           21.3           n/a      15.7
TOTAL                            945.4        11.0          47.1           20.1           n/a      14.2

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   1.000      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.929      22       0.227

Results: benchmarks/results/founder-measure/20261207T143321Z/vad-pad-30-run2-fast.json
Results: benchmarks/results/founder-measure/20261207T143321Z/vad-pad-30-run2-best.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/vad-pad-30-run2-fast/
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/vad-pad-30-run2-best/

result JSON (one line per preset):
{"timestamp":"2026-12-07T15:03:59+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"fast","asr_model":"openai/whisper-large-v3-turbo","asr_num_beams":1,"asr_batch_size":8,"translation_model":"translategemma:4b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"translategemma:4b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:05:54+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3514,"chrf":null,"timing":{"mean_start":0.693333333333333,"max_start":4.7,"mean_end":0.5173333333333328,"max_end":1.7000000000000028,"matched":15,"unmatched":9},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":40.8,"windows_decoded":10,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":8,"asr_load_seconds":2.839,"asr_decode_seconds":4.023,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":6,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":0.75,"speech_false_drop_rate":0.1875}},"seconds":8.296,"audio_seconds":195.303,"realtime":{"transcribe":48.548,"translate":null,"total":23.543},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.222,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":8.073,"vram_bytes":3235905536,"vram_gib":3.014,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2283386880,"vram_reserved_bytes":2646605824,"vram_device_used_bytes":3235905536,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":3250.3}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.4763,"chrf":null,"timing":{"mean_start":0.6396296296296293,"max_start":2.9000000000000057,"mean_end":0.4903703703703703,"max_end":2.5,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":2,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":11,"vad_window_seconds":94.2,"windows_decoded":11,"generate_attempts":4,"fallback_windows":4},"asr_batch_size_used":8,"asr_load_seconds":1.088,"asr_decode_seconds":5.352,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":7.605,"audio_seconds":150.001,"realtime":{"transcribe":28.027,"translate":null,"total":19.723},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.24,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.365,"vram_bytes":3751804928,"vram_gib":3.494,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2856208384,"vram_reserved_bytes":3149922304,"vram_device_used_bytes":3751804928,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":4757.9}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2794,"chrf":null,"timing":{"mean_start":0.3759090909090906,"max_start":1.9299999999999997,"mean_end":0.5459090909090902,"max_end":3.470000000000013,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":3,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":13,"vad_window_seconds":61.7,"windows_decoded":13,"generate_attempts":12,"fallback_windows":2},"asr_batch_size_used":8,"asr_load_seconds":0.985,"asr_decode_seconds":5.183,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":7.192,"audio_seconds":150.016,"realtime":{"transcribe":28.946,"translate":null,"total":20.857},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.231,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":6.961,"vram_bytes":3292528640,"vram_gib":3.066,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2283386880,"vram_reserved_bytes":2646605824,"vram_device_used_bytes":3292528640,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5748.8}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.129,"chrf":null,"timing":{"mean_start":1.8920000000000017,"max_start":3.4000000000000057,"mean_end":0.780000000000004,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":8,"vad_window_seconds":16.2,"windows_decoded":8,"generate_attempts":6,"fallback_windows":3},"asr_batch_size_used":8,"asr_load_seconds":1.034,"asr_decode_seconds":5.573,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":7.69,"audio_seconds":150.001,"realtime":{"transcribe":26.917,"translate":null,"total":19.505},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.215,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.476,"vram_bytes":3810525184,"vram_gib":3.549,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2856208384,"vram_reserved_bytes":3164602368,"vram_device_used_bytes":3810525184,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5917.4}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2777,"chrf":null,"timing":{"mean_start":0.6801754385964919,"max_start":4.87,"mean_end":0.6654385964912276,"max_end":4.790000000000006,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":124.6,"windows_decoded":10,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":8,"asr_load_seconds":1.327,"asr_decode_seconds":3.133,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":5.68,"audio_seconds":150.016,"realtime":{"transcribe":47.882,"translate":null,"total":26.412},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.214,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":5.466,"vram_bytes":3376414720,"vram_gib":3.145,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2431224832,"vram_reserved_bytes":2730491904,"vram_device_used_bytes":3376414720,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5949.3}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8983,"chrf":null,"timing":{"mean_start":0.5172222222222227,"max_start":1.3500000000000085,"mean_end":0.66944444444444,"max_end":2.4099999999999966,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":63.5,"windows_decoded":12,"generate_attempts":8,"fallback_windows":2},"asr_batch_size_used":8,"asr_load_seconds":1.2,"asr_decode_seconds":5.523,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":9.16,"audio_seconds":150.016,"realtime":{"transcribe":27.163,"translate":null,"total":16.377},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.208,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":8.952,"vram_bytes":3292528640,"vram_gib":3.066,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2346034688,"vram_reserved_bytes":2646605824,"vram_device_used_bytes":3292528640,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5949.3}},"cer_comparable":false}},"total":{"cer":0.3329,"chrf":null,"timing":{"mean_start":0.6491666666666669,"max_start":4.87,"mean_end":0.603402777777777,"max_end":4.790000000000006,"matched":144,"unmatched":18},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":5,"shortened":3},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":64,"vad_window_seconds":401.0,"windows_decoded":64,"generate_attempts":34,"fallback_windows":11},"asr_batch_size_used":8,"asr_load_seconds":8.473,"asr_decode_seconds":28.786,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":11,"vocalizations_without_text":11,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.7857,"speech_false_drop_rate":0.2273}},"seconds":45.624,"audio_seconds":945.353,"realtime":{"transcribe":32.84,"translate":null,"total":20.721},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.331,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":44.293,"vram_bytes":3810525184,"vram_gib":3.549,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2856208384,"vram_reserved_bytes":3164602368,"vram_device_used_bytes":3810525184,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5949.3}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
{"timestamp":"2026-12-07T15:03:59+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:05:54+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3468,"chrf":null,"timing":{"mean_start":0.37285714285714416,"max_start":1.5200000000000102,"mean_end":0.4728571428571426,"max_end":1.7000000000000028,"matched":14,"unmatched":10},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":40.8,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":2.205,"asr_decode_seconds":4.28,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":8,"vocalizations_without_text":7,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":1.0,"speech_false_drop_rate":0.1875}},"seconds":7.925,"audio_seconds":195.303,"realtime":{"transcribe":45.63,"translate":null,"total":24.645},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.265,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.66,"vram_bytes":6446645248,"vram_gib":6.004,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5800722432,"vram_device_used_bytes":6446645248,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7115.5}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.5562,"chrf":null,"timing":{"mean_start":0.9499999999999997,"max_start":8.399999999999999,"mean_end":0.9333333333333328,"max_end":7.700000000000003,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":11,"vad_window_seconds":94.2,"windows_decoded":11,"generate_attempts":6,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.709,"asr_decode_seconds":21.809,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":24.63,"audio_seconds":150.001,"realtime":{"transcribe":6.878,"translate":null,"total":6.09},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.241,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":24.388,"vram_bytes":7153385472,"vram_gib":6.662,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7153385472,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7115.5}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2227,"chrf":null,"timing":{"mean_start":0.6936363636363634,"max_start":5.850000000000001,"mean_end":0.9509090909090916,"max_end":5.150000000000006,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":2,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":13,"vad_window_seconds":61.7,"windows_decoded":13,"generate_attempts":5,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.827,"asr_decode_seconds":5.152,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":8.427,"audio_seconds":150.016,"realtime":{"transcribe":29.12,"translate":null,"total":17.802},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.229,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":8.198,"vram_bytes":6490685440,"vram_gib":6.045,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5827985408,"vram_device_used_bytes":6490685440,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7430.9}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.4032,"chrf":null,"timing":{"mean_start":2.22,"max_start":4.400000000000006,"mean_end":0.8000000000000028,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":8,"vad_window_seconds":16.2,"windows_decoded":8,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":2.192,"asr_decode_seconds":2.812,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":7.361,"audio_seconds":150.001,"realtime":{"transcribe":53.343,"translate":null,"total":20.379},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.231,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.13,"vram_bytes":6492782592,"vram_gib":6.047,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5830082560,"vram_device_used_bytes":6492782592,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7430.9}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2935,"chrf":null,"timing":{"mean_start":0.5970175438596497,"max_start":4.87,"mean_end":0.6064912280701752,"max_end":4.590000000000003,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":124.6,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.567,"asr_decode_seconds":6.057,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":8.699,"audio_seconds":150.016,"realtime":{"transcribe":24.769,"translate":null,"total":17.246},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.182,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":8.516,"vram_bytes":6601834496,"vram_gib":6.148,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5955911680,"vram_device_used_bytes":6601834496,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7430.9}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8686,"chrf":null,"timing":{"mean_start":0.5683333333333339,"max_start":1.9899999999999949,"mean_end":0.3783333333333323,"max_end":1.6399999999999864,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":63.5,"windows_decoded":12,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.501,"asr_decode_seconds":7.028,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":9.54,"audio_seconds":150.016,"realtime":{"transcribe":21.345,"translate":null,"total":15.725},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.179,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":9.361,"vram_bytes":6589251584,"vram_gib":6.137,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5926551552,"vram_device_used_bytes":6589251584,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7430.9}},"cer_comparable":false}},"total":{"cer":0.3455,"chrf":null,"timing":{"mean_start":0.7097202797202801,"max_start":8.399999999999999,"mean_end":0.686153846153846,"max_end":7.700000000000003,"matched":143,"unmatched":19},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":3},"asr_filter":{"dropped":2,"shortened":2},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":64,"vad_window_seconds":401.0,"windows_decoded":64,"generate_attempts":22,"fallback_windows":2},"asr_batch_size_used":4,"asr_load_seconds":11.001,"asr_decode_seconds":47.138,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":13,"vocalizations_without_text":12,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.9286,"speech_false_drop_rate":0.2273}},"seconds":66.581,"audio_seconds":945.353,"realtime":{"transcribe":20.055,"translate":null,"total":14.199},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.329,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":65.252,"vram_bytes":7153385472,"vram_gib":6.662,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7153385472,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7430.9}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
