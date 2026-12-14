"""A small OpenSubtitles.com REST API client on the standard library.

Facts and sources: docs/features/opensubtitles.md. All HTTP goes through one `Transport` function, so tests never
touch the network. Credentials come from the environment only and stay in memory; the key, password and token never
appear in an exception message, repr or log line.
"""

from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from importlib import metadata
from urllib.parse import quote_plus, urljoin, urlsplit

log = logging.getLogger(__name__)

ENV_API_KEY = "OPENSUBTITLES_API_KEY"
ENV_USERNAME = "OPENSUBTITLES_USERNAME"
ENV_PASSWORD = "OPENSUBTITLES_PASSWORD"

API_HOST = "api.opensubtitles.com"
# The hosts /login may name as `base_url`; the key and token are never sent anywhere else.
API_HOSTS = frozenset({API_HOST, "vip-api.opensubtitles.com"})
API_PATH = "/api/v1"
MAX_REDIRECTS = 3
MAX_BODY_BYTES = 20 * 1024 * 1024
TIMEOUT_SECONDS = 30.0
_HASH_PATTERN = re.compile(r"[a-f0-9]{16}")
_MESSAGE_LIMIT = 200


def _user_agent() -> str:
    try:
        return f"PewPewSyncro v{metadata.version('pewpew-syncro')}"
    except metadata.PackageNotFoundError:
        return "PewPewSyncro v0"


class OpenSubtitlesError(Exception):
    """Base of every error of this package."""


class CredentialsMissingError(OpenSubtitlesError):
    """An environment variable with a credential is not set."""


class LoginRefusedError(OpenSubtitlesError):
    """The API refused the user name or password (401)."""


class InvalidKeyError(OpenSubtitlesError):
    """The API key is missing or not recognised (403)."""


class TokenError(OpenSubtitlesError):
    """The login token is wrong or expired; log in again."""


class QuotaReachedError(OpenSubtitlesError):
    """The download quota is used up. `remaining` and the reset times are None when the API did not send them."""

    def __init__(self, message: str, remaining: int | None, reset_time: str | None, reset_time_utc: str | None):
        super().__init__(message)
        self.remaining = remaining
        self.reset_time = reset_time
        self.reset_time_utc = reset_time_utc


class RateLimitedError(OpenSubtitlesError):
    """Too many requests in a short time (429); wait and retry."""


class NoHitError(OpenSubtitlesError):
    """The search found no usable subtitle."""


class NetworkError(OpenSubtitlesError):
    """The server could not be reached or the connection broke."""


class ServerError(OpenSubtitlesError):
    """The API answered with a 5xx status; the docs advise to retry after one second."""


class ApiError(OpenSubtitlesError):
    """Any other refusal or an answer that does not have the documented shape."""


@dataclass(frozen=True)
class Request:
    method: str
    url: str
    headers: dict[str, str] = field(repr=False)
    body: bytes | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Response:
    status: int
    body: bytes = field(repr=False)
    headers: dict[str, str] = field(default_factory=dict, repr=False)


Transport = Callable[[Request], Response]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def urllib_transport(request: Request) -> Response:
    """The real transport: one request, no redirect, HTTP error statuses returned as responses."""
    req = urllib.request.Request(request.url, data=request.body, headers=request.headers, method=request.method)
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=TIMEOUT_SECONDS) as reply:
            status, headers, body = reply.status, dict(reply.headers), reply.read(MAX_BODY_BYTES + 1)
    except urllib.error.HTTPError as err:
        status, headers, body = err.code, dict(err.headers), err.read(MAX_BODY_BYTES + 1)
    except (urllib.error.URLError, OSError) as err:
        cause = getattr(err, "reason", err)
        raise NetworkError(f"network error while talking to OpenSubtitles ({type(cause).__name__})") from None
    if len(body) > MAX_BODY_BYTES:
        raise ApiError("the answer is larger than the allowed size")
    return Response(status, body, headers)


@dataclass(frozen=True)
class SubtitleHit:
    """One subtitle of a search result."""

    subtitle_id: str
    language: str
    release: str
    hash_match: bool
    machine_translated: bool
    ai_translated: bool
    hearing_impaired: bool
    trusted: bool
    download_count: int
    rating: float
    fps: float
    file_id: int


@dataclass(frozen=True)
class LoginInfo:
    token: str = field(repr=False)
    base_url: str
    vip: bool
    allowed_downloads: int


@dataclass(frozen=True)
class DownloadTicket:
    """The answer of /download. The link is temporary (at most 3 hours): fetch the file, do not store the link."""

    link: str = field(repr=False)
    file_name: str
    remaining: int | None
    reset_time_utc: str | None


def parse_hits(payload: Mapping) -> list[SubtitleHit]:
    """The usable entries of a /subtitles answer; an entry without a downloadable file is skipped."""
    hits = []
    for item in payload.get("data") or []:
        attrs = item.get("attributes") or {}
        files = attrs.get("files") or []
        if not files or files[0].get("file_id") is None:
            continue
        hits.append(
            SubtitleHit(
                subtitle_id=str(attrs.get("subtitle_id") or item.get("id") or ""),
                language=str(attrs.get("language") or ""),
                release=str(attrs.get("release") or ""),
                hash_match=bool(attrs.get("moviehash_match")),
                machine_translated=bool(attrs.get("machine_translated")),
                ai_translated=bool(attrs.get("ai_translated")),
                hearing_impaired=bool(attrs.get("hearing_impaired")),
                trusted=bool(attrs.get("from_trusted")),
                download_count=int(attrs.get("download_count") or 0),
                rating=float(attrs.get("ratings") or 0),
                fps=float(attrs.get("fps") or 0),
                file_id=int(files[0]["file_id"]),
            )
        )
    return hits


def api_key_from_env(env: Mapping[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    key = env.get(ENV_API_KEY, "").strip()
    if not key:
        raise CredentialsMissingError(f"{ENV_API_KEY} is not set (the API key of your OpenSubtitles consumer)")
    return key


def login_from_env(env: Mapping[str, str] | None = None) -> tuple[str, str]:
    """The user name and password from the environment; the message names every missing variable."""
    env = os.environ if env is None else env
    missing = [name for name in (ENV_USERNAME, ENV_PASSWORD) if not env.get(name)]
    if missing:
        raise CredentialsMissingError(f"{' and '.join(missing)} not set (the OpenSubtitles login)")
    return env[ENV_USERNAME], env[ENV_PASSWORD]


def _query(params: Mapping[str, object]) -> str:
    """Parameters sorted and lowercase with `+` for spaces, as the docs ask to avoid a redirect."""
    return "&".join(f"{key}={quote_plus(str(params[key]).lower(), safe=',')}" for key in sorted(params))


def _languages(languages: Sequence[str]) -> str:
    return ",".join(sorted({lang.strip().lower() for lang in languages if lang.strip()}))


class Client:
    def __init__(self, api_key: str, transport: Transport = urllib_transport):
        self._api_key = api_key
        self._transport = transport
        self._token: str | None = None
        self._host = API_HOST
        self._password: str | None = None

    @classmethod
    def from_env(cls, transport: Transport = urllib_transport, env: Mapping[str, str] | None = None) -> Client:
        return cls(api_key_from_env(env), transport)

    def __repr__(self) -> str:
        return f"Client(host={self._host!r}, logged_in={self._token is not None})"

    @property
    def logged_in(self) -> bool:
        return self._token is not None

    def login(self, username: str, password: str) -> LoginInfo:
        """Log in; later requests carry the token and use the host the API names."""
        self._password = password
        try:
            data = self._json("POST", "login", body={"username": username, "password": password})
        finally:
            self._password = None
        token = data.get("token")
        host = data.get("base_url") or API_HOST
        if not isinstance(token, str) or not token:
            raise ApiError("the login answer has no token")
        if host not in API_HOSTS:
            raise ApiError("the login answer names an unexpected host; it is not used")
        self._token, self._host = token, host
        user = data.get("user") or {}
        return LoginInfo(token, host, bool(user.get("vip")), int(user.get("allowed_downloads") or 0))

    def login_from_env(self, env: Mapping[str, str] | None = None) -> LoginInfo:
        return self.login(*login_from_env(env))

    def search_by_hash(
        self, moviehash: str, languages: Sequence[str], query: str | None = None, machine_translated: bool = False
    ) -> list[SubtitleHit]:
        """Subtitles for a file hash (first page); hits with `hash_match` come first. Raises NoHitError.

        The API leaves machine-translated uploads out unless `machine_translated` is set."""
        if not _HASH_PATTERN.fullmatch(moviehash):
            raise ValueError("moviehash must be 16 lowercase hex digits")
        params: dict[str, object] = {"moviehash": moviehash, "languages": _languages(languages)}
        if query:
            params["query"] = query
        return self._search(params, f"hash {moviehash}", machine_translated)

    def search_by_title(
        self,
        title: str,
        languages: Sequence[str],
        season: int | None = None,
        episode: int | None = None,
        year: int | None = None,
        machine_translated: bool = False,
    ) -> list[SubtitleHit]:
        """Subtitles for a title, optionally one episode of a series (first page). Raises NoHitError."""
        params: dict[str, object] = {"query": title, "languages": _languages(languages)}
        for name, value in (("season_number", season), ("episode_number", episode), ("year", year)):
            if value is not None:
                params[name] = value
        return self._search(params, f"title {title!r}", machine_translated)

    def _search(self, params: dict[str, object], what: str, machine_translated: bool) -> list[SubtitleHit]:
        if not params["languages"]:
            del params["languages"]
        if machine_translated:
            params["machine_translated"] = "include"
        hits = parse_hits(self._json("GET", "subtitles", query=_query(params)))
        if not hits:
            raise NoHitError(f"no subtitle found for {what}")
        return hits

    def request_download(self, file_id: int) -> DownloadTicket:
        """Ask for a download link. This is what counts against the quota, not fetching the file."""
        data = self._json("POST", "download", body={"file_id": file_id})
        link = data.get("link")
        if not isinstance(link, str) or urlsplit(link).scheme != "https":
            raise ApiError("the download answer has no https link")
        remaining = data.get("remaining")
        return DownloadTicket(
            link=link,
            file_name=str(data.get("file_name") or ""),
            remaining=remaining if isinstance(remaining, int) else None,
            reset_time_utc=data.get("reset_time_utc"),
        )

    def fetch_file(self, ticket: DownloadTicket) -> bytes:
        """The subtitle file (UTF-8 SRT by default). The key and token are not sent to the link."""
        headers = {"User-Agent": _user_agent(), "Accept": "*/*"}
        response = self._send(Request("GET", ticket.link, headers), "file", same_host=False)
        if response.status == 410:
            raise ApiError("the download link expired; request a new one")
        if response.status != 200:
            self._fail(response, "file")
        return response.body

    def _json(self, method: str, endpoint: str, query: str = "", body: Mapping | None = None) -> dict:
        url = f"https://{self._host}{API_PATH}/{endpoint}" + (f"?{query}" if query else "")
        headers = {"Api-Key": self._api_key, "User-Agent": _user_agent(), "Accept": "*/*"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        payload = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(body).encode()
        response = self._send(Request(method, url, headers, payload), endpoint, same_host=True)
        if not 200 <= response.status < 300:
            self._fail(response, endpoint)
        try:
            data = json.loads(response.body)
        except ValueError:
            raise ApiError(f"the {endpoint} answer is not JSON") from None
        if not isinstance(data, dict):
            raise ApiError(f"the {endpoint} answer has an unexpected shape")
        return data

    def _send(self, request: Request, endpoint: str, same_host: bool) -> Response:
        """One call through the transport, following redirects; the key is never sent to another host."""
        for _ in range(MAX_REDIRECTS + 1):
            try:
                response = self._transport(request)
            except OSError as err:
                raise NetworkError(f"network error on {endpoint} ({type(err).__name__})") from None
            log.debug("%s %s -> %s", request.method, endpoint, response.status)
            location = {k.lower(): v for k, v in response.headers.items()}.get("location")
            if response.status not in (301, 302, 303, 307, 308) or not location:
                return response
            target = urljoin(request.url, location)
            parts = urlsplit(target)
            if parts.scheme != "https" or (same_host and parts.hostname not in API_HOSTS):
                raise ApiError(f"the {endpoint} call was redirected to a host that is not used")
            request = Request(request.method, target, request.headers, request.body)
        raise ApiError(f"too many redirects on {endpoint}")

    def _scrub(self, text: str) -> str:
        """Server text for a message, without any secret the server might echo, and short."""
        for secret in (self._api_key, self._token, self._password):
            if secret:
                text = text.replace(secret, "***")
        return " ".join(text.split())[:_MESSAGE_LIMIT]

    def _fail(self, response: Response, endpoint: str) -> None:
        """Raise the typed error for a refused call."""
        status = response.status
        text = response.body.decode("utf-8", "replace")
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        data = data if isinstance(data, dict) else {}
        message = self._scrub(str(data.get("message") or text))
        lowered = message.lower()
        if status == 401 and endpoint == "login":
            raise LoginRefusedError("OpenSubtitles refused the user name or password")
        # The docs name two answers for a bad token: 406 "invalid token" on /download and 500 with "invalid".
        bad_token = status == 406 and "invalid" in lowered and "token" in lowered
        if status == 401 or bad_token or (status == 500 and self._token and "invalid" in lowered):
            raise TokenError("the login token is invalid or expired; log in again")
        if status == 403 and "user-agent" in lowered:
            raise ApiError(f"the API refused the User-Agent header: {message}")
        if status == 403:
            raise InvalidKeyError(f"the API key is missing or not recognised ({ENV_API_KEY})")
        if status == 406 and "reset_time" in data:
            raise self._quota_error(data)
        if status == 429:
            raise RateLimitedError("too many requests; wait a moment and try again")
        if status >= 500:
            raise ServerError(f"OpenSubtitles server error {status} on {endpoint}; try again shortly")
        raise ApiError(
            f"{endpoint} failed with status {status}: {message}" if message else f"{endpoint} failed: {status}"
        )

    def _quota_error(self, data: Mapping) -> QuotaReachedError:
        remaining = data.get("remaining")
        remaining = remaining if isinstance(remaining, int) else None
        reset_time, reset_utc = (
            self._scrub(data[key]) if isinstance(data.get(key), str) else None
            for key in ("reset_time", "reset_time_utc")
        )
        parts = ["the download quota is used up"]
        if remaining is not None:
            parts.append(f"remaining: {remaining}")
        if reset_time or reset_utc:
            parts.append(f"renewed in {reset_time or '?'} ({reset_utc or 'time unknown'})")
        return QuotaReachedError("; ".join(parts), remaining, reset_time, reset_utc)
