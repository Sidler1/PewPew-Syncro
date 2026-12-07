===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T15:58:08+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), min speech 250 ms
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
best    0.378   n/a            108.8                      n/a              110.2                 6.42                          n/a

CER / chrF per clip
Clip                                   best
dbz-goku-vs-vegeta              0.369 / n/a
humanity-balloons-1937          0.565 / n/a
mr-thank-you-1936               0.291 / n/a
priest-of-darkness-fight-1936  1.000* / n/a
sisters-gion-1936               0.325 / n/a
sisters-gion-quiet-1936        0.894* / n/a
TOTAL                           0.378 / n/a
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 2.8 (derived: 24 min / measured total realtime factor 8.6, ASR only)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
dbz-goku-vs-vegeta              0.369   n/a             0.39/2.30           0.41/1.70          9    20.4    n/a   n/a  n/a  n/a
humanity-balloons-1937          0.565   n/a             0.58/1.70           0.53/2.40          0    27.3    n/a   n/a  n/a  n/a
mr-thank-you-1936               0.291   n/a             0.46/2.15           0.64/3.35          1    12.3    n/a   n/a  n/a  n/a
priest-of-darkness-fight-1936  1.000*   n/a             2.42/4.30           0.74/1.40          7     8.0    n/a   n/a  n/a  n/a
sisters-gion-1936               0.325   n/a             0.11/0.90           0.15/1.71          0    23.0    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.894*   n/a             0.54/1.99           0.35/1.64          0    19.2    n/a   n/a  n/a  n/a
TOTAL                           0.378   n/a             0.42/4.30           0.37/3.35         17   110.2    n/a   n/a  n/a  n/a

unmatched cues by cause
clip                           no VAD span  span, empty text  text, unmatched
dbz-goku-vs-vegeta                       9                 0                0
humanity-balloons-1937                   0                 0                0
mr-thank-you-1936                        0                 1                0
priest-of-darkness-fight-1936            7                 0                0
sisters-gion-1936                        0                 0                0
sisters-gion-quiet-1936                  0                 0                0
TOTAL                                   16                 1                0

ASR filter: segments dropped and shortened
clip                           dropped  shortened
dbz-goku-vs-vegeta                   0          0
humanity-balloons-1937               1          2
mr-thank-you-1936                    1          0
priest-of-darkness-fight-1936        2          1
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                                4          3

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
dbz-goku-vs-vegeta                      25                30.9               25                 12                 1
humanity-balloons-1937                  45                78.2               45                 17                 1
mr-thank-you-1936                       37                49.1               37                 10                 0
priest-of-darkness-fight-1936           16                12.2               16                  4                 0
sisters-gion-1936                       68                93.6               68                 18                 1
sisters-gion-quiet-1936                 35                51.5               35                 10                 1
TOTAL                                  226               315.5              226                 71                 4

clip                                    step  time s  peak RSS MiB  VRAM GiB  
dbz-goku-vs-vegeta             extract_audio     0.2           n/a       n/a  
dbz-goku-vs-vegeta                transcribe    20.1          5523      5.93  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe    27.1          7981      6.42  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe    12.1          8923      5.95  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe     7.7          8926      5.94  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe    22.8          8926      5.97  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe    19.0          8927      5.97  
TOTAL                          extract_audio     1.4           n/a       n/a  
TOTAL                             transcribe   108.8          8927      6.42  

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
dbz-goku-vs-vegeta               195.3         4.4          12.4           15.8           n/a       9.6
humanity-balloons-1937           150.0         2.0          24.2            6.2           n/a       5.5
mr-thank-you-1936                150.0         1.6           8.6           17.5           n/a      12.2
priest-of-darkness-fight-1936    150.0         2.1           4.6           32.3           n/a      18.8
sisters-gion-1936                150.0         2.4          19.3            7.8           n/a       6.5
sisters-gion-quiet-1936          150.0         2.2          15.7            9.5           n/a       7.8
TOTAL                            945.4        14.8          84.9           11.1           n/a       8.6

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   0.875      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.857      22       0.227

Results: benchmarks/results/founder-measure/20261207T143321Z/vad-merge-gap-0.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/vad-merge-gap-0-best/

result JSON (one line per preset):
{"timestamp":"2026-12-07T14:56:15+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":0.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T15:58:08+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3694,"chrf":null,"timing":{"mean_start":0.3866666666666659,"max_start":2.299999999999983,"mean_end":0.4066666666666688,"max_end":1.700000000000017,"matched":15,"unmatched":9},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":25,"vad_window_seconds":30.9,"windows_decoded":25,"generate_attempts":12,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":4.426,"asr_decode_seconds":12.391,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":7,"vocalizations_without_text":6,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":0.875,"speech_false_drop_rate":0.1875}},"seconds":20.366,"audio_seconds":195.303,"realtime":{"transcribe":15.762,"translate":null,"total":9.59},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.236,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":20.13,"vram_bytes":6366953472,"vram_gib":5.93,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5771362304,"vram_device_used_bytes":6366953472,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5523.0}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.5651,"chrf":null,"timing":{"mean_start":0.5811111111111109,"max_start":1.6999999999999993,"mean_end":0.5274074074074084,"max_end":2.3999999999999986,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":1,"shortened":2},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":45,"vad_window_seconds":78.2,"windows_decoded":45,"generate_attempts":17,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":2.011,"asr_decode_seconds":24.177,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":27.321,"audio_seconds":150.001,"realtime":{"transcribe":6.204,"translate":null,"total":5.49},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.212,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":27.109,"vram_bytes":6889144320,"vram_gib":6.416,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6259998720,"vram_device_used_bytes":6889144320,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7980.8}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2915,"chrf":null,"timing":{"mean_start":0.46086956521739153,"max_start":2.1500000000000057,"mean_end":0.6391304347826082,"max_end":3.3500000000000085,"matched":23,"unmatched":1},"unmatched_cues":{"no_vad_span":0,"empty_span":1,"text_unmatched":0},"asr_filter":{"dropped":1,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":37,"vad_window_seconds":49.1,"windows_decoded":37,"generate_attempts":10,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.631,"asr_decode_seconds":8.596,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":12.274,"audio_seconds":150.016,"realtime":{"transcribe":17.453,"translate":null,"total":12.223},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.221,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":12.053,"vram_bytes":6385827840,"vram_gib":5.947,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5756682240,"vram_device_used_bytes":6385827840,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8922.7}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.0,"chrf":null,"timing":{"mean_start":2.419999999999999,"max_start":4.299999999999997,"mean_end":0.7400000000000034,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":2,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":16,"vad_window_seconds":12.2,"windows_decoded":16,"generate_attempts":4,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":2.097,"asr_decode_seconds":4.648,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":7.972,"audio_seconds":150.001,"realtime":{"transcribe":32.269,"translate":null,"total":18.817},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.237,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.734,"vram_bytes":6373244928,"vram_gib":5.936,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5760876544,"vram_device_used_bytes":6373244928,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8926.1}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.3252,"chrf":null,"timing":{"mean_start":0.11385964912280612,"max_start":0.9000000000000057,"mean_end":0.1528070175438584,"max_end":1.710000000000008,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":68,"vad_window_seconds":93.6,"windows_decoded":68,"generate_attempts":18,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":2.385,"asr_decode_seconds":19.343,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":23.043,"audio_seconds":150.016,"realtime":{"transcribe":7.756,"translate":null,"total":6.51},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.241,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":22.802,"vram_bytes":6408896512,"vram_gib":5.969,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5779750912,"vram_device_used_bytes":6408896512,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8926.4}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8941,"chrf":null,"timing":{"mean_start":0.5394444444444447,"max_start":1.9899999999999949,"mean_end":0.34833333333333155,"max_end":1.6399999999999864,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":35,"vad_window_seconds":51.5,"windows_decoded":35,"generate_attempts":10,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":2.213,"asr_decode_seconds":15.746,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":19.179,"audio_seconds":150.016,"realtime":{"transcribe":9.527,"translate":null,"total":7.822},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.215,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":18.964,"vram_bytes":6408896512,"vram_gib":5.969,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5779750912,"vram_device_used_bytes":6408896512,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8926.8}},"cer_comparable":false}},"total":{"cer":0.3775,"chrf":null,"timing":{"mean_start":0.41648275862068923,"max_start":4.299999999999997,"mean_end":0.37048275862068936,"max_end":3.3500000000000085,"matched":145,"unmatched":17},"unmatched_cues":{"no_vad_span":16,"empty_span":1,"text_unmatched":0},"asr_filter":{"dropped":4,"shortened":3},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":226,"vad_window_seconds":315.5,"windows_decoded":226,"generate_attempts":71,"fallback_windows":4},"asr_batch_size_used":4,"asr_load_seconds":14.764,"asr_decode_seconds":84.901,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":12,"vocalizations_without_text":11,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.8571,"speech_false_drop_rate":0.2273}},"seconds":110.155,"audio_seconds":945.353,"realtime":{"transcribe":11.135,"translate":null,"total":8.582},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.363,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":108.792,"vram_bytes":6889144320,"vram_gib":6.416,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6259998720,"vram_device_used_bytes":6889144320,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8926.8}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
