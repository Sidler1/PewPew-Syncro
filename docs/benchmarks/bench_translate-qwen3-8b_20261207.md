===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T16:10:15+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: 0.40.21

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3           qwen3:8b      1      4

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.000  51.4              n/a                     32.1               32.1                  n/a                         5.20

CER / chrF per clip
Clip                                    best
dbz-goku-vs-vegeta               0.000 / n/a
humanity-balloons-1937          0.000 / 43.3
mr-thank-you-1936               0.000 / 44.2
priest-of-darkness-fight-1936   0.000* / n/a
sisters-gion-1936               0.000 / 46.1
sisters-gion-quiet-1936        0.000* / 38.4
TOTAL                           0.000 / 51.4
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode unknown (derived: 24 min / measured total realtime factor unknown)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half  fb  req
dbz-goku-vs-vegeta              0.000   n/a             0.00/0.00           0.00/0.00          0     4.8      2     0   0    2
humanity-balloons-1937          0.000  43.3             0.00/0.00           0.00/0.00          0     5.9      2     0   0    2
mr-thank-you-1936               0.000  44.2             0.00/0.00           0.00/0.00          0     4.7      2     0   0    2
priest-of-darkness-fight-1936  0.000*   n/a             0.00/0.00           0.00/0.00          0     2.7      1     0   0    1
sisters-gion-1936               0.000  46.1             0.00/0.00           0.00/0.00          0     9.8      4     0   0    4
sisters-gion-quiet-1936        0.000*  38.4             0.00/0.00           0.00/0.00          0     4.2      2     0   0    2
TOTAL                           0.000  51.4             0.00/0.00           0.00/0.00          0    32.1     13     0   0   13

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
dbz-goku-vs-vegeta             translate     4.8           n/a      5.20  
humanity-balloons-1937         translate     5.9           n/a      5.20  
mr-thank-you-1936              translate     4.7           n/a      5.20  
priest-of-darkness-fight-1936  translate     2.7           n/a      5.20  
sisters-gion-1936              translate     9.8           n/a      5.20  
sisters-gion-quiet-1936        translate     4.2           n/a      5.20  
TOTAL                          translate    32.1           n/a      5.20  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
dbz-goku-vs-vegeta                     4.8     1.5         486       0.3         269       3.0          88.2
humanity-balloons-1937                 5.9     1.5         595       0.3         365       4.1          89.0
mr-thank-you-1936                      4.7     1.3         465       0.3         269       3.1          88.1
priest-of-darkness-fight-1936          2.7     1.3         211       0.2         102       1.2          82.8
sisters-gion-1936                      9.8     1.3        1212       0.5         714       7.9          90.2
sisters-gion-quiet-1936                4.2     1.2         460       0.3         234       2.7          87.8
TOTAL                                 32.1     8.2        3429       1.7        1953      22.0          88.7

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

Results: benchmarks/results/founder-measure/20261207T143321Z/translate-qwen3-8b.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/translate-qwen3-8b-best/

result JSON (one line per preset):
{"timestamp":"2026-12-07T15:09:42+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3:8b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":null,"glossary":false,"translate_only":true,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3:8b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:10:15+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"0.40.21"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.0,"chrf":null,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":24,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.454,"prompt_tokens":486,"prompt_seconds":0.287,"output_tokens":269,"output_seconds":3.049,"output_tokens_per_second":88.213},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":null},"seconds":4.839,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":4.839,"vram_bytes":5586592726,"vram_gib":5.203,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5586592726,"ollama_size_vram_bytes":5586592726,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.0,"chrf":43.33,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.476,"prompt_tokens":595,"prompt_seconds":0.3,"output_tokens":365,"output_seconds":4.103,"output_tokens_per_second":88.955},"vocalization":null,"seconds":5.907,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":5.907,"vram_bytes":5586592726,"vram_gib":5.203,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5586592726,"ollama_size_vram_bytes":5586592726,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.0,"chrf":44.21,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":24,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.346,"prompt_tokens":465,"prompt_seconds":0.26,"output_tokens":269,"output_seconds":3.052,"output_tokens_per_second":88.133},"vocalization":null,"seconds":4.688,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":4.688,"vram_bytes":5586592726,"vram_gib":5.203,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5586592726,"ollama_size_vram_bytes":5586592726,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":0.0,"chrf":null,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":12,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":1,"half_retries":0,"line_fallbacks":0,"requests":1},"translate_timing":{"load_seconds":1.33,"prompt_tokens":211,"prompt_seconds":0.174,"output_tokens":102,"output_seconds":1.232,"output_tokens_per_second":82.797},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":null},"seconds":2.745,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":2.745,"vram_bytes":5586592726,"vram_gib":5.203,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5586592726,"ollama_size_vram_bytes":5586592726,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.0,"chrf":46.08,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":4,"half_retries":0,"line_fallbacks":0,"requests":4},"translate_timing":{"load_seconds":1.321,"prompt_tokens":1212,"prompt_seconds":0.457,"output_tokens":714,"output_seconds":7.915,"output_tokens_per_second":90.211},"vocalization":null,"seconds":9.757,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":9.757,"vram_bytes":5586592726,"vram_gib":5.203,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5586592726,"ollama_size_vram_bytes":5586592726,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.0,"chrf":38.36,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.247,"prompt_tokens":460,"prompt_seconds":0.258,"output_tokens":234,"output_seconds":2.664,"output_tokens_per_second":87.843},"vocalization":null,"seconds":4.203,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":4.203,"vram_bytes":5586592726,"vram_gib":5.203,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5586592726,"ollama_size_vram_bytes":5586592726,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false}},"total":{"cer":0.0,"chrf":51.36,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":162,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":13,"half_retries":0,"line_fallbacks":0,"requests":13},"translate_timing":{"load_seconds":8.174,"prompt_tokens":3429,"prompt_seconds":1.737,"output_tokens":1953,"output_seconds":22.015,"output_tokens_per_second":88.711},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":null},"seconds":32.138,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":32.138,"vram_bytes":5586592726,"vram_gib":5.203,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5586592726,"ollama_size_vram_bytes":5586592726,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
