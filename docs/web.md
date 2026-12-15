# Web interface

A local web page to upload a video, follow the processing and download the subtitles, the transcript and the `.mkv`. It runs the same pipeline as the command line ([usage.md](usage.md)).

## Prerequisites

Install the project first: [AMD (ROCm)](install-rocm.md) or [NVIDIA (CUDA)](install-cuda.md). Ollama must be running with the translation model pulled. The web server needs no extra packages.

## Start

```bash
uv run --extra rocm pewpew-syncro-web     # NVIDIA: --extra cuda
```

Always pass the extra: a plain `uv run` re-syncs the environment without it and swaps torch. If that happened and torch or triton is broken, recreate the environment with `rm -rf .venv && uv sync --extra rocm` (or `--extra cuda`).

It prints `Serving on http://127.0.0.1:8000/ (Ctrl+C to stop)`. Open that URL in a browser. Ctrl+C (or SIGTERM) stops the server cleanly with exit code 0: queued jobs are marked "interrupted" and the worker thread is joined. A running job cannot be interrupted, so the server waits up to 5 seconds for it, then prints a note and exits once the current step ends.

| Option | Default | Meaning |
| --- | --- | --- |
| `--host` | `127.0.0.1` | Address to listen on |
| `--port` | `8000` | Port to listen on |
| `--jobs-dir` | `web-jobs` | Directory for the job files |

There is no login. Use a non-local `--host` (for example `0.0.0.0`) only on a trusted network.

The server refuses requests that could come from another web page with `403`:

- The `Host` header must be `localhost`, `127.0.0.1` or `[::1]` with the server's port, or the `--host` address with its port (compared case-insensitively). A request without `Host` is refused. With `--host 0.0.0.0` or `::`, the machine's host name and any IP address are accepted as well, other names are not.
- `POST`, `PUT` and `DELETE` with an `Origin` header must come from the same origin (`http`, an accepted host and the server's port). Requests without `Origin`, such as `curl`, pass; the page's own requests use relative URLs and stay same-origin.

## Use

The page has two parts: a rail on the left with the upload form and the queue summary, and the job cards on the right.

### Rail

1. **Drop zone:** drop a video on it, or click it, or focus it and press Enter or Space, to open the file picker. A dropped file that is not a video is refused with a message. The chosen file name replaces the hint text.
2. **Source and target language**, and **Quality**. The defaults are Japanese and German. The lists contain the languages the pipeline supports: `de`, `en`, `es`, `fr`, `it`, `ja`, `ko`, `nl`, `pt`, `ru`, `zh`. Quality is `Best quality` (default) or `Fast`, the presets of the command line (see [Presets](usage.md#presets)). Each job card shows its preset.
3. **Optional settings** (collapsed; it opens by itself when the opening or ending range is invalid):
   - **Series:** a series from the list (see [Series library](#series-library)); its glossary and character register are used for the translation. A job with a series has a seventh step, `suggest`, right after `translate`, that adds name and term suggestions to the series. The default is no series.
   - **Glossary:** a UTF-8 text file with one `japanese = german` pair per line, see [features/glossary.md](features/glossary.md). It is uploaded first (at most 1 MiB), then the video.
   - **Opening and ending:** start and end of each in seconds or `mm:ss` (for example `0:05` and `1:35`) to skip. Both fields of a range must be filled, or both left empty. A manual range replaces the one detected from chapters or recurring music (order manual > chapter > auto). Without a manual range the chapters of the video are used; with a series selected and at least two episodes of it processed, recurring music is detected as well, see [usage.md](usage.md#skipping-opening-and-ending). The audio and the `.mkv` keep their full length.
   - **Separate voice** (off by default): also writes the voice and the background of the audio track as two WAV stems, see [voice separation](usage.md#voice-separation). The job gets two last steps, `separate_voice` and then `add_background_track`, and its card shows `+ voice separation (<model>)` after the preset. The **Separation model** select below the checkbox picks the model, see [Separation model](#separation-model). If the separation environment is not installed, the upload is refused at once and the message under the form holds the install command to run; select it and copy it. The downloaded `.mkv` also holds the background as an extra, non-default audio track `Background (no voice)`, see [background track](usage.md#background-track); if adding it fails, the `.mkv` stays as it was and the server log has a warning, the job is still `done`.
4. **Upload:** a progress bar shows the upload; the video is streamed to disk, so large files are fine. Messages about the form appear below the bar.
5. **Queue summary:** the number of `queued`, `running`, `done` and `failed` jobs, and a line with the time of the last update (`Live: updated hh:mm:ss`) or, when the server cannot be reached, an offline notice. The page retries every 2 seconds.

### Job cards

The job list refreshes every 2 seconds, newest job first, with the job count above it. Each card shows the file name and a status tag (`queued`, `running`, `done`, `failed`), the languages, the preset, and the skipped ranges, then a lane of five nodes and a log line:

| Status | Log line | Lane |
| --- | --- | --- |
| `queued` | `Waiting in the queue.` | all nodes pending |
| `running` | `Running step n/total name`, for example `Running step 2/6 transcribe` | nodes before the current one done, the current one active, the rest pending |
| `done` | `Finished.` | all nodes done |
| `failed` | `Stopped at step n/total name` | like `running`, with the current node failed |

The nodes are **Audio**, **Speech**, **Translate**, **Subtitles** and **Video**. The steps of the job (6; 7 with a series; 8 with voice separation; 9 with both) are spread evenly over them, so a node can cover more than one step. Colours: grey is pending, teal is active, green is done and red is failed. The lane has no state for skipped steps. A `failed` job before its first step has all nodes pending.

A `done` card has the download links `.srt`, `.<source>.srt` (the transcript) and `.mkv`. With **Separate voice**, a block below the links lists the paths of the voice and background stems (`not written` when missing) and the one-line runtime, peak VRAM and peak RAM of the step; the stems are not offered for download. If the `separate_voice` step fails after the subtitles and the video were written, the job stays `done`: the three downloads work as usual and, instead of the stems, a red box says `Voice separation failed: <message>`. The `.mkv` then has no background track. When the voice stem holds little or no speech inside the cues, the card also shows a red box `Warning: voice separation removed little or no speech on this file`; the job stays `done` and all downloads work, see [Voice-stem warning](usage.md#voice-stem-warning). The value is `separation.voice_rms_in_cues_db` in the job JSON. If the `.srt` or the `.mkv` is missing, the job fails as for any other error. The **skipped** part of the card shows the ranges of a job with their source (`manual`, `chapter` or `auto`), for example `skipped opening 0:05–1:35 (manual)`; before the job is done it shows the manual ranges it was given, and it is left out when nothing was skipped.

A `failed` card has a red box with the error message.

A `done` or `failed` job has a **Delete** button. After a confirmation it removes the job from the list together with its directory, so the upload and all results are gone for good. A failed deletion is reported below the list.

A glossary with a malformed line fails the job before any step runs; the message names `glossary.txt` and the line. Fix the file and upload again. Error messages are the ones from the command line, for example a missing Ollama model; see [Troubleshooting](usage.md#troubleshooting). The ffmpeg and Ollama checks run when a job starts, so a missing tool shows up as a failed job.

Download the `.srt` (subtitles), the `.ja.srt` (transcript, named after the source language) or the `.mkv` (the source streams plus the new subtitles as the default track), see [usage.md](usage.md#outputs).

### Separation model

The select **Separation model** sits right below **Separate voice (optional)** and is enabled only while that box is ticked. Its two options are the models of the command line (`--separation-model`, see [usage.md](usage.md#voice-separation)):

| Option | Value | Notes |
| --- | --- | --- |
| BandIt Plus (default) | `bandit-plus` | Selected at first; its weights are fetched on first use |
| Bandit v2 multi (less voice left, experimental) | `bandit-v2-multi` | **Experimental and opt-in.** Its weights are never fetched by a job |

- **Parameter and default:** the page sends `separation_model` with the upload only when **Separate voice** is ticked. A request without it uses `bandit-plus`. Any other value than the two above is refused with 400 `Invalid separation_model; use one of: bandit-plus, bandit-v2-multi.` and no job is made.
- **Job JSON:** every job has a `separation_model` key (`bandit-plus` or `bandit-v2-multi`). It is stored with the job even when **Separate voice** is off; then it is not used and its weights are not checked. A `job.json` saved before the choice existed has no key and is read as `bandit-plus`; its card shows `BandIt Plus`. A `job.json` with another value is left out on load, like one with an unknown status.
- **Job card:** a job with voice separation shows `+ voice separation (BandIt Plus)` or `+ voice separation (Bandit v2 multi)` after the preset.
- **Missing weights:** with `bandit-v2-multi` the weights are checked when the job is created, together with the separation environment. If a file is missing or fails its SHA-256, the upload is refused with 409 and the message under the form names the files and the command to run once, in the repository root (the same text as on the command line):

  ```bash
  uv run pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation
  ```

  It downloads the files of that model only, from `zenodo.org` and `raw.githubusercontent.com`, and checks them; without `--only-separation` it also fetches the Whisper and Ollama models. Then upload again.
- **Inference batch size:** a web job with `bandit-v2-multi` runs the worker with `--inference-batch-size 1`, one chunk per forward pass. The founder's GPU runs of the model used 1 and peaked at 1.30 GiB VRAM; the peak VRAM with the 8 chunks per pass of the model's own config has not been measured, so a web job does not use them. A job with `bandit-plus` passes no batch size and the model's own value stays. The command line never sets it for the pipeline step.
- **What is measured:** [section 9 of the evaluation](benchmarks/separation-parts-eval.md#9-founder-gpu-run-of-2026-12-15-bandit-v2-and-overlord) reads the founder run of 2026-12-15 per clip group; the kept blocks are [Bandit v2 on seven clips](benchmarks/bench_separation-bandit-v2_20261215.md), [BandIt Plus on the Overlord clips](benchmarks/bench_separation-overlord_20261215.md) and [Bandit v2 on the Overlord clips](benchmarks/bench_separation-overlord-bandit-v2_20261215.md). The numbers have limits: Silero is the judge and does not hear shouts, nobody has listened to the stems yet, and section 9 reports a larger loss outside the cues for Bandit v2 on every clip that has both values. So no model is rated better and `bandit-plus` stays the default.

## Series library

The **Series** section below the job list holds the series library, stored in `<jobs-dir>/library.sqlite3` (the command line can use the same file with `--library`, see [usage.md](usage.md#series)). Create a series with a name, then select it to work on it:

- **Glossary** and **Character register** are tables with one editable row per entry: change the fields and click **Save**, or **Delete**. The last row adds an entry. A glossary entry has the Japanese and German term and a note; a register entry has the Japanese and German name, spelling variants and notes such as du or Sie. The Japanese side must be unique within the series. How the entries reach the prompt: [features/glossary.md](features/glossary.md#series).
- **Import** adds the entries of a glossary file (the format of [features/glossary.md](features/glossary.md)) to the glossary; entries the series already has are kept unchanged. The page shows how many were added. A malformed file is rejected with the line in the message.
- **Import characters** takes a character list (TSV, CSV or JSON, see [features/glossary.md](features/glossary.md#character-list-import)) and adds each character as a pending suggestion; nothing reaches the register before you confirm it under **Suggestions**. The file is read offline. The page shows how many were added; a bad row is reported with its position and nothing is added. An example file is [characters.example.tsv](features/characters.example.tsv).
- **Suggestions** lists the names and terms found by finished jobs of the series, with the Japanese line they occurred in, and the names of an imported character list with their spelling variants and notes (the voice actor). Edit the German side if needed and **Confirm** (names go to the register, terms to the glossary) or **Reject** (removed and not suggested again). The list is empty until a job with the series has finished or a character list is imported.

Failures are shown below the list or table they belong to. Series are never deleted from the page, and renaming is only possible through the API. Speakers and voices are not part of the series library yet.

## Jobs

- Jobs run strictly one at a time in a background thread, in submission order, because only one model fits into the GPU memory at once. Further uploads stay `queued`.
- Each job has its own directory `<jobs-dir>/<id>/` with the upload and all results (`glossary.txt` when a glossary was uploaded, `<name>.wav`, `<name>.<source>.srt`, `<name>.<target>.srt`, `<name>.<target>.mkv`). The uploaded file name is sanitized: path parts are dropped and characters other than letters, digits, `_`, `.`, `-` and spaces become `_`. The names `job.json` and `job.json.tmp` are refused.
- A finished job (`done` or `failed`) is saved as `job.json` in its directory and listed again after a restart. A directory with an upload but no `job.json` (the job never finished) is listed as `failed` with the error `interrupted`; its languages and preset were not recorded and stay empty. A job whose `job.json` cannot be read is left out with a warning.
- Job files are removed only when you delete a job, which is possible once it is `done` or `failed`. The whole directory `<jobs-dir>/<id>/` is removed; series data in `library.sqlite3` stays. A job directory that is a symbolic link is not deleted.

## HTTP endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /` | The page |
| `POST /api/glossary` | Upload a glossary: the raw file is the request body. Returns `{"token": ...}` with status 201; 411 without a body, 413 above 1 MiB |
| `POST /api/jobs?filename=...&source=ja&target=de[&preset=fast][&glossary=<token>][&series=<id>][&opening=START-END][&ending=START-END][&separate_voice=true][&separation_model=bandit-plus]` | Upload: the raw video is the request body (no multipart). The optional token from `/api/glossary` becomes `glossary.txt` next to the video, and the job uses it. `preset` is `best` (default) or `fast`. `series` is a series id; 400 when it does not exist. `opening` and `ending` are manual ranges in seconds or `mm:ss` that replace detected ones; the job returns them as `skip_opening` and `skip_ending` (`[start, end]` or `null`). `separate_voice` (`true`/`1` or `false`/`0`, default `false`) adds the [voice separation](usage.md#voice-separation) as the last steps `separate_voice` and `add_background_track` (the background track in the `.mkv`, see [usage.md](usage.md#background-track)); the job returns it as `separate_voice`. `separation_model` is `bandit-plus` (default) or `bandit-v2-multi` (experimental), the model of that step; the job returns it as `separation_model`, see [Separation model](#separation-model). The separation environment, and with `bandit-v2-multi` its weights, are checked when the job is created: if one is missing, the answer is 409 `{"error": ...}` with the install or fetch command, and no job is made. Returns the job as JSON with status 201; 400 for a bad filename, language, preset, range, `separate_voice`, `separation_model` or unknown token, 411 without a body |
| `GET /api/jobs`, `GET /api/jobs/<id>` | Job list (oldest first) and one job as JSON. `skip_ranges` lists the skipped opening and ending (`start`, `end` in seconds, `kind`, `source`) once the job is done, see [usage.md](usage.md#skipping-opening-and-ending). With `separate_voice`, a done job also has `voice_path` and `background_path` (the two stem WAVs, `null` otherwise) and `separation`: `wall_seconds`, `extract_seconds`, `model_seconds`, `mix_seconds`, `peak_vram_reserved_gib`, `peak_vram_allocated_gib`, `peak_rss_gib` (`null` where not measured, VRAM `null` on the CPU) and `summary`, the one-line text of the command line; `separation` is `null` when the step reported no figures. While the job runs, `step` is `separate_voice` and then `add_background_track` for its last two steps (`step_total` counts them). The stems are not offered for download yet. `separation_error` is the message of a failed `separate_voice` step on a job that is `done` all the same (`null` otherwise); `voice_path`, `background_path` and `separation` are then `null`. A missing separation environment is still refused at the upload, and any failure before the step fails the job |
| `GET /api/jobs/<id>/srt`, `GET /api/jobs/<id>/source-srt`, `GET /api/jobs/<id>/mkv` | Download as attachment; 404 until the job is done |
| `DELETE /api/jobs/<id>` | Delete a finished job and its directory; returns `{}` with status 200. 404 for an unknown job, 409 while it is queued or running, 500 when the directory cannot be removed |
| `GET /api/series`, `POST /api/series` | List the series (`id`, `name`); create one with the JSON body `{"name": ...}` (201, returns the id). The library endpoints below answer 400 for an invalid body or empty required field and 404 for an unknown series, entry or suggestion |
| `GET /api/series/<id>`, `PUT /api/series/<id>` | One series with `glossary`, `register` and `suggestions`; rename with `{"name": ...}` |
| `POST /api/series/<id>/glossary`, `POST /api/series/<id>/register` | Add an entry: `{"ja", "de", "note"}` or `{"name_ja", "name_de", "variants", "notes"}` (the first two required); 201 with the entry id, 400 for a duplicate or empty field |
| `PUT` and `DELETE /api/glossary/<entry>`, `/api/register/<entry>` | Change some fields of an entry; delete it. 404 for an unknown entry |
| `POST /api/series/<id>/import` | Import a glossary file sent as the raw body (at most 1 MiB); returns `{"added": n}` |
| `POST /api/series/<id>/characters[?filename=cast.json]` | Import a character list sent as the raw body (at most 1 MiB) as pending name suggestions; a `filename` ending in `.json` selects JSON, anything else is TSV or CSV. Returns `{"added": n}`; 400 names the bad row |
| `GET /api/series/<id>/suggestions` | The pending suggestions |
| `POST /api/suggestions/<id>/confirm`, `POST /api/suggestions/<id>/reject` | Confirm, with an optional edited `{"de": ...}`, or reject a suggestion |
| `GET /api/config` | Supported languages and presets, and the default source, target and preset |
