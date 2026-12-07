===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T16:20:09+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: 0.40.21

Preset                ASR model                                           Translation model  Beams  Batch
best    openai/whisper-large-v3  hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS      1      4

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.000  52.4              n/a                     42.5               42.5                  n/a                         6.69

CER / chrF per clip
Clip                                    best
dbz-goku-vs-vegeta               0.000 / n/a
humanity-balloons-1937          0.000 / 47.4
mr-thank-you-1936               0.000 / 43.1
priest-of-darkness-fight-1936   0.000* / n/a
sisters-gion-1936               0.000 / 48.1
sisters-gion-quiet-1936        0.000* / 41.6
TOTAL                           0.000 / 52.4
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode unknown (derived: 24 min / measured total realtime factor unknown)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half  fb  req
dbz-goku-vs-vegeta              0.000   n/a             0.00/0.00           0.00/0.00          0     6.4      2     0   0    2
humanity-balloons-1937          0.000  47.4             0.00/0.00           0.00/0.00          0     7.7      2     0   0    2
mr-thank-you-1936               0.000  43.1             0.00/0.00           0.00/0.00          0     6.3      2     0   0    2
priest-of-darkness-fight-1936  0.000*   n/a             0.00/0.00           0.00/0.00          0     3.6      1     0   0    1
sisters-gion-1936               0.000  48.1             0.00/0.00           0.00/0.00          0    13.0      4     0   0    4
sisters-gion-quiet-1936        0.000*  41.6             0.00/0.00           0.00/0.00          0     5.6      2     0   0    2
TOTAL                           0.000  52.4             0.00/0.00           0.00/0.00          0    42.5     13     0   0   13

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
dbz-goku-vs-vegeta             translate     6.4           n/a      6.69  
humanity-balloons-1937         translate     7.7           n/a      6.69  
mr-thank-you-1936              translate     6.3           n/a      6.69  
priest-of-darkness-fight-1936  translate     3.6           n/a      6.69  
sisters-gion-1936              translate    13.0           n/a      6.69  
sisters-gion-quiet-1936        translate     5.6           n/a      6.69  
TOTAL                          translate    42.5           n/a      6.69  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
dbz-goku-vs-vegeta                     6.4     1.6         384       0.4         272       4.3          63.8
humanity-balloons-1937                 7.7     1.6         476       0.4         365       5.6          65.0
mr-thank-you-1936                      6.3     1.6         371       0.3         275       4.3          64.5
priest-of-darkness-fight-1936          3.6     1.6         171       0.2         108       1.8          60.9
sisters-gion-1936                     13.0     1.6         989       0.7         696      10.6          65.4
sisters-gion-quiet-1936                5.6     1.6         378       0.3         229       3.6          64.2
TOTAL                                 42.5     9.6        2769       2.3        1945      30.1          64.6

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

Results: benchmarks/results/founder-measure/20261207T143321Z/translate-12b-i1-IQ4_XS.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/translate-12b-i1-IQ4_XS-best/

result JSON (one line per preset):
{"timestamp":"2026-12-07T15:19:25+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":null,"glossary":false,"translate_only":true,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"hf.co/mradermacher/translategemma-12b-it-i1-GGUF:i1-IQ4_XS","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:20:09+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"0.40.21"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.0,"chrf":null,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":24,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.617,"prompt_tokens":384,"prompt_seconds":0.396,"output_tokens":272,"output_seconds":4.265,"output_tokens_per_second":63.78},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":null},"seconds":6.44,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":6.44,"vram_bytes":7179411127,"vram_gib":6.686,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":7179411127,"ollama_size_vram_bytes":7179411127,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.0,"chrf":47.41,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.628,"prompt_tokens":476,"prompt_seconds":0.368,"output_tokens":365,"output_seconds":5.615,"output_tokens_per_second":65.007},"vocalization":null,"seconds":7.68,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":7.68,"vram_bytes":7179411127,"vram_gib":6.686,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":7179411127,"ollama_size_vram_bytes":7179411127,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.0,"chrf":43.08,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":24,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.628,"prompt_tokens":371,"prompt_seconds":0.333,"output_tokens":275,"output_seconds":4.262,"output_tokens_per_second":64.529},"vocalization":null,"seconds":6.272,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":6.272,"vram_bytes":7179411127,"vram_gib":6.686,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":7179411127,"ollama_size_vram_bytes":7179411127,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":0.0,"chrf":null,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":12,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":1,"half_retries":0,"line_fallbacks":0,"requests":1},"translate_timing":{"load_seconds":1.581,"prompt_tokens":171,"prompt_seconds":0.2,"output_tokens":108,"output_seconds":1.774,"output_tokens_per_second":60.896},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":null},"seconds":3.564,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":3.564,"vram_bytes":7179411127,"vram_gib":6.686,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":7179411127,"ollama_size_vram_bytes":7179411127,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.0,"chrf":48.07,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":4,"half_retries":0,"line_fallbacks":0,"requests":4},"translate_timing":{"load_seconds":1.572,"prompt_tokens":989,"prompt_seconds":0.65,"output_tokens":696,"output_seconds":10.634,"output_tokens_per_second":65.449},"vocalization":null,"seconds":13.0,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":13.0,"vram_bytes":7179411127,"vram_gib":6.686,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":7179411127,"ollama_size_vram_bytes":7179411127,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.0,"chrf":41.63,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.607,"prompt_tokens":378,"prompt_seconds":0.331,"output_tokens":229,"output_seconds":3.568,"output_tokens_per_second":64.179},"vocalization":null,"seconds":5.562,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":5.562,"vram_bytes":7179411127,"vram_gib":6.686,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":7179411127,"ollama_size_vram_bytes":7179411127,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false}},"total":{"cer":0.0,"chrf":52.43,"timing":{"mean_start":0.0,"max_start":0.0,"mean_end":0.0,"max_end":0.0,"matched":162,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":null,"vad_window_seconds":null,"windows_decoded":null,"generate_attempts":null,"fallback_windows":null},"asr_batch_size_used":null,"asr_load_seconds":null,"asr_decode_seconds":null,"translate":{"batches":13,"half_retries":0,"line_fallbacks":0,"requests":13},"translate_timing":{"load_seconds":9.633,"prompt_tokens":2769,"prompt_seconds":2.279,"output_tokens":1945,"output_seconds":30.117,"output_tokens_per_second":64.581},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":null},"seconds":42.518,"audio_seconds":null,"realtime":{"transcribe":null,"translate":null,"total":null},"over_limit":false,"offload":false,"steps":{"translate":{"seconds":42.518,"vram_bytes":7179411127,"vram_gib":6.686,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":7179411127,"ollama_size_vram_bytes":7179411127,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
