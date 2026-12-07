===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T16:07:50+01:00
presets: fast, best
VAD: threshold 0.5, pad 200 ms (vad true), merge gap 1 s, min speech 250 ms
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
fast    0.347   n/a             45.8                      n/a               47.2                 3.35                          n/a
best    0.313   n/a             63.9                      n/a               65.2                 6.66                          n/a

CER / chrF per clip
Clip                                   fast          best
dbz-goku-vs-vegeta              0.315 / n/a   0.329 / n/a
humanity-balloons-1937          0.592 / n/a   0.399 / n/a
mr-thank-you-1936               0.263 / n/a   0.271 / n/a
priest-of-darkness-fight-1936  1.032* / n/a  1.516* / n/a
sisters-gion-1936               0.268 / n/a   0.285 / n/a
sisters-gion-quiet-1936        0.915* / n/a  0.869* / n/a
TOTAL                           0.347 / n/a   0.313 / n/a
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

fast: minutes per 24-min episode 1.2 (derived: 24 min / measured total realtime factor 20.0, ASR only)
best: minutes per 24-min episode 1.7 (derived: 24 min / measured total realtime factor 14.5, ASR only)

preset: fast
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
dbz-goku-vs-vegeta              0.315   n/a             0.97/4.90           0.93/4.38          9     9.4    n/a   n/a  n/a  n/a
humanity-balloons-1937          0.592   n/a             0.58/1.75           0.65/3.06          0     9.9    n/a   n/a  n/a  n/a
mr-thank-you-1936               0.263   n/a             0.46/2.03           0.64/3.29          0     6.9    n/a   n/a  n/a  n/a
priest-of-darkness-fight-1936  1.032*   n/a             2.23/4.10           0.75/1.30          7    11.5    n/a   n/a  n/a  n/a
sisters-gion-1936               0.268   n/a             0.64/4.87           0.62/4.65          0     5.2    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.915*   n/a             0.76/2.19           0.60/2.61          0     4.2    n/a   n/a  n/a  n/a
TOTAL                           0.347   n/a             0.70/4.90           0.66/4.65         16    47.2    n/a   n/a  n/a  n/a

unmatched cues by cause
clip                           no VAD span  span, empty text  text, unmatched
dbz-goku-vs-vegeta                       9                 0                0
humanity-balloons-1937                   0                 0                0
mr-thank-you-1936                        0                 0                0
priest-of-darkness-fight-1936            7                 0                0
sisters-gion-1936                        0                 0                0
sisters-gion-quiet-1936                  0                 0                0
TOTAL                                   16                 0                0

ASR filter: segments dropped and shortened
clip                           dropped  shortened
dbz-goku-vs-vegeta                   0          0
humanity-balloons-1937               1          1
mr-thank-you-1936                    1          0
priest-of-darkness-fight-1936        4          0
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                                6          1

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
dbz-goku-vs-vegeta                       7                46.9                7                  1                 0
humanity-balloons-1937                   7               101.3                7                  3                 2
mr-thank-you-1936                       12                66.8               12                  8                 2
priest-of-darkness-fight-1936            5                21.7                5                  6                 3
sisters-gion-1936                        9               130.9                9                  2                 0
sisters-gion-quiet-1936                 10                68.7               10                  2                 0
TOTAL                                   50               436.3               50                 22                 7

clip                                    step  time s  peak RSS MiB  VRAM GiB  
dbz-goku-vs-vegeta             extract_audio     0.2           n/a       n/a  
dbz-goku-vs-vegeta                transcribe     9.2          3169      2.95  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe     9.7          4713      3.35  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe     6.7          5486      3.06  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe    11.3          5671      3.31  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe     4.9          5950      3.08  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe     4.0          5994      3.08  
TOTAL                          extract_audio     1.4           n/a       n/a  
TOTAL                             transcribe    45.8          5994      3.35  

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
dbz-goku-vs-vegeta               195.3         3.2           4.9           40.0           n/a      20.7
humanity-balloons-1937           150.0         1.1           7.8           19.3           n/a      15.1
mr-thank-you-1936                150.0         1.0           3.9           38.3           n/a      21.6
priest-of-darkness-fight-1936    150.0         1.0           9.4           16.0           n/a      13.1
sisters-gion-1936                150.0         1.4           2.7           55.4           n/a      29.0
sisters-gion-quiet-1936          150.0         1.0           2.1           72.4           n/a      35.7
TOTAL                            945.4         8.7          30.7           30.8           n/a      20.0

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
dbz-goku-vs-vegeta              0.329   n/a             0.92/4.90           1.40/4.80          9     6.5    n/a   n/a  n/a  n/a
humanity-balloons-1937          0.399   n/a             0.47/2.10           0.67/2.70          0    24.1    n/a   n/a  n/a  n/a
mr-thank-you-1936               0.271   n/a             0.49/2.26           0.94/3.40          2     7.8    n/a   n/a  n/a  n/a
priest-of-darkness-fight-1936  1.516*   n/a             2.38/4.80           0.58/1.30          7    10.6    n/a   n/a  n/a  n/a
sisters-gion-1936               0.285   n/a             0.53/2.77           0.48/2.59          0     8.8    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.869*   n/a             0.42/1.29           0.32/1.30          0     7.4    n/a   n/a  n/a  n/a
TOTAL                           0.313   n/a             0.60/4.90           0.67/4.80         18    65.2    n/a   n/a  n/a  n/a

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
humanity-balloons-1937               0          1
mr-thank-you-1936                    1          1
priest-of-darkness-fight-1936        0          0
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                                1          2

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
dbz-goku-vs-vegeta                       7                46.9                7                  2                 0
humanity-balloons-1937                   7               101.3                7                  5                 2
mr-thank-you-1936                       12                66.8               12                  4                 1
priest-of-darkness-fight-1936            5                21.7                5                  7                 1
sisters-gion-1936                        9               130.9                9                  3                 0
sisters-gion-quiet-1936                 10                68.7               10                  3                 0
TOTAL                                   50               436.3               50                 24                 4

clip                                    step  time s  peak RSS MiB  VRAM GiB  
dbz-goku-vs-vegeta             extract_audio     0.3           n/a       n/a  
dbz-goku-vs-vegeta                transcribe     6.2          7396      6.03  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe    23.8          7396      6.66  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe     7.6          7396      6.04  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe    10.3          7396      6.10  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe     8.6          7396      6.15  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe     7.3          7396      6.12  
TOTAL                          extract_audio     1.3           n/a       n/a  
TOTAL                             transcribe    63.9          7396      6.66  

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
dbz-goku-vs-vegeta               195.3         1.9           3.1           62.1           n/a      30.2
humanity-balloons-1937           150.0         1.8          21.1            7.1           n/a       6.2
mr-thank-you-1936                150.0         1.8           4.7           32.0           n/a      19.2
priest-of-darkness-fight-1936    150.0         1.8           7.6           19.8           n/a      14.2
sisters-gion-1936                150.0         1.7           6.0           24.8           n/a      17.1
sisters-gion-quiet-1936          150.0         1.5           5.0           30.0           n/a      20.2
TOTAL                            945.4        10.5          47.5           19.9           n/a      14.5

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   0.875      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.857      22       0.227

Results: benchmarks/results/founder-measure/20261207T143321Z/vad-pad-200-run2-fast.json
Results: benchmarks/results/founder-measure/20261207T143321Z/vad-pad-200-run2-best.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/vad-pad-200-run2-fast/
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/vad-pad-200-run2-best/

result JSON (one line per preset):
{"timestamp":"2026-12-07T15:05:56+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"fast","asr_model":"openai/whisper-large-v3-turbo","asr_num_beams":1,"asr_batch_size":8,"translation_model":"translategemma:4b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":200,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"translategemma:4b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:07:50+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3153,"chrf":null,"timing":{"mean_start":0.9693333333333375,"max_start":4.9,"mean_end":0.9306666666666624,"max_end":4.3799999999999955,"matched":15,"unmatched":9},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":7,"vad_window_seconds":46.9,"windows_decoded":7,"generate_attempts":1,"fallback_windows":0},"asr_batch_size_used":8,"asr_load_seconds":3.167,"asr_decode_seconds":4.885,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":6,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":0.75,"speech_false_drop_rate":0.1875}},"seconds":9.439,"audio_seconds":195.303,"realtime":{"transcribe":39.979,"translate":null,"total":20.69},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.215,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":9.224,"vram_bytes":3164602368,"vram_gib":2.947,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2204845568,"vram_reserved_bytes":2575302656,"vram_device_used_bytes":3164602368,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":3169.3}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.5917,"chrf":null,"timing":{"mean_start":0.5766666666666661,"max_start":1.75,"mean_end":0.6511111111111109,"max_end":3.0600000000000023,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":1,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":7,"vad_window_seconds":101.3,"windows_decoded":7,"generate_attempts":3,"fallback_windows":2},"asr_batch_size_used":8,"asr_load_seconds":1.089,"asr_decode_seconds":7.756,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":9.932,"audio_seconds":150.001,"realtime":{"transcribe":19.341,"translate":null,"total":15.103},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.213,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":9.719,"vram_bytes":3596615680,"vram_gib":3.35,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2742411776,"vram_reserved_bytes":2994733056,"vram_device_used_bytes":3596615680,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":4712.6}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2632,"chrf":null,"timing":{"mean_start":0.4562499999999993,"max_start":2.0299999999999994,"mean_end":0.6429166666666664,"max_end":3.2900000000000063,"matched":24,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":1,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":66.8,"windows_decoded":12,"generate_attempts":8,"fallback_windows":2},"asr_batch_size_used":8,"asr_load_seconds":0.954,"asr_decode_seconds":3.912,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":6.946,"audio_seconds":150.016,"realtime":{"transcribe":38.344,"translate":null,"total":21.599},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.242,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":6.704,"vram_bytes":3284140032,"vram_gib":3.059,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2283386880,"vram_reserved_bytes":2646605824,"vram_device_used_bytes":3284140032,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5485.9}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.0323,"chrf":null,"timing":{"mean_start":2.2319999999999993,"max_start":4.099999999999994,"mean_end":0.7519999999999939,"max_end":1.299999999999983,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":4,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":5,"vad_window_seconds":21.7,"windows_decoded":5,"generate_attempts":6,"fallback_windows":3},"asr_batch_size_used":8,"asr_load_seconds":1.034,"asr_decode_seconds":9.372,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":11.487,"audio_seconds":150.001,"realtime":{"transcribe":16.005,"translate":null,"total":13.058},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.214,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":11.274,"vram_bytes":3550478336,"vram_gib":3.307,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2392455680,"vram_reserved_bytes":3089104896,"vram_device_used_bytes":3550478336,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5671.4}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2676,"chrf":null,"timing":{"mean_start":0.6380701754385958,"max_start":4.87,"mean_end":0.619824561403509,"max_end":4.65,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":9,"vad_window_seconds":130.9,"windows_decoded":9,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":8,"asr_load_seconds":1.442,"asr_decode_seconds":2.708,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":5.18,"audio_seconds":150.016,"realtime":{"transcribe":55.398,"translate":null,"total":28.96},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.233,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":4.947,"vram_bytes":3309305856,"vram_gib":3.082,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2415150592,"vram_reserved_bytes":2646605824,"vram_device_used_bytes":3309305856,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5950.5}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.9153,"chrf":null,"timing":{"mean_start":0.7583333333333336,"max_start":2.1899999999999977,"mean_end":0.6016666666666656,"max_end":2.6099999999999994,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":68.7,"windows_decoded":10,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":8,"asr_load_seconds":0.988,"asr_decode_seconds":2.072,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":4.205,"audio_seconds":150.016,"realtime":{"transcribe":72.393,"translate":null,"total":35.673},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.25,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":3.955,"vram_bytes":3309305856,"vram_gib":3.082,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2353430528,"vram_reserved_bytes":2646605824,"vram_device_used_bytes":3309305856,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5994.1}},"cer_comparable":false}},"total":{"cer":0.3469,"chrf":null,"timing":{"mean_start":0.7002739726027397,"max_start":4.9,"mean_end":0.6636301369863006,"max_end":4.65,"matched":146,"unmatched":16},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":6,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":50,"vad_window_seconds":436.3,"windows_decoded":50,"generate_attempts":22,"fallback_windows":7},"asr_batch_size_used":8,"asr_load_seconds":8.673,"asr_decode_seconds":30.705,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":11,"vocalizations_without_text":11,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.7857,"speech_false_drop_rate":0.2273}},"seconds":47.189,"audio_seconds":945.353,"realtime":{"transcribe":30.788,"translate":null,"total":20.033},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.366,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":45.824,"vram_bytes":3596615680,"vram_gib":3.35,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2742411776,"vram_reserved_bytes":3089104896,"vram_device_used_bytes":3596615680,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5994.1}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
{"timestamp":"2026-12-07T15:05:56+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":200,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:07:50+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3288,"chrf":null,"timing":{"mean_start":0.9160000000000035,"max_start":4.9,"mean_end":1.397333333333329,"max_end":4.799999999999997,"matched":15,"unmatched":9},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":7,"vad_window_seconds":46.9,"windows_decoded":7,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.893,"asr_decode_seconds":3.145,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":7,"vocalizations_without_text":6,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":0.875,"speech_false_drop_rate":0.1875}},"seconds":6.476,"audio_seconds":195.303,"realtime":{"transcribe":62.108,"translate":null,"total":30.156},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.255,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":6.221,"vram_bytes":6476005376,"vram_gib":6.031,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5830082560,"vram_device_used_bytes":6476005376,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7396.0}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.3994,"chrf":null,"timing":{"mean_start":0.46925925925925827,"max_start":2.1000000000000014,"mean_end":0.6674074074074066,"max_end":2.6999999999999886,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":7,"vad_window_seconds":101.3,"windows_decoded":7,"generate_attempts":5,"fallback_windows":2},"asr_batch_size_used":4,"asr_load_seconds":1.772,"asr_decode_seconds":21.082,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":24.064,"audio_seconds":150.001,"realtime":{"transcribe":7.115,"translate":null,"total":6.233},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.23,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":23.834,"vram_bytes":7153385472,"vram_gib":6.662,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7153385472,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7396.0}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2713,"chrf":null,"timing":{"mean_start":0.49136363636363795,"max_start":2.260000000000005,"mean_end":0.9431818181818172,"max_end":3.3999999999999915,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":1,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":66.8,"windows_decoded":12,"generate_attempts":4,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.773,"asr_decode_seconds":4.692,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":7.831,"audio_seconds":150.016,"realtime":{"transcribe":31.975,"translate":null,"total":19.156},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.231,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.6,"vram_bytes":6484393984,"vram_gib":6.039,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5821693952,"vram_device_used_bytes":6484393984,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7396.0}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.5161,"chrf":null,"timing":{"mean_start":2.38,"max_start":4.799999999999997,"mean_end":0.5799999999999941,"max_end":1.299999999999983,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":5,"vad_window_seconds":21.7,"windows_decoded":5,"generate_attempts":7,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.843,"asr_decode_seconds":7.575,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":10.562,"audio_seconds":150.001,"realtime":{"transcribe":19.802,"translate":null,"total":14.202},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.224,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":10.338,"vram_bytes":6545211392,"vram_gib":6.096,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5882511360,"vram_device_used_bytes":6545211392,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7396.0}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2849,"chrf":null,"timing":{"mean_start":0.5257894736842079,"max_start":2.77,"mean_end":0.4833333333333326,"max_end":2.5900000000000034,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":9,"vad_window_seconds":130.9,"windows_decoded":9,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.744,"asr_decode_seconds":6.05,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":8.797,"audio_seconds":150.016,"realtime":{"transcribe":24.797,"translate":null,"total":17.054},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.198,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":8.598,"vram_bytes":6599737344,"vram_gib":6.146,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5953814528,"vram_device_used_bytes":6599737344,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7396.0}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8686,"chrf":null,"timing":{"mean_start":0.4238888888888874,"max_start":1.2899999999999991,"mean_end":0.31611111111111195,"max_end":1.3000000000000043,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":68.7,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.478,"asr_decode_seconds":5.0,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":7.441,"audio_seconds":150.016,"realtime":{"transcribe":30.002,"translate":null,"total":20.16},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.182,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.259,"vram_bytes":6568280064,"vram_gib":6.117,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5922357248,"vram_device_used_bytes":6568280064,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7396.0}},"cer_comparable":false}},"total":{"cer":0.3129,"chrf":null,"timing":{"mean_start":0.6022222222222214,"max_start":4.9,"mean_end":0.6657638888888877,"max_end":4.799999999999997,"matched":144,"unmatched":18},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":1,"shortened":2},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":50,"vad_window_seconds":436.3,"windows_decoded":50,"generate_attempts":24,"fallback_windows":4},"asr_batch_size_used":4,"asr_load_seconds":10.503,"asr_decode_seconds":47.543,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":12,"vocalizations_without_text":11,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.8571,"speech_false_drop_rate":0.2273}},"seconds":65.171,"audio_seconds":945.353,"realtime":{"transcribe":19.884,"translate":null,"total":14.506},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.321,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":63.85,"vram_bytes":7153385472,"vram_gib":6.662,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7153385472,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7396.0}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
