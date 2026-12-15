"""Local web server: upload a video, watch the job, download the results."""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import shutil
import signal
import socket
import tempfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from pewpew_syncro import skip
from pewpew_syncro.config import (
    DEFAULT_PRESET,
    DEFAULT_SEPARATION_MODEL,
    PRESETS,
    SEPARATION_MODELS,
    Config,
)
from pewpew_syncro.library import Library
from pewpew_syncro.separation import SeparationError
from pewpew_syncro.steps.translate import LANGUAGE_NAMES
from pewpew_syncro.web.jobs import LIBRARY_NAME, JobQueue, JobStatus

_JOB_PATH = re.compile(r"^/api/jobs/([0-9a-f]+)(?:/(srt|source-srt|mkv))?$")
_UNSAFE_NAME = re.compile(r"[^\w.\- ]")
_SERIES_PATH = re.compile(r"^/api/series(?:/(\d+)(?:/(glossary|register|suggestions|import|characters))?)?$")
_ENTRY_PATH = re.compile(r"^/api/(glossary|register)/(\d+)$")
_SUGGESTION_PATH = re.compile(r"^/api/suggestions/(\d+)/(confirm|reject)$")
# Fields of a library entry; the first two are required.
_ENTRY_FIELDS = {"glossary": ("ja", "de", "note"), "register": ("name_ja", "name_de", "variants", "notes")}
# Spellings of the boolean query parameter `separate_voice`.
_BOOLEANS = {"true": True, "1": True, "false": False, "0": False}
_LOOPBACK_NAMES =("localhost", "127.0.0.1", "::1")
_WILDCARD_ADDRESSES = ("", "0.0.0.0", "::")
STOP_WAIT_SECONDS = 5
MAX_GLOSSARY_BYTES = 1024 * 1024
MAX_JSON_BYTES = 64 * 1024


def sanitize_filename(name: str) -> str:
    """Keep word characters, dots, dashes and spaces; the result has no path parts."""
    return _UNSAFE_NAME.sub("_", Path(name.replace("\\", "/")).name).strip(" .")


def _manual_range(query: dict[str, list[str]], name: str) -> tuple[float, float] | None:
    """The `START-END` of the query parameter `name` in seconds; None when it is not given."""
    text = query.get(name, [""])[0]
    if not text:
        return None
    try:
        return skip.parse_range(text)
    except ValueError as err:
        raise ValueError(f"Skipped {name}: {err}") from None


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

    def _allowed(self, origin_checked: bool) -> bool:
        """Answer 403 and return False for a foreign Host, or, when `origin_checked`, a cross-site Origin.

        A page on another site, also one that rebinds its DNS name to this machine, must not reach the API.
        Requests without Origin (command-line clients) pass.
        """
        host, origin = self.headers.get("Host"), self.headers.get("Origin")
        if not self.server.accepts(host):
            message = "Host not allowed."
        elif origin_checked and origin is not None and not self.server.accepts(origin, is_origin=True):
            message = "Cross-site request refused."
        else:
            return True
        self.close_connection = True
        self._error(HTTPStatus.FORBIDDEN, message)
        return False

    def do_GET(self) -> None:
        if not self._allowed(False):
            return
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
        elif not self._library("GET", path):
            self._error(HTTPStatus.NOT_FOUND, "Not found.")

    def _get_job(self, job_id: str, kind: str | None) -> None:
        job = self.server.jobs.get(job_id)
        if job is None:
            self._error(HTTPStatus.NOT_FOUND, "Unknown job.")
        elif kind is None:
            self._json(HTTPStatus.OK, job.to_dict())
        else:
            path = {"srt": job.srt_path, "source-srt": job.source_srt_path, "mkv": job.mkv_path}[kind]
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
        if not self._allowed(True):
            return
        url = urlsplit(self.path)
        if url.path == "/api/jobs":
            self._post_job(parse_qs(url.query))
        elif url.path == "/api/glossary":
            self._post_glossary()
        elif not self._library("POST", url.path):
            self._error(HTTPStatus.NOT_FOUND, "Not found.")

    def do_PUT(self) -> None:
        if not self._allowed(True):
            return
        if not self._library("PUT", urlsplit(self.path).path):
            self._error(HTTPStatus.NOT_FOUND, "Not found.")

    def do_DELETE(self) -> None:
        if not self._allowed(True):
            return
        path = urlsplit(self.path).path
        if (match := _JOB_PATH.match(path)) and match.group(2) is None:
            self._delete_job(match.group(1))
        elif not self._library("DELETE", path):
            self._error(HTTPStatus.NOT_FOUND, "Not found.")

    def _delete_job(self, job_id: str) -> None:
        try:
            self.server.jobs.delete(job_id)
        except KeyError:
            self._error(HTTPStatus.NOT_FOUND, "Unknown job.")
        except ValueError as err:
            self._error(HTTPStatus.CONFLICT, str(err))
        except OSError as err:
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"{err} Fix the job directory, then try again.")
        else:
            self._json(HTTPStatus.OK, {})

    def _json_body(self, required: bool = True) -> dict:
        """The JSON object of the request body; ValueError when it is missing or not an object."""
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or int(length) == 0:
            if required:
                raise ValueError("Send a JSON object as the request body.")
            return {}
        if int(length) > MAX_JSON_BYTES:
            self.close_connection = True
            raise ValueError(f"The request is larger than {MAX_JSON_BYTES // 1024} KiB.")
        try:
            body = json.loads(self.rfile.read(int(length)))
        except ValueError:
            raise ValueError("The request body is not valid JSON.") from None
        if not isinstance(body, dict) or not all(isinstance(value, str) for value in body.values()):
            raise ValueError("The request body must be a JSON object with text values.")
        return body

    def _library(self, method: str, path: str) -> bool:
        """Series library endpoints; False when `path` is none of them."""
        routes = (_SERIES_PATH, _ENTRY_PATH, _SUGGESTION_PATH)
        match = next((m for route in routes if (m := route.match(path))), None)
        if match is None:
            return False
        try:
            status, data = self._library_call(method, match)
        except KeyError as err:
            self._error(HTTPStatus.NOT_FOUND, str(err.args[0]))
        except ValueError as err:
            self._error(HTTPStatus.BAD_REQUEST, str(err))
        except OSError as err:
            self.close_connection = True
            self._error(HTTPStatus.BAD_REQUEST, f"Request failed: {err}")
        else:
            if status is None:
                self._error(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")
            else:
                self._json(status, data)
        return True

    def _library_call(self, method: str, match: re.Match) -> tuple[int | None, object]:
        library, route = self.server.library, match.re
        ok = HTTPStatus.OK
        if route is _SERIES_PATH:
            series, part = (int(match.group(1)) if match.group(1) else None), match.group(2)
            if series is None:
                if method == "GET":
                    return ok, library.list_series()
                if method == "POST":
                    return HTTPStatus.CREATED, {"id": library.create_series(self._json_body().get("name", ""))}
            elif part is None:
                if method == "GET":
                    return ok, library.get_series(series)
                if method == "PUT":
                    library.rename_series(series, self._json_body().get("name", ""))
                    return ok, {}
            elif part == "suggestions" and method == "GET":
                return ok, library.get_series(series)["suggestions"]
            elif part == "import" and method == "POST":
                return ok, {"added": self._import_file(series, "glossary.txt", library.import_glossary)}
            elif part == "characters" and method == "POST":
                return ok, {"added": self._import_file(series, self._characters_filename(), library.import_characters)}
            elif part in ("glossary", "register") and method == "POST":
                add = library.add_glossary_entry if part == "glossary" else library.add_register_entry
                return HTTPStatus.CREATED, {"id": add(series, **self._entry_body(part, required=True))}
        elif route is _ENTRY_PATH:
            kind, entry = match.group(1), int(match.group(2))
            if method == "PUT":
                update = library.update_glossary_entry if kind == "glossary" else library.update_register_entry
                update(entry, **self._entry_body(kind))
                return ok, {}
            if method == "DELETE":
                (library.delete_glossary_entry if kind == "glossary" else library.delete_register_entry)(entry)
                return ok, {}
        elif method == "POST":
            suggestion = int(match.group(1))
            if match.group(2) == "reject":
                library.reject_suggestion(suggestion)
            else:
                library.confirm_suggestion(suggestion, self._json_body(required=False).get("de"))
            return ok, {}
        return None, None

    def _entry_body(self, kind: str, required: bool = False) -> dict:
        """The JSON body of a glossary or register entry, checked against the fields of `kind`."""
        fields, body = _ENTRY_FIELDS[kind], self._json_body()
        if set(body) - set(fields) or (required and not set(fields[:2]) <= set(body)):
            need = f"Send {' and '.join(fields[:2])}; optional: {', '.join(fields[2:])}." if required else ""
            raise ValueError(need or f"Send some of: {', '.join(fields)}.")
        return body

    def _characters_filename(self) -> str:
        """`characters.json` when the query says `filename=....json` (the format follows the suffix), else a TSV name."""
        name = parse_qs(urlsplit(self.path).query).get("filename", [""])[0]
        return "characters.json" if name.lower().endswith(".json") else "characters.tsv"

    def _import_file(self, series: int, filename: str, importer) -> int:
        """Run `importer(series, path)` on the request body saved as `filename`; returns how many were added."""
        what = "glossary" if filename == "glossary.txt" else "character list"
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or int(length) == 0:
            raise ValueError(f"Send the {what} file as the request body.")
        if int(length) > MAX_GLOSSARY_BYTES:
            self.close_connection = True
            raise ValueError(f"The {what} is larger than {MAX_GLOSSARY_BYTES // 1024} KiB; use a smaller file.")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / filename
            path.write_bytes(self.rfile.read(int(length)))
            try:
                return importer(series, path)
            except ValueError as err:
                raise ValueError(str(err).replace(str(path), filename)) from None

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
        series = query.get("series", [""])[0]
        separate = query.get("separate_voice", ["false"])[0].lower()
        separation_model = query.get("separation_model", [DEFAULT_SEPARATION_MODEL])[0]
        length = self.headers.get("Content-Length", "")
        try:
            ranges = {name: _manual_range(query, name) for name in ("opening", "ending")}
        except ValueError as err:
            self._error(HTTPStatus.BAD_REQUEST, str(err))
            return
        if not filename:
            self._error(HTTPStatus.BAD_REQUEST, "Missing or invalid filename.")
        elif source not in LANGUAGE_NAMES or target not in LANGUAGE_NAMES:
            self._error(
                HTTPStatus.BAD_REQUEST,
                f"Unsupported language; use one of: {', '.join(sorted(LANGUAGE_NAMES))}.",
            )
        elif preset not in PRESETS:
            self._error(HTTPStatus.BAD_REQUEST, f"Unknown preset; use one of: {', '.join(PRESETS)}.")
        elif series and not series.isdigit():
            self._error(HTTPStatus.BAD_REQUEST, "Unknown series; choose one from the list.")
        elif separate not in _BOOLEANS:
            self._error(HTTPStatus.BAD_REQUEST, "Invalid separate_voice; use true or false.")
        elif separation_model not in SEPARATION_MODELS:
            self._error(
                HTTPStatus.BAD_REQUEST, f"Invalid separation_model; use one of: {', '.join(SEPARATION_MODELS)}."
            )
        elif not length.isdigit() or int(length) == 0:
            self._error(HTTPStatus.LENGTH_REQUIRED, "Send the video as the request body.")
        else:
            try:
                job = self.server.jobs.submit(
                    filename, source, target, _Body(self.rfile, int(length)), glossary, preset,
                    int(series) if series else None,
                    ranges["opening"], ranges["ending"], _BOOLEANS[separate],
                    separation_model,
                )
            except SeparationError as err:
                # The check ran before the upload was read: the message names the install command.
                self.close_connection = True
                self._error(HTTPStatus.CONFLICT, str(err))
                return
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
        self.library = Library(jobs.base_dir / LIBRARY_NAME)
        bound, self.port = address[0], self.server_address[1]
        self._names = {name for name in (*_LOOPBACK_NAMES, bound.lower()) if name not in _WILDCARD_ADDRESSES}
        self._any_address = bound in _WILDCARD_ADDRESSES
        if self._any_address:
            self._names.add(socket.gethostname().lower())

    def accepts(self, value: str | None, is_origin: bool = False) -> bool:
        """Whether a Host header (or, with `is_origin`, an Origin header) names this server.

        Accepted: localhost, 127.0.0.1 and [::1], the --host address, all with the server's port. Bound to
        0.0.0.0 or ::, also the machine's host name and any IP address (a DNS-rebinding page needs a name).
        """
        if not value:
            return False
        try:
            url = urlsplit(value if is_origin else f"//{value}")
            name, port = (url.hostname or "").lower(), url.port or 80
        except ValueError:
            return False
        if (is_origin and url.scheme != "http") or url.path or url.username is not None:
            return False
        if port != self.port or not name:
            return False
        if name in self._names:
            return True
        if self._any_address:
            try:
                ipaddress.ip_address(name)
            except ValueError:
                return False
            return True
        return False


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
