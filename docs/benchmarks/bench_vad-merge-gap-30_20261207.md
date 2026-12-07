===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T16:00:23+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 30 s, min speech 250 ms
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
best    0.336   n/a             60.0                      n/a               61.2                 6.34                          n/a

CER / chrF per clip
Clip                                   best
dbz-goku-vs-vegeta              0.275 / n/a
humanity-balloons-1937          0.544 / n/a
mr-thank-you-1936               0.267 / n/a
priest-of-darkness-fight-1936  1.903* / n/a
sisters-gion-1936               0.281 / n/a
sisters-gion-quiet-1936        0.890* / n/a
TOTAL                           0.336 / n/a
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 1.6 (derived: 24 min / measured total realtime factor 15.4, ASR only)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
dbz-goku-vs-vegeta              0.275   n/a             0.40/2.30           0.66/1.70         11     9.7    n/a   n/a  n/a  n/a
humanity-balloons-1937          0.544   n/a             0.71/1.70           0.58/2.00          0    25.1    n/a   n/a  n/a  n/a
mr-thank-you-1936               0.267   n/a            1.88/17.34          1.74/10.60          1     5.7    n/a   n/a  n/a  n/a
priest-of-darkness-fight-1936  1.903*   n/a             2.42/4.30           0.76/1.40          7     6.2    n/a   n/a  n/a  n/a
sisters-gion-1936               0.281   n/a             0.35/3.85           0.29/1.79          0     9.3    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.890*   n/a             0.42/1.29           0.43/2.32          0     5.3    n/a   n/a  n/a  n/a
TOTAL                           0.336   n/a            0.75/17.34          0.65/10.60         19    61.2    n/a   n/a  n/a  n/a

unmatched cues by cause
clip                           no VAD span  span, empty text  text, unmatched
dbz-goku-vs-vegeta                       9                 0                2
humanity-balloons-1937                   0                 0                0
mr-thank-you-1936                        0                 0                1
priest-of-darkness-fight-1936            7                 0                0
sisters-gion-1936                        0                 0                0
sisters-gion-quiet-1936                  0                 0                0
TOTAL                                   16                 0                3

ASR filter: segments dropped and shortened
clip                           dropped  shortened
dbz-goku-vs-vegeta                   0          0
humanity-balloons-1937               2          2
mr-thank-you-1936                    2          0
priest-of-darkness-fight-1936        0          1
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
dbz-goku-vs-vegeta                       4                57.4                4                  1                 0
humanity-balloons-1937                   5               121.3                5                  5                 1
mr-thank-you-1936                        4               110.3                4                  1                 0
priest-of-darkness-fight-1936            2                46.0                2                  2                 1
sisters-gion-1936                        5               147.0                5                  2                 0
sisters-gion-quiet-1936                  4                89.1                4                  1                 0
TOTAL                                   24               571.1               24                 12                 2

clip                                    step  time s  peak RSS MiB  VRAM GiB  
dbz-goku-vs-vegeta             extract_audio     0.2           n/a       n/a  
dbz-goku-vs-vegeta                transcribe     9.5          4170      6.04  
humanity-balloons-1937         extract_audio     0.2           n/a       n/a  
humanity-balloons-1937            transcribe    24.9          7115      6.34  
mr-thank-you-1936              extract_audio     0.2           n/a       n/a  
mr-thank-you-1936                 transcribe     5.5          8070      6.06  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe     6.0          8082      4.98  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe     9.1          8082      6.13  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe     5.1          8096      6.08  
TOTAL                          extract_audio     1.3           n/a       n/a  
TOTAL                             transcribe    60.0          8096      6.34  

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
dbz-goku-vs-vegeta               195.3         3.4           5.0           39.3           n/a      20.1
humanity-balloons-1937           150.0         1.7          22.2            6.7           n/a       6.0
mr-thank-you-1936                150.0         1.5           3.1           47.9           n/a      26.3
priest-of-darkness-fight-1936    150.0         1.6           3.5           42.3           n/a      24.4
sisters-gion-1936                150.0         1.7           6.4           23.5           n/a      16.1
sisters-gion-quiet-1936          150.0         1.5           2.7           54.6           n/a      28.4
TOTAL                            945.4        11.5          43.0           22.0           n/a      15.4

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   1.000      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.929      22       0.227

Results: benchmarks/results/founder-measure/20261207T143321Z/vad-merge-gap-30.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/vad-merge-gap-30-best/

result JSON (one line per preset):
{"timestamp":"2026-12-07T14:59:21+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":30.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:00:23+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.2748,"chrf":null,"timing":{"mean_start":0.3969230769230749,"max_start":2.299999999999983,"mean_end":0.6615384615384616,"max_end":1.6999999999999886,"matched":13,"unmatched":11},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":4,"vad_window_seconds":57.4,"windows_decoded":4,"generate_attempts":1,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":3.415,"asr_decode_seconds":4.966,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":8,"vocalizations_without_text":8,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":1.0,"speech_false_drop_rate":0.1875}},"seconds":9.699,"audio_seconds":195.303,"realtime":{"transcribe":39.329,"translate":null,"total":20.137},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.218,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":9.481,"vram_bytes":6490685440,"vram_gib":6.045,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5899288576,"vram_device_used_bytes":6490685440,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":4169.7}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.5444,"chrf":null,"timing":{"mean_start":0.7129629629629639,"max_start":1.6999999999999993,"mean_end":0.5814814814814805,"max_end":2.0,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":2,"shortened":2},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":5,"vad_window_seconds":121.3,"windows_decoded":5,"generate_attempts":5,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.657,"asr_decode_seconds":22.237,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":25.101,"audio_seconds":150.001,"realtime":{"transcribe":6.745,"translate":null,"total":5.976},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.235,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":24.866,"vram_bytes":6809452544,"vram_gib":6.342,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":6809452544,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7114.9}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2672,"chrf":null,"timing":{"mean_start":1.877826086956521,"max_start":17.340000000000003,"mean_end":1.7447826086956508,"max_end":10.599999999999994,"matched":23,"unmatched":1},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":2,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":4,"vad_window_seconds":110.3,"windows_decoded":4,"generate_attempts":1,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.545,"asr_decode_seconds":3.133,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":5.697,"audio_seconds":150.016,"realtime":{"transcribe":47.886,"translate":null,"total":26.332},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.214,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":5.483,"vram_bytes":6511656960,"vram_gib":6.064,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5899288576,"vram_device_used_bytes":6511656960,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8070.4}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.9032,"chrf":null,"timing":{"mean_start":2.419999999999999,"max_start":4.299999999999997,"mean_end":0.7560000000000002,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":2,"vad_window_seconds":46.0,"windows_decoded":2,"generate_attempts":2,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.639,"asr_decode_seconds":3.549,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":6.15,"audio_seconds":150.001,"realtime":{"transcribe":42.261,"translate":null,"total":24.392},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.196,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":5.954,"vram_bytes":5345640448,"vram_gib":4.979,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":4176995840,"vram_reserved_bytes":4733272064,"vram_device_used_bytes":5345640448,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8081.7}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2806,"chrf":null,"timing":{"mean_start":0.35280701754385935,"max_start":3.849999999999998,"mean_end":0.2903508771929817,"max_end":1.7899999999999991,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":5,"vad_window_seconds":147.0,"windows_decoded":5,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.709,"asr_decode_seconds":6.393,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":9.313,"audio_seconds":150.016,"realtime":{"transcribe":23.466,"translate":null,"total":16.108},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.225,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":9.088,"vram_bytes":6582960128,"vram_gib":6.131,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5970591744,"vram_device_used_bytes":6582960128,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8081.7}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8898,"chrf":null,"timing":{"mean_start":0.4227777777777793,"max_start":1.2900000000000063,"mean_end":0.4338888888888872,"max_end":2.3200000000000003,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":4,"vad_window_seconds":89.1,"windows_decoded":4,"generate_attempts":1,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.518,"asr_decode_seconds":2.748,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":5.288,"audio_seconds":150.016,"realtime":{"transcribe":54.598,"translate":null,"total":28.367},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.2,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":5.089,"vram_bytes":6524239872,"vram_gib":6.076,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5911871488,"vram_device_used_bytes":6524239872,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8096.2}},"cer_comparable":false}},"total":{"cer":0.3356,"chrf":null,"timing":{"mean_start":0.7511888111888111,"max_start":17.340000000000003,"mean_end":0.6473426573426564,"max_end":10.599999999999994,"matched":143,"unmatched":19},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":3},"asr_filter":{"dropped":4,"shortened":3},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":24,"vad_window_seconds":571.1,"windows_decoded":24,"generate_attempts":12,"fallback_windows":2},"asr_batch_size_used":4,"asr_load_seconds":11.483,"asr_decode_seconds":43.026,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":13,"vocalizations_without_text":13,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.9286,"speech_false_drop_rate":0.2273}},"seconds":61.248,"audio_seconds":945.353,"realtime":{"transcribe":21.972,"translate":null,"total":15.435},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.287,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":59.961,"vram_bytes":6809452544,"vram_gib":6.342,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":6809452544,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8096.2}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
