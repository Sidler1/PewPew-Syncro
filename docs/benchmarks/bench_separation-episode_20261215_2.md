Clip bench skipped (--episode-only): this block holds the episode run only; the clip bench and its seam comparison did not run.

Episode run: pewpew-syncro-bench --episode web-jobs/8cf6bc7bf3dd439c8381654a297a8889/Arifureta S01-E1 EngSub - Prox.mkv --separate-voice --preset best --separation-extra rocm
===== PEWPEW BENCH REPORT =====
status: ok
commit: 86c5842
date: 2026-12-15T12:13:31+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
mode: episode Arifureta S01-E1 EngSub - Prox.mkv (full pipeline, no references, output not scored)
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.8-1-cachyos
Ollama: 0.40.21

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3         qwen3.5:9b      1      4

Preset  audio_s  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  rt_total  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)  Ollama offload
best     1422.1            185.5                     43.0              634.0       2.2                 6.36                         5.22              no

best: minutes per 24-min episode 10.7 (derived: 24 min / measured total realtime factor 2.2)

preset: best

clip                                            step  time s  peak RSS MiB  VRAM GiB  
Arifureta S01-E1 EngSub - Prox         extract_audio     1.1           n/a       n/a  
Arifureta S01-E1 EngSub - Prox            transcribe   185.5          7199      6.36  
Arifureta S01-E1 EngSub - Prox      write_source_srt     0.0           n/a       n/a  
Arifureta S01-E1 EngSub - Prox             translate    43.0           n/a      5.22  
Arifureta S01-E1 EngSub - Prox             write_srt     0.0           n/a       n/a  
Arifureta S01-E1 EngSub - Prox         mux_subtitles     0.4           n/a       n/a  
Arifureta S01-E1 EngSub - Prox        separate_voice   401.8           n/a       n/a  
Arifureta S01-E1 EngSub - Prox  add_background_track     2.1           n/a       n/a  
Arifureta S01-E1 EngSub - Prox                 total   634.0                          

translation counts
clip                            batch  half  fb  req
Arifureta S01-E1 EngSub - Prox     16     0   0   16

ASR filter: segments dropped and shortened
clip                            dropped  shortened
Arifureta S01-E1 EngSub - Prox        2          1

ASR guards of the batched ctranslate2 path: spans dropped as silence and decoded again
clip                            silence_dropped  redecoded
Arifureta S01-E1 EngSub - Prox                0          0

ASR counts: VAD windows fed to Whisper; windows decoded, generate attempts and windows retried at temperature > 0 (transformers only, n/a with ctranslate2)
clip                            vad_windows  vad_window_seconds  windows_decoded  generate_attempts  fallback_windows
Arifureta S01-E1 EngSub - Prox          136               556.5              136                 68                14

Ollama timings of translation, summed over its chat requests
clip                            translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
Arifureta S01-E1 EngSub - Prox         43.0     5.3        3998       2.0        2709      35.3          76.7

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                            audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
Arifureta S01-E1 EngSub - Prox   1422.1         4.1         175.3            8.1          33.1       2.2

voice separation (worker process; VRAM n/a on the CPU)
clip                            total s  extract s  model s  mix s  VRAM reserved GiB  VRAM allocated GiB  peak RAM GiB
Arifureta S01-E1 EngSub - Prox    400.2        1.2    395.5    2.4               0.97                0.71          7.03
seams Arifureta S01-E1 EngSub - Prox (background): -36.6@297.5s, -1.3@592.5s, -18.9@887.5s, -23.2@1182.5s dB; max -1.3 dB at 592.5 s, max abs diff 0.3006 (seam disagreement of the parts before the crossfade, -120 = floor: identical parts)

separation quality (cues: own ASR transcript, not a reference; dB values: -120 = floor)
clip                            cues  cue s  voice_leakage  mix_speech_in_cues  leakage_floor  rms_ratio_db  voice_rms_in_cues_db  music_effects_loss_db  loss_speech_free_db  loss_speech_free_seconds  loss_speech_db  loss_speech_seconds
Arifureta S01-E1 EngSub - Prox   169  527.6          0.249               0.816          0.007          -1.7                  -6.0                  -24.1                -24.5                     885.7           -13.8                  8.8
note: lines the VAD dropped count as outside the cues, which raises leakage_floor

per stem
clip                                  stem  RMS in cues dB  leakage
Arifureta S01-E1 EngSub - Prox  background            -1.7    0.249
Arifureta S01-E1 EngSub - Prox       music            -8.3    0.255
Arifureta S01-E1 EngSub - Prox     effects            -4.0    0.048
per stem: RMS in cues = the stem relative to the mix inside the cues in dB, leakage = the same judge on the stem; background = music + effects; absent = the stem was not written (older run, or a model without separate stems)

skip ranges in effect (opening and ending, cut out before transcription; removed = merged seconds)
skip ranges Arifureta S01-E1 EngSub - Prox: none; removed 0.0 s

Results: benchmarks/results/separation/20261215T110218Z/episode.json
Subtitles: benchmarks/results/separation/20261215T110218Z/episode-best/

result JSON (one line per preset):
{"timestamp":"2026-12-15T11:02:18+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"vad_rescue_threshold":null,"vad_extra":null,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":true,"separation_extra":"rocm","separation_model":"bandit-plus","asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"86c5842","date":"2026-12-15T12:13:31+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.8-1-cachyos","ollama":"0.40.21"},"clips":{"Arifureta S01-E1 EngSub - Prox":{"asr_filter":{"dropped":2,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":136,"vad_window_seconds":556.5,"windows_decoded":136,"generate_attempts":68,"fallback_windows":14},"asr_batch_size_used":4,"asr_load_seconds":4.112,"asr_decode_seconds":175.271,"translate":{"batches":16,"half_retries":0,"line_fallbacks":0,"requests":16},"translate_timing":{"load_seconds":5.287,"prompt_tokens":3998,"prompt_seconds":2.0,"output_tokens":2709,"output_seconds":35.297,"output_tokens_per_second":76.748},"seconds":633.957,"audio_seconds":1422.144,"realtime":{"transcribe":8.114,"translate":33.106,"total":2.243},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.135,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":185.465,"vram_bytes":6830424064,"vram_gib":6.361,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6494879744,"vram_device_used_bytes":6830424064,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7199.2},"write_source_srt":{"seconds":0.002,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"translate":{"seconds":42.957,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"write_srt":{"seconds":0.006,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"mux_subtitles":{"seconds":0.412,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"separate_voice":{"seconds":401.847,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"add_background_track":{"seconds":2.133,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"skip":{"ranges":[],"removed_seconds":0.0},"separation":{"wall_seconds":400.22,"extract_seconds":1.16,"model_seconds":395.51,"mix_seconds":2.42,"peak_vram_reserved_gib":0.97,"peak_vram_allocated_gib":0.71,"peak_rss_gib":7.03,"seams":{"voice":[{"seam_s":297.5,"disagreement_db":6.1,"max_abs_diff":0.002619},{"seam_s":592.5,"disagreement_db":5.26,"max_abs_diff":0.302895},{"seam_s":887.5,"disagreement_db":-9.91,"max_abs_diff":0.286011},{"seam_s":1182.5,"disagreement_db":-1.33,"max_abs_diff":0.072632}],"background":[{"seam_s":297.5,"disagreement_db":-36.58,"max_abs_diff":0.032212},{"seam_s":592.5,"disagreement_db":-1.31,"max_abs_diff":0.300645},{"seam_s":887.5,"disagreement_db":-18.86,"max_abs_diff":0.191558},{"seam_s":1182.5,"disagreement_db":-23.2,"max_abs_diff":0.07268}]},"voice_rms_in_cues_db":-5.454705816652432},"separation_quality":{"cues_label":"cues: own ASR transcript, not a reference","vad_note":"lines the VAD dropped count as outside the cues, which raises leakage_floor","not_computed":null,"audio_seconds":1422.144,"cues":169,"cue_seconds":527.64,"mix_speech_in_cues":0.8163141535895688,"stems":{"background":{"rms_in_cues_db":-1.7137383322438642,"leakage":0.2485406716700772},"music":{"rms_in_cues_db":-8.295614426941857,"leakage":0.2546812220453335},"effects":{"rms_in_cues_db":-3.9530873545170464,"leakage":0.04825259646728851}},"voice_leakage":0.2485406716700772,"rms_ratio_db":-1.7137383322438642,"music_effects_loss_db":-24.08847760888254,"leakage_floor":0.007221879278061472,"voice_rms_in_cues_db":-5.9775913072056035,"loss_speech_free_db":-24.483336691918947,"loss_speech_db":-13.830508952136455,"loss_speech_free_seconds":885.724,"loss_speech_seconds":8.78}}},"total":{"asr_filter":{"dropped":2,"shortened":1},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":136,"vad_window_seconds":556.5,"windows_decoded":136,"generate_attempts":68,"fallback_windows":14},"asr_batch_size_used":4,"asr_load_seconds":4.112,"asr_decode_seconds":175.271,"translate":{"batches":16,"half_retries":0,"line_fallbacks":0,"requests":16},"translate_timing":{"load_seconds":5.287,"prompt_tokens":3998,"prompt_seconds":2.0,"output_tokens":2709,"output_seconds":35.297,"output_tokens_per_second":76.748},"seconds":633.957,"audio_seconds":1422.144,"realtime":{"transcribe":8.114,"translate":33.106,"total":2.243},"over_limit":false,"offload":false,"steps":{"extract_audio":{"seconds":1.135,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":185.465,"vram_bytes":6830424064,"vram_gib":6.361,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":5182927872,"vram_reserved_bytes":6494879744,"vram_device_used_bytes":6830424064,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":7199.2},"write_source_srt":{"seconds":0.002,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"translate":{"seconds":42.957,"vram_bytes":5606337412,"vram_gib":5.221,"vram_source":"ollama /api/ps size_vram (maximum seen while polling during the step)","vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":5606337412,"ollama_size_vram_bytes":5606337412,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"write_srt":{"seconds":0.006,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"mux_subtitles":{"seconds":0.412,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"separate_voice":{"seconds":401.847,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"add_background_track":{"seconds":2.133,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null}},"skip":{"ranges":[],"removed_seconds":0.0},"separation":{"wall_seconds":400.22,"extract_seconds":1.16,"model_seconds":395.51,"mix_seconds":2.42,"peak_vram_reserved_gib":0.97,"peak_vram_allocated_gib":0.71,"peak_rss_gib":7.03,"seams":{"voice":[{"seam_s":297.5,"disagreement_db":6.1,"max_abs_diff":0.002619},{"seam_s":592.5,"disagreement_db":5.26,"max_abs_diff":0.302895},{"seam_s":887.5,"disagreement_db":-9.91,"max_abs_diff":0.286011},{"seam_s":1182.5,"disagreement_db":-1.33,"max_abs_diff":0.072632}],"background":[{"seam_s":297.5,"disagreement_db":-36.58,"max_abs_diff":0.032212},{"seam_s":592.5,"disagreement_db":-1.31,"max_abs_diff":0.300645},{"seam_s":887.5,"disagreement_db":-18.86,"max_abs_diff":0.191558},{"seam_s":1182.5,"disagreement_db":-23.2,"max_abs_diff":0.07268}]},"voice_rms_in_cues_db":-5.454705816652432},"separation_quality":{"cues_label":"cues: own ASR transcript, not a reference","vad_note":"lines the VAD dropped count as outside the cues, which raises leakage_floor","not_computed":null,"audio_seconds":1422.144,"cues":169,"cue_seconds":527.64,"mix_speech_in_cues":0.8163141535895688,"stems":{"background":{"rms_in_cues_db":-1.7137383322438642,"leakage":0.2485406716700772},"music":{"rms_in_cues_db":-8.295614426941857,"leakage":0.2546812220453335},"effects":{"rms_in_cues_db":-3.9530873545170464,"leakage":0.04825259646728851}},"voice_leakage":0.2485406716700772,"rms_ratio_db":-1.7137383322438642,"music_effects_loss_db":-24.08847760888254,"leakage_floor":0.007221879278061472,"voice_rms_in_cues_db":-5.9775913072056035,"loss_speech_free_db":-24.483336691918947,"loss_speech_db":-13.830508952136455,"loss_speech_free_seconds":885.724,"loss_speech_seconds":8.78}},"skipped":{},"failed":{},"over_limit":false,"offload":false,"mode":"episode","episode":"Arifureta S01-E1 EngSub - Prox.mkv"}
===== END REPORT =====
