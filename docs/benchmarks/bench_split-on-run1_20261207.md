===== PEWPEW BENCH REPORT =====
status: CRASHED
commit: 31c6130
date: 2026-12-07T16:33:11+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
mode: ASR only (no translation, no Ollama)
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.7-2-cachyos
Ollama: unknown

Preset                ASR model  Translation model  Beams           Batch
best    openai/whisper-large-v3                n/a      1  4 (fallback 2)

Preset    CER  chrF  ASR runtime (s)  Translation runtime (s)  Total runtime (s)  Peak VRAM ASR (GiB)  Peak VRAM translation (GiB)
best    0.347   n/a             18.5                      n/a               18.7                15.89                          n/a

CER / chrF per clip
Clip                       best
dbz-goku-vs-vegeta  0.347 / n/a
TOTAL               0.347 / n/a

best: minutes per 24-min episode 2.3 (derived: 24 min / measured total realtime factor 10.5, ASR only)

preset: best
ASR batch size lowered after GPU out of memory (transcribe time and VRAM include the failed attempts): dbz-goku-vs-vegeta 4 -> 2

clip                  CER  chrF  start dev mean/max s  end dev mean/max s  unmatched  time s  batch  half   fb  req
dbz-goku-vs-vegeta  0.347   n/a             0.38/1.58           0.52/2.14         10    18.7    n/a   n/a  n/a  n/a
TOTAL               0.347   n/a             0.38/1.58           0.52/2.14         10    18.7    n/a   n/a  n/a  n/a

unmatched cues by cause
clip                no VAD span  span, empty text  text, unmatched
dbz-goku-vs-vegeta            9                 0                1
TOTAL                         9                 0                1

ASR filter: segments dropped and shortened
clip                dropped  shortened
dbz-goku-vs-vegeta        0          0
TOTAL                     0          0

ASR guards of the batched ctranslate2 path: spans dropped as silence and decoded again
clip                silence_dropped  redecoded
dbz-goku-vs-vegeta                0          0
TOTAL                             0          0

ASR counts: VAD windows fed to Whisper; windows decoded, generate attempts and windows retried at temperature > 0 (transformers only, n/a with ctranslate2)
clip                vad_windows  vad_window_seconds  windows_decoded  generate_attempts  fallback_windows
dbz-goku-vs-vegeta           10                40.8               10                  5                 0
TOTAL                        10                40.8               10                  5                 0

clip                         step  time s  peak RSS MiB  VRAM GiB         
dbz-goku-vs-vegeta  extract_audio     0.2           n/a       n/a         
dbz-goku-vs-vegeta     transcribe    18.5          9629     15.89  !! >8GB
TOTAL               extract_audio     0.2           n/a       n/a         
TOTAL                  transcribe    18.5          9629     15.89  !! >8GB

Ollama timings of translation, summed over its chat requests
clip                translate_s  load_s  prompt_tok  prompt_s  output_tok  output_s  output_tok/s
dbz-goku-vs-vegeta          n/a     n/a         n/a       n/a         n/a       n/a           n/a
TOTAL                       n/a     n/a         n/a       n/a         n/a       n/a           n/a

realtime factor = audio seconds / step seconds (rt_transcribe: audio seconds / asr_decode_s)
clip                audio_s  asr_load_s  asr_decode_s  rt_transcribe  rt_translate  rt_total
dbz-goku-vs-vegeta    195.3         3.1          14.3           13.6           n/a      10.5
TOTAL                 195.3         3.1          14.3           13.6           n/a      10.5

clip                   source  vocalizations  recall  speech  false-drop
dbz-goku-vs-vegeta  reference              8   0.750      16       0.000
dbz-goku-vs-vegeta        asr              8   1.000      16       0.188
TOTAL               reference              8   0.750      16       0.000
TOTAL                     asr              8   1.000      16       0.188

CRASH in preset best, clip humanity-balloons-1937, step transcribe; results above are partial.
Traceback (most recent call last):
  File "src/pewpew_syncro/benchmarks/bench.py", line 2082, in main
    code = _run(args, runs, skipped, notes, where)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/benchmarks/bench.py", line 1606, in _run
    result = benchmark_clip(
             ^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/benchmarks/bench.py", line 428, in benchmark_clip
    context = Pipeline(measured, [] if translate_only else pipeline.checks).run(context, progress)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/pipeline.py", line 76, in run
    context = step.run(context)
              ^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/benchmarks/bench.py", line 312, in run
    context = self.step.run(context)
              ^^^^^^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/steps/asr.py", line 715, in run
    segments, batch_size = _decode_with_fallback(decode, asr, audio, spans, config)
                           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/steps/asr.py", line 671, in _decode_with_fallback
    segments = transcribe(model, audio, spans, attempt)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/steps/asr.py", line 507, in _transcribe
    results = asr(
              ^^^^
  File ".venv/lib/python3.12/site-packages/transformers/pipelines/automatic_speech_recognition.py", line 295, in __call__
    return super().__call__(inputs, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/pipelines/base.py", line 1306, in __call__
    return list(final_iterator)
           ^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/pipelines/pt_utils.py", line 126, in __next__
    item = next(self.iterator)
           ^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/pipelines/pt_utils.py", line 271, in __next__
    processed = self.infer(next(self.iterator), **self.params)
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/pipelines/base.py", line 1211, in forward
    model_outputs = self._forward(model_inputs, **forward_params)
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/pipelines/automatic_speech_recognition.py", line 576, in _forward
    tokens = self.model.generate(**generate_kwargs)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/steps/asr.py", line 454, in generate_ids
    result = generate(*args, **kwargs)
             ^^^^^^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/utils/deprecation.py", line 178, in wrapped_func
    return func(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/utils/deprecation.py", line 178, in wrapped_func
    return func(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/models/whisper/generation_whisper.py", line 858, in generate
    ) = self.generate_with_fallback(
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/models/whisper/generation_whisper.py", line 1059, in generate_with_fallback
    seek_sequences, seek_outputs = self._postprocess_outputs(
                                   ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/models/whisper/generation_whisper.py", line 1169, in _postprocess_outputs
    seek_outputs["token_timestamps"] = self._extract_token_timestamps(
                                       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/models/whisper/generation_whisper.py", line 355, in _extract_token_timestamps
    matrix = weights[batch_idx, ..., : num_frames[batch_idx] // 2]
                                       ~~~~~~~~~~^^^^^^^^^^^
IndexError: index 0 is out of bounds for dimension 0 with size 0

Warning: a step used more than 8 GiB of VRAM.
Results: benchmarks/results/founder-measure/20261207T143321Z/split-on-run1.json
Subtitles: benchmarks/results/founder-measure/20261207T143321Z/split-on-run1-best/

result JSON (one line per preset):
{"timestamp":"2026-12-07T15:32:23+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":true,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":true,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"31c6130","date":"2026-12-07T16:33:11+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.7-2-cachyos","ollama":"unknown"},"clips":{"dbz-goku-vs-vegeta":{"cer":0.3468,"chrf":null,"timing":{"mean_start":0.38428571428571534,"max_start":1.5800000000000125,"mean_end":0.5200000000000028,"max_end":2.1400000000000006,"matched":14,"unmatched":10},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":40.8,"windows_decoded":10,"generate_attempts":5,"fallback_windows":0},"asr_batch_size_used":2,"asr_load_seconds":3.106,"asr_decode_seconds":14.338,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":8,"vocalizations_without_text":7,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":1.0,"speech_false_drop_rate":0.1875}},"seconds":18.664,"audio_seconds":195.303,"realtime":{"transcribe":13.621,"translate":null,"total":10.464},"over_limit":true,"offload":false,"steps":{"extract_audio":{"seconds":0.189,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":18.475,"vram_bytes":17060331520,"vram_gib":15.889,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":16116042752,"vram_reserved_bytes":16512974848,"vram_device_used_bytes":17060331520,"over_limit":true,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":9628.8}},"cer_comparable":true}},"total":{"cer":0.3468,"chrf":null,"timing":{"mean_start":0.38428571428571534,"max_start":1.5800000000000125,"mean_end":0.5200000000000028,"max_end":2.1400000000000006,"matched":14,"unmatched":10},"unmatched_cues":{"no_vad_span":9,"empty_span":0,"text_unmatched":1},"asr_filter":{"dropped":0,"shortened":0},"asr_guards":{"silence_dropped":0,"redecoded":0},"asr_counts":{"vad_windows":10,"vad_window_seconds":40.8,"windows_decoded":10,"generate_attempts":5,"fallback_windows":0},"asr_batch_size_used":2,"asr_load_seconds":3.106,"asr_decode_seconds":14.338,"translate":{"batches":0,"half_retries":0,"line_fallbacks":0,"requests":0},"translate_timing":{"load_seconds":null,"prompt_tokens":null,"prompt_seconds":null,"output_tokens":null,"output_seconds":null,"output_tokens_per_second":null},"vocalization":{"reference":{"vocalizations":8,"vocalizations_dropped":6,"vocalizations_without_text":0,"speech":16,"speech_dropped":0,"speech_without_text":0,"vocalization_recall":0.75,"speech_false_drop_rate":0.0},"asr":{"vocalizations":8,"vocalizations_dropped":8,"vocalizations_without_text":7,"speech":16,"speech_dropped":3,"speech_without_text":3,"vocalization_recall":1.0,"speech_false_drop_rate":0.1875}},"seconds":18.664,"audio_seconds":195.303,"realtime":{"transcribe":13.621,"translate":null,"total":10.464},"over_limit":true,"offload":false,"steps":{"extract_audio":{"seconds":0.189,"vram_bytes":null,"vram_gib":null,"vram_source":null,"vram_allocated_bytes":null,"vram_reserved_bytes":null,"vram_device_used_bytes":null,"over_limit":false,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":null},"transcribe":{"seconds":18.475,"vram_bytes":17060331520,"vram_gib":15.889,"vram_source":"max of torch.cuda.max_memory_reserved and device memory used (mem_get_info, sampled during the step)","vram_allocated_bytes":16116042752,"vram_reserved_bytes":16512974848,"vram_device_used_bytes":17060331520,"over_limit":true,"ollama_size_bytes":null,"ollama_size_vram_bytes":null,"cpu_bytes":0,"cpu_gib":0.0,"offload":false,"peak_rss_mib":9628.8}}},"skipped":{},"failed":{},"over_limit":true,"offload":false,"crash":{"preset":"best","clip":"humanity-balloons-1937","step":"transcribe","trace":"Traceback (most recent call last):\n  File \"src/pewpew_syncro/benchmarks/bench.py\", line 2082, in main\n    code = _run(args, runs, skipped, notes, where)\n           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/benchmarks/bench.py\", line 1606, in _run\n    result = benchmark_clip(\n             ^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/benchmarks/bench.py\", line 428, in benchmark_clip\n    context = Pipeline(measured, [] if translate_only else pipeline.checks).run(context, progress)\n              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/pipeline.py\", line 76, in run\n    context = step.run(context)\n              ^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/benchmarks/bench.py\", line 312, in run\n    context = self.step.run(context)\n              ^^^^^^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/steps/asr.py\", line 715, in run\n    segments, batch_size = _decode_with_fallback(decode, asr, audio, spans, config)\n                           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/steps/asr.py\", line 671, in _decode_with_fallback\n    segments = transcribe(model, audio, spans, attempt)\n               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/steps/asr.py\", line 507, in _transcribe\n    results = asr(\n              ^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/pipelines/automatic_speech_recognition.py\", line 295, in __call__\n    return super().__call__(inputs, **kwargs)\n           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/pipelines/base.py\", line 1306, in __call__\n    return list(final_iterator)\n           ^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/pipelines/pt_utils.py\", line 126, in __next__\n    item = next(self.iterator)\n           ^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/pipelines/pt_utils.py\", line 271, in __next__\n    processed = self.infer(next(self.iterator), **self.params)\n                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/pipelines/base.py\", line 1211, in forward\n    model_outputs = self._forward(model_inputs, **forward_params)\n                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/pipelines/automatic_speech_recognition.py\", line 576, in _forward\n    tokens = self.model.generate(**generate_kwargs)\n             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/steps/asr.py\", line 454, in generate_ids\n    result = generate(*args, **kwargs)\n             ^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/utils/deprecation.py\", line 178, in wrapped_func\n    return func(*args, **kwargs)\n           ^^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/utils/deprecation.py\", line 178, in wrapped_func\n    return func(*args, **kwargs)\n           ^^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/models/whisper/generation_whisper.py\", line 858, in generate\n    ) = self.generate_with_fallback(\n        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/models/whisper/generation_whisper.py\", line 1059, in generate_with_fallback\n    seek_sequences, seek_outputs = self._postprocess_outputs(\n                                   ^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/models/whisper/generation_whisper.py\", line 1169, in _postprocess_outputs\n    seek_outputs[\"token_timestamps\"] = self._extract_token_timestamps(\n                                       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/models/whisper/generation_whisper.py\", line 355, in _extract_token_timestamps\n    matrix = weights[batch_idx, ..., : num_frames[batch_idx] // 2]\n                                       ~~~~~~~~~~^^^^^^^^^^^\nIndexError: index 0 is out of bounds for dimension 0 with size 0\n"}}
===== END REPORT =====
