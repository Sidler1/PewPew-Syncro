===== PEWPEW BENCH REPORT =====
status: ok
commit: 86c5842-dirty
modified: docs/benchmarks/listening-sheet_20261215.md
date: 2026-12-15T12:36:15+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms, extra pass firered
mode: ASR only (no translation, no Ollama)
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.8-1-cachyos
Ollama: unknown

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3                n/a      1      4

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.310   n/a            155.4                      n/a              156.6                 6.68                          n/a

CER / chrF per clip
Clip                                   best
built-inakura-terraces          0.065 / n/a
dbz-goku-vs-vegeta              0.284 / n/a
humanity-balloons-1937          0.562 / n/a
mr-thank-you-1936               0.223 / n/a
priest-of-darkness-fight-1936  1.452* / n/a
sisters-gion-1936               0.293 / n/a
sisters-gion-quiet-1936        0.945* / n/a
TOTAL                           0.310 / n/a
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 3.7 (derived: 24 min / measured total realtime factor 6.4, ASR only)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
built-inakura-terraces          0.065   n/a             0.67/2.37           0.13/0.44          0     9.2    n/a   n/a  n/a  n/a
dbz-goku-vs-vegeta              0.284   n/a             0.47/1.70           0.36/1.38         10    78.1    n/a   n/a  n/a  n/a
humanity-balloons-1937          0.562   n/a             0.95/8.40           0.93/7.70          0    21.8    n/a   n/a  n/a  n/a
mr-thank-you-1936               0.223   n/a             0.69/5.85           0.95/5.15          2     8.2    n/a   n/a  n/a  n/a
priest-of-darkness-fight-1936  1.452*   n/a             1.86/4.40           0.84/1.40          6    18.8    n/a   n/a  n/a  n/a
sisters-gion-1936               0.293   n/a             0.60/4.87           0.61/4.59          0     9.2    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.945*   n/a             0.57/1.99           0.38/1.64          0    11.1    n/a   n/a  n/a  n/a
TOTAL                           0.310   n/a             0.71/8.40           0.65/7.70         18   156.6    n/a   n/a  n/a  n/a

unmatched cues by cause
clip                           no VAD span  span, empty text  text, unmatched
built-inakura-terraces                   0                 0                0
dbz-goku-vs-vegeta                       9                 0                1
humanity-balloons-1937                   0                 0                0
mr-thank-you-1936                        0                 0                2
priest-of-darkness-fight-1936            6                 0                0
sisters-gion-1936                        0                 0                0
sisters-gion-quiet-1936                  0                 0                0
TOTAL                                   15                 0                3

ASR filter: segments dropped and shortened
clip                           dropped  shortened
built-inakura-terraces               0          0
dbz-goku-vs-vegeta                   0          0
humanity-balloons-1937               0          1
mr-thank-you-1936                    2          0
priest-of-darkness-fight-1936        0          1
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                                2          2

ASR guards of the batched ctranslate2 path: spans dropped as silence and decoded again
clip                           silence_dropped  redecoded
built-inakura-terraces                       0          0
dbz-goku-vs-vegeta                           0          0
humanity-balloons-1937                       0          0
mr-thank-you-1936                            0          0
priest-of-darkness-fight-1936                0          0
sisters-gion-1936                            0          0
sisters-gion-quiet-1936                      0          0
TOTAL                                        0          0

ASR counts: VAD windows fed to Whisper; windows decoded, generate attempts and windows retried at temperature > 0 (transformers only, n/a with ctranslate2)
clip                           vad_windows  vad_window_seconds  windows_decoded  generate_attempts  fallback_windows
built-inakura-terraces                   8                39.1                8                  2                 0
dbz-goku-vs-vegeta                      10                40.8               10                  3                 0
humanity-balloons-1937                  11                94.2               11                  6                 1
mr-thank-you-1936                       13                61.7               13                  5                 1
priest-of-darkness-fight-1936            8                16.2                8                  2                 0
sisters-gion-1936                       10               124.6               10                  3                 0
sisters-gion-quiet-1936                 12                63.5               12                  3                 0
TOTAL                                   72               440.1               72                 24                 2

Extra speech pass: spans found, extra windows decoded and segments kept
clip                           extra_found  extra_spans  extra_segments
built-inakura-terraces                  15            1               0
dbz-goku-vs-vegeta                      46           26               1
humanity-balloons-1937                  43            4               1
mr-thank-you-1936                       34            2               0
priest-of-darkness-fight-1936           32           22               3
sisters-gion-1936                       55            1               0
sisters-gion-quiet-1936                 41            9               4
TOTAL                                  266           65               9

clip                                    step  time s  peak RSS MiB  VRAM GiB  
built-inakura-terraces         extract_audio     0.1           n/a       n/a  
built-inakura-terraces            transcribe     9.2          5080      5.95  
dbz-goku-vs-vegeta             extract_audio     0.2           n/a       n/a  
dbz-goku-vs-vegeta                transcribe    77.9          7076      6.68  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe    21.7          8096      6.66  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe     8.1          8096      6.05  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe    18.6          8132      6.65  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe     9.0          8132      6.15  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe    10.9          8132      6.12  
TOTAL                          extract_audio     1.2           n/a       n/a  
TOTAL                             transcribe   155.4          8132      6.68  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
built-inakura-terraces                 n/a     n/a         n/a       n/a         n/a       n/a           n/a
dbz-goku-vs-vegeta                     n/a     n/a         n/a       n/a         n/a       n/a           n/a
humanity-balloons-1937                 n/a     n/a         n/a       n/a         n/a       n/a           n/a
mr-thank-you-1936                      n/a     n/a         n/a       n/a         n/a       n/a           n/a
priest-of-darkness-fight-1936          n/a     n/a         n/a       n/a         n/a       n/a           n/a
sisters-gion-1936                      n/a     n/a         n/a       n/a         n/a       n/a           n/a
sisters-gion-quiet-1936                n/a     n/a         n/a       n/a         n/a       n/a           n/a
TOTAL                                  n/a     n/a         n/a       n/a         n/a       n/a           n/a

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                           audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
built-inakura-terraces            60.0         3.0           5.2           11.5           n/a       6.5
dbz-goku-vs-vegeta               195.3         1.5          74.5            2.6           n/a       2.5
humanity-balloons-1937           150.0         1.4          18.7            8.0           n/a       6.9
mr-thank-you-1936                150.0         1.5           5.0           29.8           n/a      18.2
priest-of-darkness-fight-1936    150.0         1.5          15.6            9.6           n/a       8.0
sisters-gion-1936                150.0         1.4           6.0           24.9           n/a      16.3
sisters-gion-quiet-1936          150.0         1.4           8.0           18.7           n/a      13.5
TOTAL                           1005.4        11.8         133.0            7.6           n/a       6.4

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   1.000      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.167
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.929      22       0.182

human reference clips (CER against the human Japanese subtitles, chrF against the human German subtitles); own totals, not part of the TOTAL above or of the baseline comparison
note: chrF against the human German translation is not comparable with the machine-reference baseline (freer translation, different segmentation)
clip                  scene    CER  chrF  time s
overlord-dialogue  dialogue  1.700   n/a     4.9
overlord-fight        fight  1.167   n/a     4.5
overlord-music        music  0.973   n/a     3.3
overlord-quiet        quiet  1.235   n/a     3.4
HUMAN TOTAL                  0.958   n/a    16.1

Results: benchmarks/results/founder-measure/20261215T110215Z/vad-extra-on.json
Subtitles: benchmarks/results/founder-measure/20261215T110215Z/vad-extra-on-best/

result JSON (one line per preset):
{"timestamp":"2026-12-15T11:33:21+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"vad_rescue_threshold":null,"vad_extra":"firered","ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"separation_model":"bandit-plus","asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"86c5842-dirty","modified":"docs/benchmarks/listening-sheet_20261215.md","date":"2026-12-15T12:36:15+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.8-1-cachyos","ollama":"unknown"},"clips":{"built-inakura-terraces":{"cer":0.0651,"chrf":null,"timing":{"mean_start":0.6650000000000005,"max_start":2.3699999999999974,"mean_end":0.13249999999999929,"max_end":0.4400000000000013,"matched":8,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":15,"extra_spans":1,"extra_segments":0},"asr_counts":{"vad_windows":8,"vad_window_seconds":39.1,"windows_decoded":8,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":3.047,"asr_decode_seconds":5.215,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":9.243,"audio_seconds":60.0,"realtime":{"transcribe":11.506,"translate":null,"total":6.492},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.088,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":9.155,"vram_bytes":6387924992,"vram_gib":5.949,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5790236672,"vram_device_used_bytes":6387924992,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5080.1}},"cer_comparable":true},"dbz-goku-vs-vegeta":{"cer":0.2838,"chrf":null,"timing":{"mean_start":0.46571428571428786,"max_start":1.7000000000000028,"mean_end":0.3571428571428576,"max_end":1.3799999999999955,"matched":14,"unmatched":10},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":46,"extra_spans":26,"extra_segments":1},"asr_counts":{"vad_windows":10,"vad_window_seconds":40.8,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.477,"asr_decode_seconds":74.472,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":8,"vocalizations_without_text":7,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":1.0,"speech_false_drop_rate":0.1875}},"seconds":78.104,"audio_seconds":195.303,"realtime":{"transcribe":2.623,"translate":null,"total":2.501},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.187,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":77.917,"vram_bytes":7168065536,"vram_gib":6.676,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6503268352,"vram_device_used_bytes":7168065536,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7075.7}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.5621,"chrf":null,"timing":{"mean_start":0.9499999999999997,"max_start":8.399999999999999,"mean_end":0.9333333333333328,"max_end":7.700000000000003,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":43,"extra_spans":4,"extra_segments":1},"asr_counts":{"vad_windows":11,"vad_window_seconds":94.2,"windows_decoded":11,"generate_attempts":6,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.443,"asr_decode_seconds":18.653,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":21.847,"audio_seconds":150.001,"realtime":{"transcribe":8.042,"translate":null,"total":6.866},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.176,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":21.671,"vram_bytes":7155482624,"vram_gib":6.664,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7155482624,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8095.9}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2227,"chrf":null,"timing":{"mean_start":0.6936363636363634,"max_start":5.850000000000001,"mean_end":0.9509090909090916,"max_end":5.150000000000006,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":2,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":34,"extra_spans":2,"extra_segments":0},"asr_counts":{"vad_windows":13,"vad_window_seconds":61.7,"windows_decoded":13,"generate_attempts":5,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.453,"asr_decode_seconds":5.036,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":8.238,"audio_seconds":150.016,"realtime":{"transcribe":29.789,"translate":null,"total":18.211},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.175,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":8.063,"vram_bytes":6492782592,"vram_gib":6.047,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5827985408,"vram_device_used_bytes":6492782592,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8096.3}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.4516,"chrf":null,"timing":{"mean_start":1.861666666666667,"max_start":4.400000000000006,"mean_end":0.8350000000000021,"max_end":1.4000000000000057,"matched":6,"unmatched":6},"unmatched_cues":{"no_vad_span":6,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":32,"extra_spans":22,"extra_segments":3},"asr_counts":{"vad_windows":8,"vad_window_seconds":16.2,"windows_decoded":8,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.507,"asr_decode_seconds":15.552,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":1,"speech_without_text":1,"vocalization_recall":0.8333,"speech_false_drop_rate":0.1667}},"seconds":18.794,"audio_seconds":150.001,"realtime":{"transcribe":9.645,"translate":null,"total":7.981},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.17,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":18.624,"vram_bytes":7138705408,"vram_gib":6.648,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7138705408,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8131.9}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2935,"chrf":null,"timing":{"mean_start":0.5970175438596497,"max_start":4.87,"mean_end":0.6064912280701752,"max_end":4.590000000000003,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":55,"extra_spans":1,"extra_segments":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":124.6,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.433,"asr_decode_seconds":6.026,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":9.208,"audio_seconds":150.016,"realtime":{"transcribe":24.896,"translate":null,"total":16.292},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.186,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":9.022,"vram_bytes":6603931648,"vram_gib":6.15,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5955911680,"vram_device_used_bytes":6603931648,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8131.9}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.9449,"chrf":null,"timing":{"mean_start":0.5683333333333339,"max_start":1.9899999999999949,"mean_end":0.3783333333333323,"max_end":1.6399999999999864,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":41,"extra_spans":9,"extra_segments":4},"asr_counts":{"vad_windows":12,"vad_window_seconds":63.5,"windows_decoded":12,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.392,"asr_decode_seconds":8.016,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":11.117,"audio_seconds":150.016,"realtime":{"transcribe":18.716,"translate":null,"total":13.494},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.173,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":10.944,"vram_bytes":6574571520,"vram_gib":6.123,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5926551552,"vram_device_used_bytes":6574571520,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8131.9}},"cer_comparable":false}},"total":{"cer":0.31,"chrf":null,"timing":{"mean_start":0.7117105263157899,"max_start":8.399999999999999,"mean_end":0.648486842105263,"max_end":7.700000000000003,"matched":152,"unmatched":18},"unmatched_cues":{"no_vad_span":15,"empty_span":0,"text_unmatched":3},"asr_filter":{"dropped":2,"shortened":2},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":266,"extra_spans":65,"extra_segments":9},"asr_counts":{"vad_windows":72,"vad_window_seconds":440.1,"windows_decoded":72,"generate_attempts":24,"fallback_windows":2},"asr_batch_size_used":4,"asr_load_seconds":11.751,"asr_decode_seconds":132.969,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":13,"vocalizations_without_text":12,"speech":22,"speech_dropped":4,"speech_without_text":4,"vocalization_recall":0.9286,"speech_false_drop_rate":0.1818}},"seconds":156.55,"audio_seconds":1005.353,"realtime":{"transcribe":7.561,"translate":null,"total":6.422},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.155,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":155.396,"vram_bytes":7168065536,"vram_gib":6.676,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6503268352,"vram_device_used_bytes":7168065536,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8131.9}}},"skipped":{},"failed":{},"over_limit":false,"offload":false,"human_reference":{"reference":"human","note":"note: chrF against the human German translation is not comparable with the machine-reference baseline (freer translation, different segmentation)","clips":{"overlord-dialogue":{"scene":"dialogue","cer":1.7,"chrf":null,"seconds":4.861,"over_limit":false,"offload":false},"overlord-fight":{"scene":"fight","cer":1.1667,"chrf":null,"seconds":4.524,"over_limit":false,"offload":false},"overlord-music":{"scene":"music","cer":0.9725,"chrf":null,"seconds":3.325,"over_limit":false,"offload":false},"overlord-quiet":{"scene":"quiet","cer":1.2353,"chrf":null,"seconds":3.391,"over_limit":false,"offload":false}},"total":{"cer":0.9576,"chrf":null,"seconds":16.101,"over_limit":false,"offload":false}}}
===== END REPORT =====
