===== PEWPEW BENCH REPORT =====
status: ok
commit: ff2cc68
date: 2026-12-08T09:06:24+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms, extra pass firered
mode: ASR only (no translation, no Ollama)
GPU: unknown, VRAM unknown
torch: 2.15.0+cu132 (HIP none, CUDA 13.2), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: CUDA_VISIBLE_DEVICES=
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: unknown

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3                n/a      1      4

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.293   n/a           5244.3                      n/a             5244.9                  n/a                          n/a

CER / chrF per clip
Clip                                   best
priest-of-darkness-fight-1936  1.452* / n/a
sisters-gion-1936               0.293 / n/a
sisters-gion-quiet-1936        0.945* / n/a
TOTAL                           0.293 / n/a
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

best: minutes per 24-min episode 279.1 (derived: 24 min / measured total realtime factor 0.1, ASR only)

preset: best
* CER not comparable (unreliable reference, see docs/benchmarks/clips.md): left out of the TOTAL CER

clip                              CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
priest-of-darkness-fight-1936  1.452*   n/a             1.86/4.40           0.84/1.40          6  2831.4    n/a   n/a  n/a  n/a
sisters-gion-1936               0.293   n/a             0.60/4.87           0.61/4.59          0   740.4    n/a   n/a  n/a  n/a
sisters-gion-quiet-1936        0.945*   n/a             0.57/1.99           0.38/1.64          0  1673.0    n/a   n/a  n/a  n/a
TOTAL                           0.293   n/a             0.68/4.87           0.57/4.59          6  5244.9    n/a   n/a  n/a  n/a

unmatched cues by cause
clip                           no VAD span  span, empty text  text, unmatched
priest-of-darkness-fight-1936            6                 0                0
sisters-gion-1936                        0                 0                0
sisters-gion-quiet-1936                  0                 0                0
TOTAL                                    6                 0                0

ASR filter: segments dropped and shortened
clip                           dropped  shortened
priest-of-darkness-fight-1936        0          1
sisters-gion-1936                    0          0
sisters-gion-quiet-1936              0          0
TOTAL                                0          1

ASR guards of the batched ctranslate2 path: spans dropped as silence and decoded again
clip                           silence_dropped  redecoded
priest-of-darkness-fight-1936                0          0
sisters-gion-1936                            0          0
sisters-gion-quiet-1936                      0          0
TOTAL                                        0          0

ASR counts: VAD windows fed to Whisper; windows decoded, generate attempts and windows retried at temperature > 0 (transformers only, n/a with ctranslate2)
clip                           vad_windows  vad_window_seconds  windows_decoded  generate_attempts  fallback_windows
priest-of-darkness-fight-1936            8                16.2                8                  2                 0
sisters-gion-1936                       10               124.6               10                  3                 0
sisters-gion-quiet-1936                 12                63.5               12                  3                 0
TOTAL                                   30               204.3               30                  8                 0

Extra speech pass: spans found, extra windows decoded and segments kept
clip                           extra_found  extra_spans  extra_segments
priest-of-darkness-fight-1936           32           22               3
sisters-gion-1936                       55            1               0
sisters-gion-quiet-1936                 41            9               4
TOTAL                                  128           32               7

clip                                    step  time s  peak RSS MiB  VRAM GiB  
priest-of-darkness-fight-1936  extract_audio     0.2           n/a       n/a  
priest-of-darkness-fight-1936     transcribe  2831.3         13143       n/a  
sisters-gion-1936              extract_audio     0.2           n/a       n/a  
sisters-gion-1936                 transcribe   740.2         13143       n/a  
sisters-gion-quiet-1936        extract_audio     0.2           n/a       n/a  
sisters-gion-quiet-1936           transcribe  1672.9         13143       n/a  
TOTAL                          extract_audio     0.5           n/a       n/a  
TOTAL                             transcribe  5244.3         13143       n/a  

Ollama timings of translation, summed over its chat requests
clip                           translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
priest-of-darkness-fight-1936          n/a     n/a         n/a       n/a         n/a       n/a           n/a
sisters-gion-1936                      n/a     n/a         n/a       n/a         n/a       n/a           n/a
sisters-gion-quiet-1936                n/a     n/a         n/a       n/a         n/a       n/a           n/a
TOTAL                                  n/a     n/a         n/a       n/a         n/a       n/a           n/a

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                           audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
priest-of-darkness-fight-1936    150.0         6.3        2822.5            0.1           n/a       0.1
sisters-gion-1936                150.0         0.9         737.7            0.2           n/a       0.2
sisters-gion-quiet-1936          150.0         0.8        1670.5            0.1           n/a       0.1
TOTAL                            450.0         8.1        5230.7            0.1           n/a       0.1

clip                              source  vocalizations  recall  speech  false-drop
priest-of-darkness-fight-1936  reference              6   0.667       6       0.000
priest-of-darkness-fight-1936        asr              6   0.833       6       0.167
TOTAL                          reference              6   0.667       6       0.000
TOTAL                                asr              6   0.833       6       0.167

Results: benchmarks/results/vad-extra-on-cpu-a.json
Subtitles: benchmarks/results/vad-extra-on-cpu-a-best/

result JSON (one line per preset):
{"timestamp":"2026-12-08T06:38:56+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"vad_rescue_threshold":null,"vad_extra":"firered","ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"separation_model":"bandit-plus","asr_device":"cpu","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+cu132","torch_hip":null,"torch_cuda":"13.2","gpu":null,"ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"ff2cc68","date":"2026-12-08T09:06:24+01:00","gpu":"unknown","vram_total":"unknown","torch":"2.15.0+cu132","torch_hip":"none","torch_cuda":"13.2","rocm":"10.2.0","env":"CUDA_VISIBLE_DEVICES=","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"priest-of-darkness-fight-1936":{"cer":1.4516,"chrf":null,"timing":{"mean_start":1.861666666666667,"max_start":4.400000000000006,"mean_end":0.8350000000000021,"max_end":1.4000000000000057,"matched":6,"unmatched":6},"unmatched_cues":{"no_vad_span":6,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":32,"extra_spans":22,"extra_segments":3},"asr_counts":{"vad_windows":8,"vad_window_seconds":16.2,"windows_decoded":8,"generate_attempts":2,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":6.326,"asr_decode_seconds":2822.543,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":1,"speech_without_text":1,"vocalization_recall":0.8333,"speech_false_drop_rate":0.1667}},"seconds":2831.432,"audio_seconds":150.001,"realtime":{"transcribe":0.053,"translate":null,"total":0.053},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.179,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":2831.253,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":13142.9}},"cer_comparable":false},"sisters-gion-1936":{"cer":0.2935,"chrf":null,"timing":{"mean_start":0.5970175438596497,"max_start":4.87,"mean_end":0.6064912280701752,"max_end":4.590000000000003,"matched":57,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":55,"extra_spans":1,"extra_segments":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":124.6,"windows_decoded":10,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":0.939,"asr_decode_seconds":737.652,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":740.378,"audio_seconds":150.016,"realtime":{"transcribe":0.203,"translate":null,"total":0.203},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.179,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":740.199,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":13142.9}},"cer_comparable":true},"sisters-gion-quiet-1936":{"cer":0.9449,"chrf":null,"timing":{"mean_start":0.5683333333333339,"max_start":1.9899999999999949,"mean_end":0.3805555555555544,"max_end":1.6399999999999864,"matched":18,"unmatched":0},"unmatched_cues":{"no_vad_span":0,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":41,"extra_spans":9,"extra_segments":4},"asr_counts":{"vad_windows":12,"vad_window_seconds":63.5,"windows_decoded":12,"generate_attempts":3,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":0.835,"asr_decode_seconds":1670.517,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":null,"seconds":1673.048,"audio_seconds":150.016,"realtime":{"transcribe":0.09,"translate":null,"total":0.09},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.165,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":1672.883,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":13142.9}},"cer_comparable":false}},"total":{"cer":0.2935,"chrf":null,"timing":{"mean_start":0.6843209876543215,"max_start":4.87,"mean_end":0.5732098765432097,"max_end":4.590000000000003,"matched":81,"unmatched":6},"unmatched_cues":{"no_vad_span":6,"empty_span":0,"text_unmatched":0},"asr_filter":{"dropped":0,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_extra":{"extra_found":128,"extra_spans":32,"extra_segments":7},"asr_counts":{"vad_windows":30,"vad_window_seconds":204.3,"windows_decoded":30,"generate_attempts":8,"fallback_windows":0},"asr_batch_size_used":4,"asr_load_seconds":8.1,"asr_decode_seconds":5230.712,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":6,"vocalizations_dropped":4,"vocalizations_without_text":0,"speech":6,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.6667,"speech_false_drop_rate":0.0},"asr":{"vocalizations":6,"vocalizations_dropped":5,"vocalizations_without_text":5,"speech":6,"speech_dropped":1,"speech_without_text":1,"vocalization_recall":0.8333,"speech_false_drop_rate":0.1667}},"seconds":5244.858,"audio_seconds":450.033,"realtime":{"transcribe":0.086,"translate":null,"total":0.086},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":0.523,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":5244.336,"vram_bytes":null,"vram_gib":null,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":13142.9}}},"skipped":{},"failed":{},"over_limit":false,"offload":false}
===== END REPORT =====
