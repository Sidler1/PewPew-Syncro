===== PEWPEW BENCH REPORT =====
status: ok
commit: 86c5842-dirty
modified: docs/benchmarks/listening-sheet_20261215.md
date: 2026-12-15T12:28:36+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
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
best    0.315   n/a             90.2                      n/a               91.3                12.80                          n/a

CER / chrF per clip
Clip                                   best
built-inakura-terraces          0.065 / n/a
dbz-goku-vs-vegeta              0.347 / n/a
humanity-balloons-1937          0.556 / n/a
mr-thank-you-1936               0.198 / n/a
priest-of-darkness-fight-1936  1.403* / n/a
sisters-gion-1936               0.293 / n/a
sisters-gion-quiet-1936        0.869* / n/a
TOTAL                           0.315 / n/a
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 2.2 (derived: 24 min / measured total realtime factor 11.0, ASR only)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
built-inakura-terraces          0.065   n/a             0.72/2.33           0.27/0.66          0    10.2    n/a   n/a  n/a  n/a
dbz-goku-vs-vegeta              0.347   n/a             0.38/1.58           0.52/2.14         10     7.0    n/a   n/a  n/a  n/a
humanity-balloons-1937          0.556   n/a             0.88/5.55           1.14/9.86          1    35.9    n/a   n/a  n/a  n/a
mr-thank-you-1936               0.198   n/a             0.71/5.85           0.84/4.81          1     8.3    n/a   n/a  n/a  n/a
priest-of-darkness-fight-1936  1.403*   n/a             2.20/4.30           0.99/1.96          7     5.8    n/a   n/a  n/a  n/a
sisters-gion-1936               0.293   n/a             0.56/4.87           0.67/4.41          0    13.1    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.869*   n/a             0.51/1.99           0.64/2.02          1    11.0    n/a   n/a  n/a  n/a
TOTAL                           0.315   n/a             0.68/5.85           0.75/9.86         20    91.3    n/a   n/a  n/a  n/a

unmatched cues by cause
clip                           no VAD span  span, empty text  text, unmatched
built-inakura-terraces                   0                 0                0
dbz-goku-vs-vegeta                       9                 0                1
humanity-balloons-1937                   0                 0                1
mr-thank-you-1936                        0                 0                1
priest-of-darkness-fight-1936            7                 0                0
sisters-gion-1936                        0                 0                0
sisters-gion-quiet-1936                  0                 0                1
TOTAL                                   16                 0                4

ASR filter: segments dropped and shortened
clip                           dropped  shortened
built-inakura-terraces               0          0
dbz-goku-vs-vegeta                   0          0
humanity-balloons-1937               0          1
mr-thank-you-1936                    1          1
priest-of-darkness-fight-1936        0          1
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                                1          3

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

clip                                    step  time s  peak RSS MiB  VRAM GiB         
built-inakura-terraces         extract_audio     0.1           n/a       n/a         
built-inakura-terraces            transcribe    10.1          5349      6.18         
dbz-goku-vs-vegeta             extract_audio     0.2           n/a       n/a         
dbz-goku-vs-vegeta                transcribe     6.9          7498      6.21         
humanity-balloons-1937         extract_audio     0.2           n/a       n/a         
humanity-balloons-1937            transcribe    35.8         10106     12.80  !! >8GB
mr-thank-you-1936              extract_audio     0.2           n/a       n/a         
mr-thank-you-1936                 transcribe     8.1         12428      6.40         
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a         
priest-of-darkness-fight-1936     transcribe     5.6         12428      6.41         
sisters-gion-1936              extract_audio     0.2           n/a       n/a         
sisters-gion-1936                 transcribe    12.9         12428      8.54  !! >8GB
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a         
sisters-gion-quiet-1936           transcribe    10.8         12428      8.06  !! >8GB
TOTAL                          extract_audio     1.1           n/a       n/a         
TOTAL                             transcribe    90.2         12428     12.80  !! >8GB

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
built-inakura-terraces            60.0         3.2           6.4            9.4           n/a       5.9
dbz-goku-vs-vegeta               195.3         1.4           4.4           44.0           n/a      27.7
humanity-balloons-1937           150.0         1.4          33.5            4.5           n/a       4.2
mr-thank-you-1936                150.0         1.3           6.0           25.2           n/a      18.1
priest-of-darkness-fight-1936    150.0         1.3           3.5           42.7           n/a      25.7
sisters-gion-1936                150.0         1.3          10.7           14.0           n/a      11.4
sisters-gion-quiet-1936          150.0         1.3           8.6           17.4           n/a      13.7
TOTAL                           1005.4        11.3          73.1           13.7           n/a      11.0

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   1.000      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.929      22       0.227

human reference clips (CER against the human Japanese subtitles, chrF against the human German subtitles); own totals, not part of the TOTAL above or of the baseline comparison
note: chrF against the human German translation is not comparable with the machine-reference baseline (freer translation, different segmentation)
clip                  scene    CER  chrF  time s
overlord-dialogue  dialogue  1.700   n/a     5.0
overlord-fight        fight  1.167   n/a     3.8
overlord-music        music  0.968   n/a     3.8
overlord-quiet        quiet  1.137   n/a     3.3
HUMAN TOTAL                  0.958   n/a    15.9

Warning: a step used more than 8 GiB of VRAM.
Results: benchmarks/results/founder-measure/20261215T110215Z/split-on-run1.json
Subtitles: benchmarks/results/founder-measure/20261215T110215Z/split-on-run1-best/

result JSON (one line per preset):
{"timestamp":"2026-12-15T11:26:47+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":true,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"vad_rescue_threshold":null,"vad_extra":null,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"separation_model":"bandit-plus","asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"86c5842-dirty","modified":"docs/benchmarks/listening-sheet_20261215.md","date":"2026-12-15T12:28:36+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.8-1-cachyos","ollama":"unknown"},"clips":{"built-inakura-terraces":{"cer":0.0651,"chrf":null,"timing":{"mean_start":0.7224999999999997,"max_start":2.3299999999999983,"mean_end":0.2725000000000015,"max_end":0.6600000000000001,"matched":8,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":8,"vad_window_seconds":39.1,"windows_decoded":8,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":3.197,"asr_decode_seconds":6.402,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":10.183,"audio_seconds":60.0,"realtime":{"transcribe":9.372,"translate":null,"total":5.892},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.094,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":10.089,"vram_bytes":6635388928,"vram_gib":6.18,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5206373376,"vram_reserved_bytes":6010437632,"vram_device_used_bytes":6635388928,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5348.6}},"cer_comparable":true},"dbz-goku-vs-vegeta":{"cer":0.3468,"chrf":null,"timing":{"mean_start":0.38428571428571534,"max_start":1.5800000000000125,"mean_end":0.5200000000000028,"max_end":2.1400000000000006,"matched":14,"unmatched":10},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":40.8,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.445,"asr_decode_seconds":4.439,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":8,"vocalizations_without_text":7,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":1.0,"speech_false_drop_rate":0.1875}},"seconds":7.047,"audio_seconds":195.303,"realtime":{"transcribe":44.002,"translate":null,"total":27.715},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.179,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":6.868,"vram_bytes":6673137664,"vram_gib":6.215,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5206373376,"vram_reserved_bytes":6048186368,"vram_device_used_bytes":6673137664,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7498.2}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.5562,"chrf":null,"timing":{"mean_start":0.8773076923076921,"max_start":5.549999999999997,"mean_end":1.136153846153846,"max_end":9.859999999999985,"matched":26,"unmatched":1},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":11,"vad_window_seconds":94.2,"windows_decoded":11,"generate_attempts":6,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.439,"asr_decode_seconds":33.506,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":35.916,"audio_seconds":150.001,"realtime":{"transcribe":4.477,"translate":null,"total":4.176},"over_limit":true,"offload":false,"steps":{"extract_audio":{"seconds":0.159,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":35.757,"vram_bytes":13742637056,"vram_gib":12.799,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":12591371264,"vram_reserved_bytes":13117685760,"vram_device_used_bytes":13742637056,"over_limit":true,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":10106.4}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.1984,"chrf":null,"timing":{"mean_start":0.7069565217391288,"max_start":5.850000000000001,"mean_end":0.8373913043478273,"max_end":4.810000000000002,"matched":23,"unmatched":1},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":1,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":13,"vad_window_seconds":61.7,"windows_decoded":13,"generate_attempts":5,"fallback_windows":1},"asr_batch_size_used":4,"asr_load_seconds":1.316,"asr_decode_seconds":5.957,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":8.28,"audio_seconds":150.016,"realtime":{"transcribe":25.181,"translate":null,"total":18.118},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.174,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":8.106,"vram_bytes":6872367104,"vram_gib":6.4,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5206373376,"vram_reserved_bytes":6241124352,"vram_device_used_bytes":6872367104,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12428.5}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.4032,"chrf":null,"timing":{"mean_start":2.1999999999999984,"max_start":4.299999999999997,"mean_end":0.988000000000001,"max_end":1.960000000000008,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":8,"vad_window_seconds":16.2,"windows_decoded":8,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.319,"asr_decode_seconds":3.511,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":5.826,"audio_seconds":150.001,"realtime":{"transcribe":42.72,"translate":null,"total":25.745},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.181,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":5.646,"vram_bytes":6884950016,"vram_gib":6.412,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5206373376,"vram_reserved_bytes":6253707264,"vram_device_used_bytes":6884950016,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12428.5}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2935,"chrf":null,"timing":{"mean_start":0.5556140350877197,"max_start":4.87,"mean_end":0.674912280701752,"max_end":4.409999999999997,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":124.6,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.319,"asr_decode_seconds":10.714,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":13.122,"audio_seconds":150.016,"realtime":{"transcribe":14.002,"translate":null,"total":11.432},"over_limit":true,"offload":false,"steps":{"extract_audio":{"seconds":0.175,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":12.948,"vram_bytes":9164554240,"vram_gib":8.535,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":7932835328,"vram_reserved_bytes":8533311488,"vram_device_used_bytes":9164554240,"over_limit":true,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12428.5}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8686,"chrf":null,"timing":{"mean_start":0.5105882352941187,"max_start":1.9899999999999949,"mean_end":0.6358823529411796,"max_end":2.019999999999982,"matched":17,"unmatched":1},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":63.5,"windows_decoded":12,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":1.305,"asr_decode_seconds":8.597,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":10.96,"audio_seconds":150.016,"realtime":{"transcribe":17.45,"translate":null,"total":13.688},"over_limit":true,"offload":false,"steps":{"extract_audio":{"seconds":0.166,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":10.794,"vram_bytes":8652849152,"vram_gib":8.059,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":7376131584,"vram_reserved_bytes":8021606400,"vram_device_used_bytes":8652849152,"over_limit":true,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12428.5}},"cer_comparable":false}},"total":{"cer":0.3154,"chrf":null,"timing":{"mean_start":0.6772,"max_start":5.850000000000001,"mean_end":0.7498666666666667,"max_end":9.859999999999985,"matched":150,"unmatched":20},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":4},"asr_filter":{"dropped":1,"shortened":3},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":72,"vad_window_seconds":440.1,"windows_decoded":72,"generate_attempts":24,"fallback_windows":2},"asr_batch_size_used":4,"asr_load_seconds":11.34,"asr_decode_seconds":73.126,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":13,"vocalizations_without_text":12,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.9286,"speech_false_drop_rate":0.2273}},"seconds":91.334,"audio_seconds":1005.353,"realtime":{"transcribe":13.748,"translate":null,"total":11.007},"over_limit":true,"offload":false,"steps":{"extract_audio":{"seconds":1.128,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":90.207,"vram_bytes":13742637056,"vram_gib":12.799,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":12591371264,"vram_reserved_bytes":13117685760,"vram_device_used_bytes":13742637056,"over_limit":true,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":12428.5}}},"skipped":{},"failed":{},"over_limit":true,"offload":false,"human_reference":{"reference":"human","note":"note: chrF against the human German translation is not comparable with the machine-reference baseline (freer translation, different segmentation)","clips":{"overlord-dialogue":{"scene":"dialogue","cer":1.7,"chrf":null,"seconds":5.023,"over_limit":false,"offload":false},"overlord-fight":{"scene":"fight","cer":1.1667,"chrf":null,"seconds":3.842,"over_limit":false,"offload":false},"overlord-music":{"scene":"music","cer":0.968,"chrf":null,"seconds":3.784,"over_limit":false,"offload":false},"overlord-quiet":{"scene":"quiet","cer":1.1373,"chrf":null,"seconds":3.292,"over_limit":false,"offload":false}},"total":{"cer":0.9576,"chrf":null,"seconds":15.941,"over_limit":false,"offload":false}}}
===== END REPORT =====
