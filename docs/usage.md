# Usage

Install first: [AMD (ROCm)](install-rocm.md) or [NVIDIA (CUDA)](install-cuda.md).

```bash
uv run pewpew-syncro video.mkv
```

The pipeline runs five steps and prints progress: `extract_audio`, `transcribe`, `translate`, `write_srt`, `mux_subtitles`. Before the first step it checks ffmpeg and Ollama.

## Options

| Option | Default | Meaning |
| --- | --- | --- |
| `input_video` | required | Video file to process |
| `--source-lang` | `ja` | Spoken language (Whisper language code) |
| `--target-lang` | `de` | Subtitle language |
| `--asr-model` | `openai/whisper-large-v3` | Hugging Face Whisper checkpoint |
| `--translation-model` | `translategemma:12b` | Ollama model tag |
| `--output-dir` | `output` | Directory for all results |

The Ollama address comes from the `OLLAMA_HOST` environment variable (default `http://localhost:11434`). Without a usable GPU the speech recognition falls back to the CPU with a warning; it is very slow.

## Models

- **ASR:** any Hugging Face Whisper checkpoint, for example `openai/whisper-large-v3-turbo` (about 1.6x faster, slightly worse) or `kotoba-tech/kotoba-whisper-v2.2`. It is downloaded on first use.
- **Translation:** any Ollama tag you pulled, for example `gemma4:12b` or `qwen3:14b`. Run `ollama pull <tag>` first. `translategemma:12b` is the default; other models get a prompt that asks for numbered lines.

```bash
ollama pull qwen3:14b
uv run pewpew-syncro video.mkv --translation-model qwen3:14b
```

## Outputs

For `video.mkv` and the defaults, in `output/`:

| File | Content |
| --- | --- |
| `video.wav` | 16 kHz mono audio used for recognition |
| `video.de.srt` | Translated subtitles (at most 2 lines of 42 characters) |
| `video.de.mkv` | Video and audio copied, subtitles added as a track tagged with the target language |

The tool prints the paths of the `.srt` and the `.mkv` when it finishes.

## Web interface

```bash
uv run pewpew-syncro-web            # http://127.0.0.1:8000/
uv run pewpew-syncro-web --host 0.0.0.0 --port 8080 --jobs-dir /data/jobs
```

Open the printed URL, pick a video and the languages (defaults `ja` → `de`) and upload. Jobs run one at a time in the background. The table refreshes every 2 seconds and shows `queued`, `running` (with step `n/total` and name), `done` or `failed` (with the error message). Finished jobs offer the `.srt` and the `.mkv` for download.

Each job lives in `<jobs-dir>/<id>/` (default `web-jobs/`) with the upload and all results. Jobs are kept in memory only: after a restart the table is empty, the files stay on disk. There is no login; bind to a non-local address only on a trusted network.

| Endpoint | Purpose |
| --- | --- |
| `POST /api/jobs?filename=...&source=ja&target=de` | Upload: the raw video is the request body. Returns the job (201) |
| `GET /api/jobs`, `GET /api/jobs/<id>` | Job list and one job as JSON |
| `GET /api/jobs/<id>/srt`, `/mkv` | Download; 404 until the job is done |
| `GET /api/config` | Supported languages and the defaults |

## Troubleshooting

Errors print `Error:`, the problem, a `Fix:` line and the pages to read, and the exit code is 1. No work is done when a check fails.

| Message | Cause and fix |
| --- | --- |
| `No ffmpeg binary found` | The bundled ffmpeg is missing. Run `uv sync --extra rocm` or `uv sync --extra cuda`, or set `IMAGEIO_FFMPEG_EXE` to a system ffmpeg. |
| `ffmpeg at ... does not run` | The binary is broken or not executable. Set `IMAGEIO_FFMPEG_EXE` to a working ffmpeg. |
| `Ollama is not installed` | Install Ollama (step 3 of the install guide), then run `ollama serve`. |
| `Ollama is installed but not reachable at ...` | Start it with `ollama serve` or `systemctl start ollama`. If it listens elsewhere, set `OLLAMA_HOST`. |
| `Could not list Ollama models` | Restart Ollama. |
| `Ollama model '...' is not available` | Run `ollama pull <model>` with the tag from the message. |
| `Input video not found` | The path is wrong. |
| `No GPU available, running speech recognition on the CPU` | torch has no GPU build or no GPU is visible. Run `uv sync --extra rocm` or `--extra cuda` and repeat the verification in the install guide. |
