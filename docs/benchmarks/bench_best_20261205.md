===== PEWPEW BENCH REPORT =====
status: ok
commit: eea346d-dirty
date: 2026-12-05T16:38:37+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.1.0 (/opt/rocm, not the torch HIP)
env: PYTORCH_ALLOC_CONF=expandable_segments:False
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.3-1-cachyos
Ollama: 0.40.19

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3         qwen3.5:9b      1      4

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.345  53.2             62.6                     43.3              106.7                 6.12                         5.22

CER / chrF per clip
Clip                                    best
dbz-goku-vs-vegeta               0.347 / n/a
humanity-balloons-1937          0.556 / 41.3
mr-thank-you-1936               0.223 / 46.4
priest-of-darkness-fight-1936   1.403* / n/a
sisters-gion-1936               0.293 / 48.1
sisters-gion-quiet-1936        0.869* / 38.1
TOTAL                           0.345 / 53.2
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 2.7 (derived: 24 min / measured total realtime factor 8.9)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half  fb  req
dbz-goku-vs-vegeta              0.347   n/a             0.37/1.52           0.47/1.70         10    15.8      1     0   0    1
humanity-balloons-1937          0.556  41.3             0.95/8.40           0.93/7.70          0    30.9      3     0   0    3
mr-thank-you-1936               0.223  46.4             0.69/5.85           0.95/5.15          2    13.4      2     0   0    2
priest-of-darkness-fight-1936  1.403*   n/a             2.22/4.40           0.80/1.40          7     9.3      1     0   0    1
sisters-gion-1936               0.293  48.1             0.60/4.87           0.61/4.59          0    21.0      4     0   0    4
sisters-gion-quiet-1936        0.869*  38.1             0.57/1.99           0.38/1.64          0    16.3      3     0   0    3
TOTAL                           0.345  53.2             0.71/8.40           0.69/7.70         19   106.7     14     0   0   14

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

clip                                    step  time s  peak RSS MiB  VRAM GiB  
dbz-goku-vs-vegeta             extract_audio     0.1           n/a       n/a  
dbz-goku-vs-vegeta                transcribe    10.0          5110      5.93  
dbz-goku-vs-vegeta                 translate     5.6           n/a      5.22  
humanity-balloons-1937         extract_audio     0.1           n/a       n/a  
humanity-balloons-1937            transcribe    22.0          7103      6.08  
humanity-balloons-1937             translate     8.8           n/a      5.22  
mr-thank-you-1936              extract_audio     0.1           n/a       n/a  
mr-thank-you-1936                 transcribe     7.8          7812      5.99  
mr-thank-you-1936                  translate     5.4           n/a      5.22  
priest-of-darkness-fight-1936  extract_audio     0.1           n/a       n/a  
priest-of-darkness-fight-1936     transcribe     5.3          7813      6.00  
priest-of-darkness-fight-1936      translate     3.9           n/a      5.22  
sisters-gion-1936              extract_audio     0.1           n/a       n/a  
sisters-gion-1936                 transcribe     8.6          7820      6.12  
sisters-gion-1936                  translate    12.3           n/a      5.22  
sisters-gion-quiet-1936        extract_audio     0.1           n/a       n/a  
sisters-gion-quiet-1936           transcribe     8.8          7820      6.09  
sisters-gion-quiet-1936            translate     7.4           n/a      5.22  
TOTAL                          extract_audio     0.8           n/a       n/a  
TOTAL                             transcribe    62.6          7820      6.12  
TOTAL                              translate    43.3           n/a      5.22  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
dbz-goku-vs-vegeta                     5.6     2.6         274       0.2         187       2.9          65.5
humanity-balloons-1937                 8.8     1.5         744       0.5         486       6.8          71.8
mr-thank-you-1936                      5.4     1.5         432       0.3         245       3.5          69.2
priest-of-darkness-fight-1936          3.9     1.7         217       0.2         117       1.9          61.4
sisters-gion-1936                     12.3     1.5        1119       0.6         715      10.0          71.4
sisters-gion-quiet-1936                7.4     1.5         667       0.4         379       5.4          70.6
TOTAL                                 43.3    10.3        3453       2.2        2129      30.5          69.9

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                           audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
dbz-goku-vs-vegeta               195.3         3.5           5.5           35.2          34.6      12.4
humanity-balloons-1937           150.0         1.5          19.8            7.6          17.1       4.8
mr-thank-you-1936                150.0         1.6           5.5           27.4          27.8      11.2
priest-of-darkness-fight-1936    150.0         1.5           3.1           48.7          39.0      16.1
sisters-gion-1936                150.0         1.4           6.5           23.2          12.2       7.1
sisters-gion-quiet-1936          150.0         1.6           6.5           23.1          20.4       9.2
TOTAL                            945.4        10.9          46.8           20.2          21.8       8.9

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   1.000      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.929      22       0.227

Results: benchmarks/results/20261205T153649Z.json
Subtitles: benchmarks/results/20261205T153649Z-best/

result JSON (one line per preset):
{"timestamp":"2026-12-05T15:36:49+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"eea346d-dirty","date":"2026-12-05T16:38:37+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.1.0","env":"PYTORCH_ALLOC_CONF=expandable_segments:False","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.3-1-cachyos","ollama":"0.40.19"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3468,"chrf":null,"timing":{"mean_start":0.37285714285714416,"max_start":1.5200000000000102,"mean_end":0.4728571428571426,"max_end":1.7000000000000028,"matched":14,"unmatched":10},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":4,"asr_load_seconds":3.469,"asr_decode_seconds":5.544,"translate":{"batches":1,"half_retries":0,"line_fallbacks":0,"requests":1},"translate_timing":{"load_seconds":2.567,"prompt_tokens":274,"prompt_seconds":0.215,"output_tokens":187,"output_seconds":2.853,"output_tokens_per_second":65.547},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":8,"vocalizations_without_text":7,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":1.0,"speech_false_drop_rate":0.1875}},"seconds":15.793,"audio_seconds":195.303,"realtime":{"transcribe":35.229,"translate":34.604,"total":12.366},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.137,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":10.012,"vram_bytes":6366953472,"vram_gib":5.93,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5781848064,"vram_device_used_bytes":6366953472,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5110.0},"translate":{"seconds":5.644,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.5562,"chrf":41.3,"timing":{"mean_start":0.9499999999999997,"max_start":8.399999999999999,"mean_end":0.9333333333333328,"max_end":7.700000000000003,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":4,"asr_load_seconds":1.488,"asr_decode_seconds":19.751,"translate":{"batches":3,"half_retries":0,"line_fallbacks":0,"requests":3},"translate_timing":{"load_seconds":1.492,"prompt_tokens":744,"prompt_seconds":0.455,"output_tokens":486,"output_seconds":6.771,"output_tokens_per_second":71.773},"vocalization":null,"seconds":30.935,"audio_seconds":150.001,"realtime":{"transcribe":7.595,"translate":17.079,"total":4.849},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.12,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":22.032,"vram_bytes":6530531328,"vram_gib":6.082,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5911871488,"vram_device_used_bytes":6530531328,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7103.3},"translate":{"seconds":8.783,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2227,"chrf":46.39,"timing":{"mean_start":0.6936363636363634,"max_start":5.850000000000001,"mean_end":0.9509090909090916,"max_end":5.150000000000006,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":2,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":4,"asr_load_seconds":1.562,"asr_decode_seconds":5.482,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.521,"prompt_tokens":432,"prompt_seconds":0.31,"output_tokens":245,"output_seconds":3.54,"output_tokens_per_second":69.202},"vocalization":null,"seconds":13.36,"audio_seconds":150.016,"realtime":{"transcribe":27.365,"translate":27.795,"total":11.229},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.137,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":7.825,"vram_bytes":6427770880,"vram_gib":5.986,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5815402496,"vram_device_used_bytes":6427770880,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7812.3},"translate":{"seconds":5.397,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.4032,"chrf":null,"timing":{"mean_start":2.22,"max_start":4.400000000000006,"mean_end":0.8000000000000028,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":4,"asr_load_seconds":1.461,"asr_decode_seconds":3.079,"translate":{"batches":1,"half_retries":0,"line_fallbacks":0,"requests":1},"translate_timing":{"load_seconds":1.737,"prompt_tokens":217,"prompt_seconds":0.196,"output_tokens":117,"output_seconds":1.906,"output_tokens_per_second":61.377},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":9.296,"audio_seconds":150.001,"realtime":{"transcribe":48.719,"translate":38.966,"total":16.135},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.137,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":5.31,"vram_bytes":6442450944,"vram_gib":6.0,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5830082560,"vram_device_used_bytes":6442450944,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7812.9},"translate":{"seconds":3.85,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2935,"chrf":48.12,"timing":{"mean_start":0.5970175438596497,"max_start":4.87,"mean_end":0.6064912280701752,"max_end":4.590000000000003,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":4,"asr_load_seconds":1.393,"asr_decode_seconds":6.456,"translate":{"batches":4,"half_retries":0,"line_fallbacks":0,"requests":4},"translate_timing":{"load_seconds":1.522,"prompt_tokens":1119,"prompt_seconds":0.643,"output_tokens":715,"output_seconds":10.019,"output_tokens_per_second":71.362},"vocalization":null,"seconds":21.042,"audio_seconds":150.016,"realtime":{"transcribe":23.237,"translate":12.236,"total":7.129},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.139,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":8.643,"vram_bytes":6568280064,"vram_gib":6.117,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5955911680,"vram_device_used_bytes":6568280064,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7820.0},"translate":{"seconds":12.26,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8686,"chrf":38.07,"timing":{"mean_start":0.5683333333333339,"max_start":1.9899999999999949,"mean_end":0.3783333333333323,"max_end":1.6399999999999864,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":4,"asr_load_seconds":1.563,"asr_decode_seconds":6.48,"translate":{"batches":3,"half_retries":0,"line_fallbacks":0,"requests":3},"translate_timing":{"load_seconds":1.51,"prompt_tokens":667,"prompt_seconds":0.426,"output_tokens":379,"output_seconds":5.369,"output_tokens_per_second":70.588},"vocalization":null,"seconds":16.307,"audio_seconds":150.016,"realtime":{"transcribe":23.149,"translate":20.376,"total":9.199},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.136,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":8.809,"vram_bytes":6538919936,"vram_gib":6.09,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5926551552,"vram_device_used_bytes":6538919936,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7820.5},"translate":{"seconds":7.362,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false}},"total":{"cer":0.3455,"chrf":53.22,"timing":{"mean_start":0.7097202797202801,"max_start":8.399999999999999,"mean_end":0.686153846153846,"max_end":7.700000000000003,"matched":143,"unmatched":19},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":3},"asr_filter":{"dropped":2,"shortened":2},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":4,"asr_load_seconds":10.937,"asr_decode_seconds":46.792,"translate":{"batches":14,"half_retries":0,"line_fallbacks":0,"requests":14},"translate_timing":{"load_seconds":10.349,"prompt_tokens":3453,"prompt_seconds":2.244,"output_tokens":2129,"output_seconds":30.459,"output_tokens_per_second":69.896},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":13,"vocalizations_without_text":12,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.9286,"speech_false_drop_rate":0.2273}},"seconds":106.735,"audio_seconds":945.353,"realtime":{"transcribe":20.203,"translate":21.835,"total":8.857},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.807,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":62.631,"vram_bytes":6568280064,"vram_gib":6.117,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":5955911680,"vram_device_used_bytes":6568280064,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7820.5},"translate":{"seconds":43.296,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
