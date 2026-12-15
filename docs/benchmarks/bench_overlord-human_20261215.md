Subtitle offset per clip (python -m pewpew_syncro.benchmarks.overlord_prepare; the offset is in benchmarks/clips/overlord-ranges.json):
overlord-dialogue: applied offset +0.00 s, best +0.26 s, overlap at applied 89%, at best 92%: ok (within 0.3 s); offset +0.00 s written to overlord-ranges.json
overlord-fight: applied offset +0.36 s, best +0.00 s, overlap at applied 88%, at best 88%: ok (within 0.3 s); offset +0.36 s written to overlord-ranges.json
overlord-quiet: applied offset +0.00 s, best -1.88 s, overlap at applied 83%, at best 85%: WEAK estimate (low or flat overlap, the VAD is less reliable here), not applied; check by ear; offset +0.00 s written to overlord-ranges.json
overlord-music: applied offset +0.00 s, best -2.36 s, overlap at applied 58%, at best 58%: WEAK estimate (low or flat overlap, the VAD is less reliable here), not applied; check by ear; offset +0.00 s written to overlord-ranges.json

===== PEWPEW BENCH REPORT =====
status: CRASHED
commit: 591ef9f-dirty
modified: benchmarks/clips/overlord-ranges.json
date: 2026-12-15T02:33:53+01:00
presets: best
VAD: threshold 0.5, pad 30 ms (vad true), merge gap 1 s, min speech 250 ms
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
torch: 2.15.0+rocm7.14 (HIP 7.14.60850, CUDA none), system ROCm 10.2.0 (/opt/rocm, not the torch HIP)
env: none
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.8-1-cachyos
Ollama: 0.40.21

Preset                ASR model  Translation model  Beams  Batch
best    openai/whisper-large-v3         qwen3.5:9b      1      4

CRASH in preset best, clip overlord-dialogue, step transcribe; results above are partial.
Traceback (most recent call last):
  File ".venv/lib/python3.12/site-packages/transformers/utils/import_utils.py", line 2722, in __getattr__
    module = self._get_module(self._class_to_module[name])
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/transformers/utils/import_utils.py", line 2953, in _get_module
    raise e
  File ".venv/lib/python3.12/site-packages/transformers/utils/import_utils.py", line 2951, in _get_module
    return importlib.import_module("." + module_name, self.__name__)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "~/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/lib/python3.12/importlib/__init__.py", line 90, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<frozen importlib._bootstrap>", line 1387, in _gcd_import
  File "<frozen importlib._bootstrap>", line 1360, in _find_and_load
  File "<frozen importlib._bootstrap>", line 1331, in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 935, in _load_unlocked
  File "<frozen importlib._bootstrap_external>", line 999, in exec_module
  File "<frozen importlib._bootstrap>", line 488, in _call_with_frames_removed
  File ".venv/lib/python3.12/site-packages/transformers/models/auto/processing_auto.py", line 25, in <module>
    from ...image_processing_utils import ImageProcessingMixin
  File ".venv/lib/python3.12/site-packages/transformers/image_processing_utils.py", line 34, in <module>
    from .processing_utils import ImagesKwargs, Unpack
  File ".venv/lib/python3.12/site-packages/transformers/processing_utils.py", line 96, in <module>
    from .modeling_utils import PreTrainedAudioTokenizerBase
  File ".venv/lib/python3.12/site-packages/transformers/modeling_utils.py", line 77, in <module>
    from .integrations.finegrained_fp8 import ALL_FP8_EXPERTS_FUNCTIONS
  File ".venv/lib/python3.12/site-packages/transformers/integrations/finegrained_fp8.py", line 30, in <module>
    from .deepgemm import (
  File ".venv/lib/python3.12/site-packages/transformers/integrations/deepgemm.py", line 143, in <module>
    @torch._dynamo.assume_constant_result
     ^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/torch/__init__.py", line 3459, in __getattr__
    return importlib.import_module(f".{name}", __name__)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "~/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/lib/python3.12/importlib/__init__.py", line 90, in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File ".venv/lib/python3.12/site-packages/torch/_dynamo/__init__.py", line 13, in <module>
    from . import (
  File ".venv/lib/python3.12/site-packages/torch/_dynamo/aot_compile.py", line 22, in <module>
    from torch._dynamo.convert_frame import GraphRuntimeEnv
  File ".venv/lib/python3.12/site-packages/torch/_dynamo/convert_frame.py", line 63, in <module>
    from torch._dynamo.symbolic_convert import TensorifyState
  File ".venv/lib/python3.12/site-packages/torch/_dynamo/symbolic_convert.py", line 55, in <module>
    from torch._dynamo.exc import (
  File ".venv/lib/python3.12/site-packages/torch/_dynamo/exc.py", line 72, in <module>
    from .utils import counters, format_source_range
  File ".venv/lib/python3.12/site-packages/torch/_dynamo/utils.py", line 3047, in <module>
    common_constant_types.add(triton.language.dtype)
                              ^^^^^^^^^^^^^^^
AttributeError: module 'triton' has no attribute 'language'

The above exception was the direct cause of the following exception:

Traceback (most recent call last):
  File "src/pewpew_syncro/benchmarks/bench.py", line 1982, in main
    code = _run(args, runs, skipped, notes, where)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/benchmarks/bench.py", line 1762, in _run
    result = benchmark_clip(
             ^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/benchmarks/bench.py", line 446, in benchmark_clip
    context = Pipeline(measured, [] if translate_only else pipeline.checks).run(context, progress)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/pipeline.py", line 83, in run
    context = step.run(context)
              ^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/benchmarks/bench.py", line 330, in run
    context = self.step.run(context)
              ^^^^^^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/steps/asr.py", line 960, in run
    asr = _load_ct2(config, device) if ctranslate2 else _load_asr(config, device)
                                                        ^^^^^^^^^^^^^^^^^^^^^^^^^
  File "src/pewpew_syncro/steps/asr.py", line 487, in _load_asr
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline
  File ".venv/lib/python3.12/site-packages/transformers/utils/import_utils.py", line 2810, in __getattr__
    raise ModuleNotFoundError(import_error_message) from e
ModuleNotFoundError: Could not import module 'AutoProcessor'. Are this object's requirements defined correctly? Set the logging verbosity to DEBUG for the original import error.

Results: benchmarks/results/founder-measure/20261215T011544Z/overlord-human.json

result JSON (one line per preset):
{"timestamp":"2026-12-15T01:33:50+00:00","settings":{"source_lang":"ja","target_lang":"de","preset":"best","asr_model":"openai/whisper-large-v3","asr_num_beams":1,"asr_batch_size":4,"translation_model":"qwen3.5:9b","asr_backend":"transformers","asr_redecode":false,"asr_split_at_gaps":false,"translation_context":0,"translation_context_mode":"translated","vad":true,"vad_threshold":0.5,"vad_pad_ms":30,"vad_min_speech_ms":250,"vad_merge_gap_s":1.0,"vad_rescue_threshold":null,"vad_extra":null,"ollama_host":"http://localhost:11434","device":"cuda","skip_opening":null,"skip_ending":null,"separate_voice":false,"separation_extra":null,"separation_model":"bandit-plus","asr_device":"cuda","glossary":false,"translate_only":false,"asr_only":false,"vram_limit_gb":8.0,"vram_unit":"GiB (2^30 bytes)"},"backend":{"torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":null,"gpu":"AMD Radeon RX 9070","ollama_model":"qwen3.5:9b","ollama_host":"http://localhost:11434"},"system":{"commit":"591ef9f-dirty","modified":"benchmarks/clips/overlord-ranges.json","date":"2026-12-15T02:33:53+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.8-1-cachyos","ollama":"0.40.21"},"clips":{},"total":null,"skipped":{},"failed":{},"over_limit":false,"offload":false,"crash":{"preset":"best","clip":"overlord-dialogue","step":"transcribe","trace":"Traceback (most recent call last):\n  File \".venv/lib/python3.12/site-packages/transformers/utils/import_utils.py\", line 2722, in __getattr__\n    module = self._get_module(self._class_to_module[name])\n             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/transformers/utils/import_utils.py\", line 2953, in _get_module\n    raise e\n  File \".venv/lib/python3.12/site-packages/transformers/utils/import_utils.py\", line 2951, in _get_module\n    return importlib.import_module(\".\" + module_name, self.__name__)\n           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"~/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/lib/python3.12/importlib/__init__.py\", line 90, in import_module\n    return _bootstrap._gcd_import(name[level:], package, level)\n           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"<frozen importlib._bootstrap>\", line 1387, in _gcd_import\n  File \"<frozen importlib._bootstrap>\", line 1360, in _find_and_load\n  File \"<frozen importlib._bootstrap>\", line 1331, in _find_and_load_unlocked\n  File \"<frozen importlib._bootstrap>\", line 935, in _load_unlocked\n  File \"<frozen importlib._bootstrap_external>\", line 999, in exec_module\n  File \"<frozen importlib._bootstrap>\", line 488, in _call_with_frames_removed\n  File \".venv/lib/python3.12/site-packages/transformers/models/auto/processing_auto.py\", line 25, in <module>\n    from ...image_processing_utils import ImageProcessingMixin\n  File \".venv/lib/python3.12/site-packages/transformers/image_processing_utils.py\", line 34, in <module>\n    from .processing_utils import ImagesKwargs, Unpack\n  File \".venv/lib/python3.12/site-packages/transformers/processing_utils.py\", line 96, in <module>\n    from .modeling_utils import PreTrainedAudioTokenizerBase\n  File \".venv/lib/python3.12/site-packages/transformers/modeling_utils.py\", line 77, in <module>\n    from .integrations.finegrained_fp8 import ALL_FP8_EXPERTS_FUNCTIONS\n  File \".venv/lib/python3.12/site-packages/transformers/integrations/finegrained_fp8.py\", line 30, in <module>\n    from .deepgemm import (\n  File \".venv/lib/python3.12/site-packages/transformers/integrations/deepgemm.py\", line 143, in <module>\n    @torch._dynamo.assume_constant_result\n     ^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/torch/__init__.py\", line 3459, in __getattr__\n    return importlib.import_module(f\".{name}\", __name__)\n           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"~/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/lib/python3.12/importlib/__init__.py\", line 90, in import_module\n    return _bootstrap._gcd_import(name[level:], package, level)\n           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \".venv/lib/python3.12/site-packages/torch/_dynamo/__init__.py\", line 13, in <module>\n    from . import (\n  File \".venv/lib/python3.12/site-packages/torch/_dynamo/aot_compile.py\", line 22, in <module>\n    from torch._dynamo.convert_frame import GraphRuntimeEnv\n  File \".venv/lib/python3.12/site-packages/torch/_dynamo/convert_frame.py\", line 63, in <module>\n    from torch._dynamo.symbolic_convert import TensorifyState\n  File \".venv/lib/python3.12/site-packages/torch/_dynamo/symbolic_convert.py\", line 55, in <module>\n    from torch._dynamo.exc import (\n  File \".venv/lib/python3.12/site-packages/torch/_dynamo/exc.py\", line 72, in <module>\n    from .utils import counters, format_source_range\n  File \".venv/lib/python3.12/site-packages/torch/_dynamo/utils.py\", line 3047, in <module>\n    common_constant_types.add(triton.language.dtype)\n                              ^^^^^^^^^^^^^^^\nAttributeError: module 'triton' has no attribute 'language'\n\nThe above exception was the direct cause of the following exception:\n\nTraceback (most recent call last):\n  File \"src/pewpew_syncro/benchmarks/bench.py\", line 1982, in main\n    code = _run(args, runs, skipped, notes, where)\n           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/benchmarks/bench.py\", line 1762, in _run\n    result = benchmark_clip(\n             ^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/benchmarks/bench.py\", line 446, in benchmark_clip\n    context = Pipeline(measured, [] if translate_only else pipeline.checks).run(context, progress)\n              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/pipeline.py\", line 83, in run\n    context = step.run(context)\n              ^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/benchmarks/bench.py\", line 330, in run\n    context = self.step.run(context)\n              ^^^^^^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/steps/asr.py\", line 960, in run\n    asr = _load_ct2(config, device) if ctranslate2 else _load_asr(config, device)\n                                                        ^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"src/pewpew_syncro/steps/asr.py\", line 487, in _load_asr\n    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline\n  File \".venv/lib/python3.12/site-packages/transformers/utils/import_utils.py\", line 2810, in __getattr__\n    raise ModuleNotFoundError(import_error_message) from e\nModuleNotFoundError: Could not import module 'AutoProcessor'. Are this object's requirements defined correctly? Set the logging verbosity to DEBUG for the original import error.\n"}}
===== END REPORT =====
