===== PEWPEW BENCH REPORT =====
status: ok
commit: eea346d-dirty
date: 2026-12-05T16:35:31+01:00
presets: fast
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.1.0 (/opt/rocm, not the torch HIP)
env: PYTORCH_ALLOC_CONF=expandable_segments:False
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.3-1-cachyos
Ollama: 0.40.19

Preset                      ASR model  Translation model  Beams  Batch
fast    openai/whisper-large-v3-turbo  translategemma:4b      1      8

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
fast    0.354  48.6             37.8                     30.7               69.3                 3.68                         2.68

CER / chrF per clip
Clip                                    fast
dbz-goku-vs-vegeta               0.351 / n/a
humanity-balloons-1937          0.565 / 38.1
mr-thank-you-1936               0.300 / 37.0
priest-of-darkness-fight-1936   1.210* / n/a
sisters-gion-1936               0.273 / 43.3
sisters-gion-quiet-1936        0.886* / 37.0
TOTAL                           0.354 / 48.6
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

fast: minutes per 24-min episode 1.8 (derived: 24 min / measured total realtime factor 13.6)

preset: fast
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half  fb  req
dbz-goku-vs-vegeta              0.351   n/a             0.69/4.70           0.52/1.70          9    12.4      2     0   0    2
humanity-balloons-1937          0.565  38.1             0.53/1.90           0.44/2.50          0    15.4      3     0   0    3
mr-thank-you-1936               0.300  37.0             0.38/1.93           0.55/3.47          2    10.8      2     0   0    2
priest-of-darkness-fight-1936  1.210*   n/a             1.89/3.40           0.78/1.40          7     8.9      1     0   0    1
sisters-gion-1936               0.273  43.3             0.64/4.87           0.62/4.79          0    11.7      4     0   0    4
sisters-gion-quiet-1936        0.886*  37.0             0.52/1.35           0.69/2.41          0    10.1      3     0   0    3
TOTAL                           0.354  48.6             0.61/4.87           0.58/4.79         18    69.3     15     0   0   15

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
humanity-balloons-1937              10          1
mr-thank-you-1936                    3          1
priest-of-darkness-fight-1936        0          0
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                               13          2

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
dbz-goku-vs-vegeta                transcribe     6.8          3307      2.99  
dbz-goku-vs-vegeta                 translate     5.4           n/a      2.68  
humanity-balloons-1937         extract_audio     0.1           n/a       n/a  
humanity-balloons-1937            transcribe     9.4          4818      3.68  
humanity-balloons-1937             translate     5.9           n/a      2.68  
mr-thank-you-1936              extract_audio     0.1           n/a       n/a  
mr-thank-you-1936                 transcribe     6.7          5939      3.07  
mr-thank-you-1936                  translate     4.0           n/a      2.68  
priest-of-darkness-fight-1936  extract_audio     0.1           n/a       n/a  
priest-of-darkness-fight-1936     transcribe     5.9          6067      3.55  
priest-of-darkness-fight-1936      translate     2.9           n/a      2.68  
sisters-gion-1936              extract_audio     0.1           n/a       n/a  
sisters-gion-1936                 transcribe     3.9          6067      3.15  
sisters-gion-1936                  translate     7.7           n/a      2.68  
sisters-gion-quiet-1936        extract_audio     0.1           n/a       n/a  
sisters-gion-quiet-1936           transcribe     5.1          6067      3.07  
sisters-gion-quiet-1936            translate     4.8           n/a      2.68  
TOTAL                          extract_audio     0.8           n/a       n/a  
TOTAL                             transcribe    37.8          6067      3.68  
TOTAL                              translate    30.7           n/a      2.68  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
dbz-goku-vs-vegeta                     5.4     3.5         323       0.2         172       1.7         103.1
humanity-balloons-1937                 5.9     1.5         695       0.3         475       4.1         116.0
mr-thank-you-1936                      4.0     1.5         363       0.2         245       2.3         107.2
priest-of-darkness-fight-1936          2.9     1.5         191       0.1         119       1.2          97.3
sisters-gion-1936                      7.7     1.5        1029       0.3         682       5.8         118.4
sisters-gion-quiet-1936                4.8     1.5         577       0.2         339       3.0         111.3
TOTAL                                 30.7    11.1        3178       1.2        2032      18.1         112.4

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                           audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
dbz-goku-vs-vegeta               195.3         2.4           3.5           56.6          36.0      15.7
humanity-balloons-1937           150.0         0.8           7.8           19.3          25.4       9.7
mr-thank-you-1936                150.0         0.8           5.1           29.5          37.7      13.9
priest-of-darkness-fight-1936    150.0         0.8           4.3           34.6          52.5      16.9
sisters-gion-1936                150.0         0.8           2.4           62.5          19.6      12.8
sisters-gion-quiet-1936          150.0         0.8           3.6           42.2          31.1      14.9
TOTAL                            945.4         6.3          26.6           35.6          30.8      13.6

clip                              source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta             reference              8   0.750      16       0.000
dbz-goku-vs-vegeta                   asr              8   0.750      16       0.188
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.333
TOTAL                          reference             14   0.714      22       0.000
TOTAL                                asr             14   0.786      22       0.227

Results: PewPew-Syncro/benchmarks/results/20261205T153420Z.json
Subtitles: PewPew-Syncro/benchmarks/results/20261205T153420Z-fast/

result JSON (one line per preset):
{"timestamp":"2026-12-05T15:34:20+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"fast","asr_model":"openai/whisper-large-v3-turbo","asr_num_beams":1,"asr_batch_size":8,"translation_model":"translategemma:4b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"translategemma:4b","ollama_host":"http://localhost:11434"},"system":{"commit":"eea346d-dirty","date":"2026-12-05T16:35:31+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.1.0","env":"PYTORCH_ALLOC_CONF=expandable_segments:False","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.3-1-cachyos","ollama":"0.40.19"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3514,"chrf":null,"timing":{"mean_start":0.693333333333333,"max_start":4.7,"mean_end":0.5173333333333328,"max_end":1.7000000000000028,"matched":15,"unmatched":9},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":8,"asr_load_seconds":2.383,"asr_decode_seconds":3.452,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":3.54,"prompt_tokens":323,"prompt_seconds":0.177,"output_tokens":172,"output_seconds":1.668,"output_tokens_per_second":103.095},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":6,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":0.75,"speech_false_drop_rate":0.1875}},"seconds":12.414,"audio_seconds":195.303,"realtime":{"transcribe":56.576,"translate":35.98,"total":15.732},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.147,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":6.839,"vram_bytes":3212836864,"vram_gib":2.992,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2283386880,"vram_reserved_bytes":2644508672,"vram_device_used_bytes":3212836864,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":3307.1},"translate":{"seconds":5.428,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"humanity-balloons-1937":{"cer":0.5651,"chrf":38.13,"timing":{"mean_start":0.5314814814814827,"max_start":1.8999999999999986,"mean_end":0.4385185185185193,"max_end":2.5,"matched":27,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":10,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":8,"asr_load_seconds":0.826,"asr_decode_seconds":7.763,"translate":{"batches":3,"half_retries":0,"line_fallbacks":0,"requests":3},"translate_timing":{"load_seconds":1.512,"prompt_tokens":695,"prompt_seconds":0.254,"output_tokens":475,"output_seconds":4.096,"output_tokens_per_second":115.953},"vocalization":null,"seconds":15.432,"audio_seconds":150.001,"realtime":{"transcribe":19.324,"translate":25.365,"total":9.72},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.144,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":9.375,"vram_bytes":3953131520,"vram_gib":3.682,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2856208384,"vram_reserved_bytes":3349151744,"vram_device_used_bytes":3953131520,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":4818.5},"translate":{"seconds":5.914,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"mr-thank-you-1936":{"cer":0.2996,"chrf":37.04,"timing":{"mean_start":0.3768181818181816,"max_start":1.9299999999999997,"mean_end":0.5459090909090902,"max_end":3.470000000000013,"matched":22,"unmatched":2},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":3,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":8,"asr_load_seconds":0.833,"asr_decode_seconds":5.078,"translate":{"batches":2,"half_retries":0,"line_fallbacks":0,"requests":2},"translate_timing":{"load_seconds":1.499,"prompt_tokens":363,"prompt_seconds":0.161,"output_tokens":245,"output_seconds":2.285,"output_tokens_per_second":107.233},"vocalization":null,"seconds":10.789,"audio_seconds":150.016,"realtime":{"transcribe":29.542,"translate":37.742,"total":13.905},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.142,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":6.672,"vram_bytes":3292528640,"vram_gib":3.066,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2283386880,"vram_reserved_bytes":2646605824,"vram_device_used_bytes":3292528640,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5938.7},"translate":{"seconds":3.975,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"priest-of-darkness-fight-1936":{"cer":1.2097,"chrf":null,"timing":{"mean_start":1.8920000000000017,"max_start":3.4000000000000057,"mean_end":0.780000000000004,"max_end":1.4000000000000057,"matched":5,"unmatched":7},"unmatched_cues":{"no_vad_span":7,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":8,"asr_load_seconds":0.757,"asr_decode_seconds":4.336,"translate":{"batches":1,"half_retries":0,"line_fallbacks":0,"requests":1},"translate_timing":{"load_seconds":1.504,"prompt_tokens":191,"prompt_seconds":0.102,"output_tokens":119,"output_seconds":1.223,"output_tokens_per_second":97.311},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":2,"speech_without_text":2,"vocalization_recall":0.8333,"speech_false_drop_rate":0.3333}},"seconds":8.865,"audio_seconds":150.001,"realtime":{"transcribe":34.591,"translate":52.533,"total":16.92},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.127,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":5.883,"vram_bytes":3812622336,"vram_gib":3.551,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2856208384,"vram_reserved_bytes":3166699520,"vram_device_used_bytes":3812622336,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":6067.0},"translate":{"seconds":2.855,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2734,"chrf":43.33,"timing":{"mean_start":0.6363157894736848,"max_start":4.87,"mean_end":0.6219298245614031,"max_end":4.790000000000006,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":8,"asr_load_seconds":0.761,"asr_decode_seconds":2.401,"translate":{"batches":4,"half_retries":0,"line_fallbacks":0,"requests":4},"translate_timing":{"load_seconds":1.506,"prompt_tokens":1029,"prompt_seconds":0.328,"output_tokens":682,"output_seconds":5.761,"output_tokens_per_second":118.372},"vocalization":null,"seconds":11.726,"audio_seconds":150.016,"realtime":{"transcribe":62.476,"translate":19.558,"total":12.793},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.131,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":3.925,"vram_bytes":3376414720,"vram_gib":3.145,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2431224832,"vram_reserved_bytes":2770337792,"vram_device_used_bytes":3376414720,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":6067.0},"translate":{"seconds":7.67,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.8856,"chrf":37.0,"timing":{"mean_start":0.5205555555555578,"max_start":1.3500000000000085,"mean_end":0.6916666666666641,"max_end":2.4099999999999966,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":8,"asr_load_seconds":0.77,"asr_decode_seconds":3.559,"translate":{"batches":3,"half_retries":0,"line_fallbacks":0,"requests":3},"translate_timing":{"load_seconds":1.494,"prompt_tokens":577,"prompt_seconds":0.224,"output_tokens":339,"output_seconds":3.047,"output_tokens_per_second":111.268},"vocalization":null,"seconds":10.061,"audio_seconds":150.016,"realtime":{"transcribe":42.152,"translate":31.128,"total":14.911},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.131,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":5.11,"vram_bytes":3292528640,"vram_gib":3.066,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2344090112,"vram_reserved_bytes":2646605824,"vram_device_used_bytes":3292528640,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":6067.0},"translate":{"seconds":4.819,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"cer_comparable":false}},"total":{"cer":0.3542,"chrf":48.56,"timing":{"mean_start":0.6120833333333341,"max_start":4.87,"mean_end":0.5792361111111107,"max_end":4.790000000000006,"matched":144,"unmatched":18},"unmatched_cues":{"no_vad_span":16,"empty_span":0,"text_unmatched":2},"asr_filter":{"dropped":13,"shortened":2},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":8,"asr_load_seconds":6.331,"asr_decode_seconds":26.589,"translate":{"batches":15,"half_retries":0,"line_fallbacks":0,"requests":15},"translate_timing":{"load_seconds":11.055,"prompt_tokens":3178,"prompt_seconds":1.247,"output_tokens":2032,"output_seconds":18.081,"output_tokens_per_second":112.385},"vocalization":{"reference":{"vocalizations":14,"vocalizations_dropped":10,"vocalizations_without_text":0,"speech":22,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.7143,"speech_false_drop_rate":0.0},"asr":{"vocalizations":14,"vocalizations_dropped":11,"vocalizations_without_text":11,"speech":22,"speech_dropped":5,"speech_without_text":5,"vocalization_recall":0.7857,"speech_false_drop_rate":0.2273}},"seconds":69.287,"audio_seconds":945.353,"realtime":{"transcribe":35.554,"translate":30.832,"total":13.644},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.822,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":37.804,"vram_bytes":3953131520,"vram_gib":3.682,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2856208384,"vram_reserved_bytes":3349151744,"vram_device_used_bytes":3953131520,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":6067.0},"translate":{"seconds":30.662,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
