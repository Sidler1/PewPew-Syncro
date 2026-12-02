"""Local web server: upload a video, watch the job, download the results."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import signal
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from pewpew_syncro.config import DEFAULT_PRESET, PRESETS, Config
from pewpew_syncro.steps.translate import LANGUAGE_NAMES
from pewpew_syncro.web.jobs import JobQueue, JobStatus

_JOB_PATH = re.compile(r"^/api/jobs/([0-9a-f]+)(?:/(srt|mkv))?$")
_UNSAFE_NAME = re.compile(r"[^\w.\- ]")
STOP_WAIT_SECONDS = 5
MAX_GLOSSARY_BYTES = 1024 * 1024


def sanitize_filename(name: str) -> str:
    """Keep word characters, dots, dashes and spaces; the result has no path parts."""
    return _UNSAFE_NAME.sub("_", Path(name.replace("\\", "/")).name).strip(" .")


class _Body:
    """The request body as a file object that stops at Content-Length."""

    def __init__(self, stream, length: int):
        self._stream = stream
        self._left = length

    def read(self, size: int = -1) -> bytes:
        if self._left <= 0:
            return b""
        size = self._left if size < 0 else min(size, self._left)
        chunk = self._stream.read(size)
        if not chunk:
            raise ConnectionError("The upload ended before Content-Length bytes arrived.")
        self._left -= len(chunk)
        return chunk


class Handler(BaseHTTPRequestHandler):
    server: JobServer

    def log_message(self, format: str, *args: object) -> None:
        pass

    def _send(self, status: int, body: bytes, content_type: str, headers: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: object) -> None:
        self._send(status, json.dumps(data).encode(), "application/json")

    def _error(self, status: int, message: str) -> None:
        self._json(status, {"error": message})

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/":
            page = resources.files("pewpew_syncro.web").joinpath("index.html").read_bytes()
            self._send(HTTPStatus.OK, page, "text/html; charset=utf-8")
        elif path == "/api/config":
            defaults = Config(input_video=Path())
            self._json(
                HTTPStatus.OK,
                {
                    "languages": LANGUAGE_NAMES,
                    "source": defaults.source_lang,
                    "target": defaults.target_lang,
                    "presets": list(PRESETS),
                    "preset": DEFAULT_PRESET,
                },
            )
        elif path == "/api/jobs":
            self._json(HTTPStatus.OK, [job.to_dict() for job in self.server.jobs.list()])
        elif match := _JOB_PATH.match(path):
            self._get_job(*match.groups())
        else:
            self._error(HTTPStatus.NOT_FOUND, "Not found.")

    def _get_job(self, job_id: str, kind: str | None) -> None:
        job = self.server.jobs.get(job_id)
        if job is None:
            self._error(HTTPStatus.NOT_FOUND, "Unknown job.")
        elif kind is None:
            self._json(HTTPStatus.OK, job.to_dict())
        else:
            path = job.srt_path if kind == "srt" else job.mkv_path
            if job.status != JobStatus.DONE or path is None or not path.is_file():
                self._error(HTTPStatus.NOT_FOUND, "The file is not available.")
            else:
                self._send_file(path)

    def _send_file(self, path: Path) -> None:
        content_type = "application/x-subrip" if path.suffix == ".srt" else "video/x-matroska"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(path.stat().st_size))
        self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(path.name)}")
        self.end_headers()
        with path.open("rb") as source:
            shutil.copyfileobj(source, self.wfile)

    def do_POST(self) -> None:
        url = urlsplit(self.path)
        if url.path == "/api/jobs":
            self._post_job(parse_qs(url.query))
        elif url.path == "/api/glossary":
            self._post_glossary()
        else:
            self._error(HTTPStatus.NOT_FOUND, "Not found.")

    def _post_glossary(self) -> None:
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or int(length) == 0:
            self._error(HTTPStatus.LENGTH_REQUIRED, "Send the glossary file as the request body.")
        elif int(length) > MAX_GLOSSARY_BYTES:
            self.close_connection = True
            self._error(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                f"The glossary is larger than {MAX_GLOSSARY_BYTES // 1024} KiB; use a smaller file.",
            )
        else:
            try:
                token = self.server.jobs.stage_glossary(_Body(self.rfile, int(length)))
            except OSError as err:
                self.close_connection = True
                self._error(HTTPStatus.BAD_REQUEST, f"Glossary upload failed: {err}")
                return
            self._json(HTTPStatus.CREATED, {"token": token})

    def _post_job(self, query: dict[str, list[str]]) -> None:
        filename = sanitize_filename(query.get("filename", [""])[0])
        source = query.get("source", [""])[0]
        target = query.get("target", [""])[0]
        glossary = query.get("glossary", [None])[0]
        preset = query.get("preset", [DEFAULT_PRESET])[0]
        length = self.headers.get("Content-Length", "")
        if not filename:
            self._error(HTTPStatus.BAD_REQUEST, "Missing or invalid filename.")
        elif source not in LANGUAGE_NAMES or target not in LANGUAGE_NAMES:
            self._error(
                HTTPStatus.BAD_REQUEST,
                f"Unsupported language; use one of: {', '.join(sorted(LANGUAGE_NAMES))}.",
            )
        elif preset not in PRESETS:
            self._error(HTTPStatus.BAD_REQUEST, f"Unknown preset; use one of: {', '.join(PRESETS)}.")
        elif not length.isdigit() or int(length) == 0:
            self._error(HTTPStatus.LENGTH_REQUIRED, "Send the video as the request body.")
        else:
            try:
                job = self.server.jobs.submit(
                    filename, source, target, _Body(self.rfile, int(length)), glossary, preset
                )
            except ValueError as err:
                self.close_connection = True
                self._error(HTTPStatus.BAD_REQUEST, str(err))
                return
            except OSError as err:
                self.close_connection = True
                self._error(HTTPStatus.BAD_REQUEST, f"Upload failed: {err}")
                return
            self._json(HTTPStatus.CREATED, job.to_dict())


class JobServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int], jobs: JobQueue):
        super().__init__(address, Handler)
        self.jobs = jobs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pewpew-syncro-web", description="Local web interface for pewpew-syncro."
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--jobs-dir", type=Path, default=Path("web-jobs"))
    args = parser.parse_args(argv)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    jobs = JobQueue(args.jobs_dir)
    try:
        with JobServer((args.host, args.port), jobs) as server:
            host, port = server.server_address[:2]
            print(f"Serving on http://{host}:{port}/ (Ctrl+C to stop)", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping.", flush=True)
    finally:
        jobs.close(STOP_WAIT_SECONDS)
        if jobs.alive:
            print("A job is still running; exiting when its current step ends.", flush=True)
    return 0
