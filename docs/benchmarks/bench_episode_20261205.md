===== PEWPEW BENCH REPORT =====
status: ok
commit: 7849865
date: 2026-12-05T19:41:25+01:00
presets: fast, best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
mode: episode episode.mkv (full pipeline, no references, output not scored)
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.1.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.3-1-cachyos
Ollama: 0.40.21

Preset                      ASR model  Translation model  Beams  Batch
fast    openai/whisper-large-v3-turbo  translategemma:4b      1      8
best          openai/whisper-large-v3         qwen3.5:9b      1      4

Preset  audio_s  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  rt_total  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)  Ollama offload
fast     1422.1            143.6                     33.1              178.3       8.0                 3.78                         2.68              no
best     1422.1            286.8                     57.2              346.0       4.1                 6.68                         5.22              no

fast: minutes per 24-min episode 3.0 (derived: 24 min / measured total realtime factor 8.0)
best: minutes per 24-min episode 5.8 (derived: 24 min / measured total realtime factor 4.1)

preset: fast

clip                 step  time s  peak RSS MiB  VRAM GiB  
episode     extract_audio     1.2           n/a       n/a  
episode        transcribe   143.6          5268      3.78  
episode  write_source_srt     0.0           n/a       n/a  
episode         translate    33.1           n/a      2.68  
episode         write_srt     0.0           n/a       n/a  
episode     mux_subtitles     0.4           n/a       n/a  
episode             total   178.3                          

translation counts
clip     batch  half  fb  req
episode     16     0   0   16

ASR filter: segments dropped and shortened
clip     dropped  shortened
episode        4          1

ASR guards of the batched ctranslate2 path: spans dropped as silence and decoded again
clip     silence_dropped  redecoded
episode                0          0

Ollama timings of translation, summed over its chat requests
clip     translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
episode         33.1     5.4        3546       1.4        2567      25.7          99.7

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip     audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
episode   1422.1        16.9         107.1           13.3          43.0       8.0

preset: best

clip                 step  time s  peak RSS MiB  VRAM GiB  
episode     extract_audio     1.3           n/a       n/a  
episode        transcribe   286.8          7832      6.68  
episode  write_source_srt     0.0           n/a       n/a  
episode         translate    57.2           n/a      5.22  
episode         write_srt     0.0           n/a       n/a  
episode     mux_subtitles     0.6           n/a       n/a  
episode             total   346.0                          

translation counts
clip     batch  half  fb  req
episode     16     0   0   16

ASR filter: segments dropped and shortened
clip     dropped  shortened
episode        3          1

ASR guards of the batched ctranslate2 path: spans dropped as silence and decoded again
clip     silence_dropped  redecoded
episode                0          0

Ollama timings of translation, summed over its chat requests
clip     translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
episode         57.2     4.5        4008       3.2        2718      48.8          55.7

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip     audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
episode   1422.1         2.3         277.9            5.1          24.9       4.1

Results: benchmarks/results/alpha-acceptance-fast.json
Results: benchmarks/results/alpha-acceptance-best.json
Subtitles: benchmarks/results/alpha-acceptance-fast/
Subtitles: benchmarks/results/alpha-acceptance-best/

result JSON (one line per preset):
{"timestamp":"2026-12-05T18:32:37+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"fast","asr_model":"openai/whisper-large-v3-turbo","asr_num_beams":1,"asr_batch_size":8,"translation_model":"translategemma:4b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"translategemma:4b","ollama_host":"http://localhost:11434"},"system":{"commit":"7849865","date":"2026-12-05T19:41:25+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.1.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.3-1-cachyos","ollama":"0.40.21"},"clips":{"episode":{"asr_filter":{"dropped":4,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":8,"asr_load_seconds":16.896,"asr_decode_seconds":107.096,"translate":{"batches":16,"half_retries":0,"line_fallbacks":0,"requests":16},"translate_timing":{"load_seconds":5.374,"prompt_tokens":3546,"prompt_seconds":1.381,"output_tokens":2567,"output_seconds":25.743,"output_tokens_per_second":99.716},"seconds":178.347,"audio_seconds":1422.144,"realtime":{"transcribe":13.279,"translate":43.024,"total":7.974},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.217,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":143.626,"vram_bytes":4060086272,"vram_gib":3.781,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2879038464,"vram_reserved_bytes":3397386240,"vram_device_used_bytes":4060086272,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5267.5},"write_source_srt":{"seconds":0.004,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"translate":{"seconds":33.055,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"write_srt":{"seconds":0.006,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"mux_subtitles":{"seconds":0.44,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}}},"total":{"asr_filter":{"dropped":4,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":8,"asr_load_seconds":16.896,"asr_decode_seconds":107.096,"translate":{"batches":16,"half_retries":0,"line_fallbacks":0,"requests":16},"translate_timing":{"load_seconds":5.374,"prompt_tokens":3546,"prompt_seconds":1.381,"output_tokens":2567,"output_seconds":25.743,"output_tokens_per_second":99.716},"seconds":178.347,"audio_seconds":1422.144,"realtime":{"transcribe":13.279,"translate":43.024,"total":7.974},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.217,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":143.626,"vram_bytes":4060086272,"vram_gib":3.781,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":2879038464,"vram_reserved_bytes":3397386240,"vram_device_used_bytes":4060086272,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":5267.5},"write_source_srt":{"seconds":0.004,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"translate":{"seconds":33.055,"vram_bytes":2881948220,"vram_gib":2.684,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":2881948220,"ollama_size_vram_bytes":2881948220,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"write_srt":{"seconds":0.006,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"mux_subtitles":{"seconds":0.44,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}},"skipped":{},"failed":{},"over_limit":false,"offload":false,"mode":"episode","episode":"episode.mkv"}
{"timestamp":"2026-12-05T18:32:37+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"7849865","date":"2026-12-05T19:41:25+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.1.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.3-1-cachyos","ollama":"0.40.21"},"clips":{"episode":{"asr_filter":{"dropped":3,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":4,"asr_load_seconds":2.329,"asr_decode_seconds":277.853,"translate":{"batches":16,"half_retries":0,"line_fallbacks":0,"requests":16},"translate_timing":{"load_seconds":4.471,"prompt_tokens":4008,"prompt_seconds":3.235,"output_tokens":2718,"output_seconds":48.813,"output_tokens_per_second":55.682},"seconds":345.963,"audio_seconds":1422.144,"realtime":{"transcribe":5.118,"translate":24.874,"total":4.111},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.286,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":286.848,"vram_bytes":7170162688,"vram_gib":6.678,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7170162688,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7832.1},"write_source_srt":{"seconds":0.004,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"translate":{"seconds":57.174,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"write_srt":{"seconds":0.008,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"mux_subtitles":{"seconds":0.644,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}}},"total":{"asr_filter":{"dropped":3,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_batch_size_used":4,"asr_load_seconds":2.329,"asr_decode_seconds":277.853,"translate":{"batches":16,"half_retries":0,"line_fallbacks":0,"requests":16},"translate_timing":{"load_seconds":4.471,"prompt_tokens":4008,"prompt_seconds":3.235,"output_tokens":2718,"output_seconds":48.813,"output_tokens_per_second":55.682},"seconds":345.963,"audio_seconds":1422.144,"realtime":{"transcribe":5.118,"translate":24.874,"total":4.111},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.286,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":286.848,"vram_bytes":7170162688,"vram_gib":6.678,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6490685440,"vram_device_used_bytes":7170162688,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7832.1},"write_source_srt":{"seconds":0.004,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"translate":{"seconds":57.174,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"write_srt":{"seconds":0.008,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"mux_subtitles":{"seconds":0.644,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}}},"skipped":{},"failed":{},"over_limit":false,"offload":false,"mode":"episode","episode":"episode.mkv"}
===== END REPORT =====
