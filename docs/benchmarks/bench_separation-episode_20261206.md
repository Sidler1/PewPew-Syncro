warning: `VIRTUAL_ENV=.venv` does not match the project environment path `.venv-separation` and will be ignored; use `--active` to target the active environment instead
(null): No such file or directory
<repo>/.venv-separation/lib/python3.12/site-packages/torchmetrics/utilities/imports.py:22: UserWarning: pkg_resources is deprecated as an API. See https://setuptools.pypa.io/en/latest/pkg_resources.html. The pkg_resources package is slated for removal as early as 2025-11-30. Refrain from using this package or pin to Setuptools<81.
  from pkg_resources import DistributionNotFound, get_distribution
<repo>/.venv-separation/lib/python3.12/site-packages/asteroid/masknn/tac.py:15: SyntaxWarning: invalid escape sequence '\_'
  .. note:: Supports inputs of shape :math:`(batch, mic\_channels, features, chunk\_size, n\_chunks)`
<repo>/.venv-separation/lib/python3.12/site-packages/asteroid/masknn/tac.py:42: SyntaxWarning: invalid escape sequence '\_'
  Shape: :math:`(batch, mic\_channels, features, chunk\_size, n\_chunks)`.
Using device: cuda:0
Start from checkpoint: <repo>/benchmarks/media/bandit-plus/model_bandit_plus_dnr_sdr_11.47.chpt
Instruments: ['speech', 'music', 'effects']
Model load time: 9.36 sec
Total files found: 1. Using sample rate: 44100
BigShifts passes...:   0%|          | 0/1 [00:00<?, ?it/s]           <repo>/.venv-separation/lib/python3.12/site-packages/msst/models/bandit/core/model/bsrnn/maskestim.py:291: UserWarning: ComplexHalf support is experimental and many operators don't support it yet. (Triggered internally at /pytorch/aten/src/ATen/EmptyTensor.cpp:54.)
  masks = torch.zeros(
Elapsed time: 384.16 seconds.
{
  "input": "benchmarks/results/episode.mkv",
  "start": null,
  "length": null,
  "device": "cuda:0 (AMD Radeon Graphics)",
  "audio_seconds": 1422.14,
  "wall_seconds": 394.62,
  "seconds_per_audio_minute": 16.65,
  "episode_24min_seconds": 399.6,
  "peak_vram_reserved_gib": 0.97,
  "peak_vram_allocated_gib": 0.71,
  "vram_limit_gib": 8,
  "vram_within_limit": true,
  "peak_rss_gib": 10.26,
  "error": null
}
