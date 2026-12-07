===== PEWPEW BENCH REPORT =====
status: ok
commit: 31c6130
date: 2026-12-07T15:56:14+01:00
presets: best
VAD: off (vad false), fixed windows of up to 30 s
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: 0.40.21

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3         qwen3.5:9b      1      4

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.531   n/a            162.1                     13.7              177.0                 6.61                         5.22

CER / chrF per clip
Clip                                   best
dbz-goku-vs-vegeta              0.531 / n/a
priest-of-darkness-fight-1936  1.581* / n/a
TOTAL                           0.531 / n/a
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 12.3 (derived: 24 min / measured total realtime factor 2.0)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half  fb  req
dbz-goku-vs-vegeta              0.531   n/a             1.24/2.80           0.66/2.40          4   134.9      2     0   0    2
priest-of-darkness-fight-1936  1.581*   n/a             1.64/5.00           1.08/2.98          3    42.1      2     0   0    2
TOTAL                           0.531   n/a             1.36/5.00           0.79/2.98          7   177.0      4     0   0    4

unmatched cues by cause
clip                           no VAD span  span, empty text  text, unmatched
dbz-goku-vs-vegeta                       0                 0                4
priest-of-darkness-fight-1936            0                 0                3
TOTAL                                    0                 0                7

ASR filter: segments dropped and shortened
clip                           dropped  shortened
dbz-goku-vs-vegeta                   0          0
priest-of-darkness-fight-1936        0          1
TOTAL                                0          1

ASR guards of the batched ctranslate2 path: spans dropped as silence and decoded again
clip                           silence_dropped  redecoded
dbz-goku-vs-vegeta                           0          0
priest-of-darkness-fight-1936                0          0
TOTAL                                        0          0

ASR counts: VAD windows fed to Whisper; windows decoded, generate attempts and windows retried at temperature > 0 (transformers only, n/a with ctranslate2)
clip                           vad_windows  vad_window_seconds  windows_decoded  generate_attempts  fallback_windows
dbz-goku-vs-vegeta                       7               195.3                9                 13                 2
priest-of-darkness-fight-1936            5               150.0                7                 16                 4
TOTAL                                   12               345.3               16                 29                 6

clip                                    step  time s  peak RSS MiB  VRAM GiB  
dbz-goku-vs-vegeta             extract_audio     0.8           n/a       n/a  
dbz-goku-vs-vegeta                transcribe   125.8          5971      6.61  
dbz-goku-vs-vegeta                 translate     8.2           n/a      5.22  
priest-of-darkness-fight-1936  extract_audio     0.3           n/a       n/a  
priest-of-darkness-fight-1936     transcribe    36.3          8697      6.43  
priest-of-darkness-fight-1936      translate     5.5           n/a      5.22  
TOTAL                          extract_audio     1.1           n/a       n/a  
TOTAL                             transcribe   162.1          8697      6.61  
TOTAL                              translate    13.7           n/a      5.22  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
dbz-goku-vs-vegeta                     8.2     2.7         465       0.4         300       5.1          58.9
priest-of-darkness-fight-1936          5.5     2.6         374       0.3         161       2.5          64.0
TOTAL                                 13.7     5.3         839       0.7         461       7.6          60.6

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                           audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
dbz-goku-vs-vegeta               195.3        11.5         114.2            1.7          23.7       1.4
priest-of-darkness-fight-1936    150.0         2.5          33.6            4.5          27.4       3.6
TOTAL                            345.3        14.0         147.8            2.3          25.2       2.0

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   0.625      16       0.125
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.500       6       0.000
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.571      22       0.091

Results: benchmarks/results/founder-measure/20261207T143321Z/vad-off.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/vad-off-best/

result JSON (one line per preset):
{"timestamp":"2026-12-07T14:53:12+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":false,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T15:56:14+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"0.40.21"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.5315,"chrf":null,"timing":{"mean_start":1.237,"max_start":2.799999999999997,"mean_end":0.6620000000000046,"max_end":2.4000000000000057,"matched":20,"unmatched":4},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":4},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":7,"vad_window_seconds":195.303,"windows_decoded":9,"generate_attempts":13,"fallback_windows":2},"asr_batch_size_used":4,"asr_load_seconds":11.469,"asr_decode_seconds":114.159,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":2.682,"prompt_tokens":465,"prompt_seconds":0.411,"output_tokens":300,"output_seconds":5.094,"output_tokens_per_second":58.896},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":5,"vocalizations_without_text":3,"speech":16,"speech_dropped":2,"speech_without_text":1,"vocalization_recall":0.625,"speech_false_drop_rate":0.125}},"seconds":134.908,"audio_seconds":195.303,"realtime":{"transcribe":1.711,"translate":23.724,"total":1.448},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.827,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":125.849,"vram_bytes":7092568064,"vram_gib":6.605,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7092568064,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5971.4},"translate":{"seconds":8.232,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.5806,"chrf":null,"timing":{"mean_start":1.6433333333333304,"max_start":5.0,"mean_end":1.0822222222222244,"max_end":2.9800000000000004,"matched":9,"unmatched":3},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":3},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":5,"vad_window_seconds":150.0,"windows_decoded":7,"generate_attempts":16,"fallback_windows":4},"asr_batch_size_used":4,"asr_load_seconds":2.524,"asr_decode_seconds":33.598,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":2.601,"prompt_tokens":374,"prompt_seconds":0.317,"output_tokens":161,"output_seconds":2.517,"output_tokens_per_second":63.973},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":3,"vocalizations_without_text":3,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.5,"speech_false_drop_rate":0.0}},"seconds":42.074,"audio_seconds":150.001,"realtime":{"transcribe":4.465,"translate":27.426,"total":3.565},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.32,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":36.284,"vram_bytes":6905921536,"vram_gib":6.432,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6259998720,"vram_device_used_bytes":6905921536,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8697.2},"translate":{"seconds":5.469,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false}},"total":{"cer":0.5315,"chrf":null,"timing":{"mean_start":1.363103448275861,"max_start":5.0,"mean_end":0.7924137931034521,"max_end":2.9800000000000004,"matched":29,"unmatched":7},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":7},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":12,"vad_window_seconds":345.303,"windows_decoded":16,"generate_attempts":29,"fallback_windows":6},"asr_batch_size_used":4,"asr_load_seconds":13.992,"asr_decode_seconds":147.757,"translate":{"batches":4,"half_retries":0,"line_fallbacks":0,"requests":4},"translate_timing":{"load_seconds":5.283,"prompt_tokens":839,"prompt_seconds":0.729,"output_tokens":461,"output_seconds":7.61,"output_tokens_per_second":60.575},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":8,"vocalizations_without_text":6,"speech":22,"speech_dropped":2,"speech_without_text":1,"vocalization_recall":0.5714,"speech_false_drop_rate":0.0909}},"seconds":176.982,"audio_seconds":345.304,"realtime":{"transcribe":2.337,"translate":25.202,"total":1.951},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.147,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":162.133,"vram_bytes":7092568064,"vram_gib":6.605,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7092568064,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":8697.2},"translate":{"seconds":13.701,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
