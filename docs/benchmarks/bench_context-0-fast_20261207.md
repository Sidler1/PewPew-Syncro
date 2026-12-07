===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T16:23:12+01:00
presets: fast
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: 0.40.21

Preset                      ASR model  Translation model  Beams  Batch
fast    openai/whisper-large-v3-turbo  translategemma:4b      1      8

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
fast    0.000  51.8              n/a                     27.0               27.0                  n/a                         2.68

CER / chrF per clip
Clip                                    fast
dbz-goku-vs-vegeta               0.000 / n/a
humanity-balloons-1937          0.000 / 39.6
mr-thank-you-1936               0.000 / 44.3
priest-of-darkness-fight-1936   0.000* / n/a
sisters-gion-1936               0.000 / 48.4
sisters-gion-quiet-1936        0.000* / 41.1
TOTAL                           0.000 / 51.8
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

fast: minutes per 24-min episode unknown (derived: 24 min / measured total realtime factor unknown)

preset: fast
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half  fb  req
dbz-goku-vs-vegeta              0.000   n/a             0.00/0.00           0.00/0.00          0     4.1      2     0   0    2
humanity-balloons-1937          0.000  39.6             0.00/0.00           0.00/0.00          0     4.8      2     0   0    2
mr-thank-you-1936               0.000  44.3             0.00/0.00           0.00/0.00          0     4.0      2     0   0    2
priest-of-darkness-fight-1936  0.000*   n/a             0.00/0.00           0.00/0.00          0     2.6      1     0   0    1
sisters-gion-1936               0.000  48.4             0.00/0.00           0.00/0.00          0     7.7      4     0   0    4
sisters-gion-quiet-1936        0.000*  41.1             0.00/0.00           0.00/0.00          0     3.8      2     0   0    2
TOTAL                           0.000  51.8             0.00/0.00           0.00/0.00          0    27.0     13     0   0   13

unmatched cues by cause
clip                           no VAD span  span, empty text  text, unmatched
dbz-goku-vs-vegeta                       0                 0                0
humanity-balloons-1937                   0                 0                0
mr-thank-you-1936                        0                 0                0
priest-of-darkness-fight-1936            0                 0                0
sisters-gion-1936                        0                 0                0
sisters-gion-quiet-1936                  0                 0                0
TOTAL                                    0                 0                0

ASR filter: segments dropped and shortened
clip                           dropped  shortened
dbz-goku-vs-vegeta                   0          0
humanity-balloons-1937               0          0
mr-thank-you-1936                    0          0
priest-of-darkness-fight-1936        0          0
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                                0          0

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
dbz-goku-vs-vegeta                     n/a                 n/a              n/a                n/a               n/a
humanity-balloons-1937                 n/a                 n/a              n/a                n/a               n/a
mr-thank-you-1936                      n/a                 n/a              n/a                n/a               n/a
priest-of-darkness-fight-1936          n/a                 n/a              n/a                n/a               n/a
sisters-gion-1936                      n/a                 n/a              n/a                n/a               n/a
sisters-gion-quiet-1936                n/a                 n/a              n/a                n/a               n/a
TOTAL                                  n/a                 n/a              n/a                n/a               n/a

clip                                step  time s  peak RSS MiB  VRAM GiB  
dbz-goku-vs-vegeta             translate     4.1           n/a      2.68  
humanity-balloons-1937         translate     4.8           n/a      2.68  
mr-thank-you-1936              translate     4.0           n/a      2.68  
priest-of-darkness-fight-1936  translate     2.6           n/a      2.68  
sisters-gion-1936              translate     7.7           n/a      2.68  
sisters-gion-quiet-1936        translate     3.8           n/a      2.68  
TOTAL                          translate    27.0           n/a      2.68  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
dbz-goku-vs-vegeta                     4.1     1.5         386       0.2         263       2.3         112.3
humanity-balloons-1937                 4.8     1.5         478       0.2         356       3.1         115.6
mr-thank-you-1936                      4.0     1.5         373       0.2         262       2.3         113.1
priest-of-darkness-fight-1936          2.6     1.5         172       0.1          93       1.0          94.6
sisters-gion-1936                      7.7     1.5         993       0.3         691       5.7         120.8
sisters-gion-quiet-1936                3.8     1.5         380       0.2         222       2.0         109.4
TOTAL                                 27.0     9.1        2782       1.2        1887      16.5         114.6

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                           audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
dbz-goku-vs-vegeta             unknown     unknown       unknown        unknown       unknown   unknown
humanity-balloons-1937         unknown     unknown       unknown        unknown       unknown   unknown
mr-thank-you-1936              unknown     unknown       unknown        unknown       unknown   unknown
priest-of-darkness-fight-1936  unknown     unknown       unknown        unknown       unknown   unknown
sisters-gion-1936              unknown     unknown       unknown        unknown       unknown   unknown
sisters-gion-quiet-1936        unknown     unknown       unknown        unknown       unknown   unknown
TOTAL                          unknown     unknown       unknown        unknown       unknown   unknown

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
TOTAL                          reference             14   0.714      22       0.000

Results: benchmarks/results/founder-measure/20261207T143321Z/context-0-fast.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/context-0-fast-fast/

result JSON (one line per preset):
{"timestamp":"2026-12-07T15:22:43+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"fast","asr_model":"openai/whisper-large-v3-turbo","asr_num_beams":1,"asr_batch_size":8,"translation_model":"translategemma:4b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":null,"glossary":false,"translate_only":true,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"translategemma:4b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:23:12+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"0.40.21"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.0,"chrf":null,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":24,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.52,"prompt_tokens":386,"prompt_seconds":0.169,"output_tokens":263,"output_seconds":2.343,"output_tokens_per_second":112.254},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":null},"seconds":4.076,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":4.076,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.0,"chrf":39.56,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.531,"prompt_tokens":478,"prompt_seconds":0.191,"output_tokens":356,"output_seconds":3.079,"output_tokens_per_second":115.622},"vocalization":null,"seconds":4.843,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":4.843,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.0,"chrf":44.26,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":24,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.516,"prompt_tokens":373,"prompt_seconds":0.171,"output_tokens":262,"output_seconds":2.316,"output_tokens_per_second":113.104},"vocalization":null,"seconds":4.031,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":4.031,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":0.0,"chrf":null,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":12,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":1,"half_retries":0,"line_fallbacks":0,"requests":1},"translate_timing":{"load_seconds":1.49,"prompt_tokens":172,"prompt_seconds":0.109,"output_tokens":93,"output_seconds":0.983,"output_tokens_per_second":94.643},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":null},"seconds":2.595,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":2.595,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.0,"chrf":48.4,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":4,"half_retries":0,"line_fallbacks":0,"requests":4},"translate_timing":{"load_seconds":1.522,"prompt_tokens":993,"prompt_seconds":0.334,"output_tokens":691,"output_seconds":5.722,"output_tokens_per_second":120.755},"vocalization":null,"seconds":7.679,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":7.679,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.0,"chrf":41.12,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.52,"prompt_tokens":380,"prompt_seconds":0.183,"output_tokens":222,"output_seconds":2.03,"output_tokens_per_second":109.383},"vocalization":null,"seconds":3.773,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":3.773,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false}},"total":{"cer":0.0,"chrf":51.77,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":162,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":13,"half_retries":0,"line_fallbacks":0,"requests":13},"translate_timing":{"load_seconds":9.1,"prompt_tokens":2782,"prompt_seconds":1.156,"output_tokens":1887,"output_seconds":16.473,"output_tokens_per_second":114.552},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":null},"seconds":26.997,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":26.997,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
