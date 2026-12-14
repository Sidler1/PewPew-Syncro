"""The OpenSubtitles client against a fake transport; response shapes follow docs/features/opensubtitles.md with
invented values."""

import json
import logging
import re
import socket
import threading
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from pewpew_syncro.opensubtitles import client as osc
from pewpew_syncro.opensubtitles.client import (
    ApiError,
    Client,
    CredentialsMissingError,
    DownloadTicket,
    InvalidKeyError,
    LoginRefusedError,
    NetworkError,
    NoHitError,
    QuotaReachedError,
    RateLimitedError,
    Request,
    Response,
    ServerError,
    SubtitleHit,
    TokenError,
)

KEY = "KEYMARKER-1f3a9c"
PASSWORD = "PWMARKER-7d02be"
TOKEN = "TOKMARKER-55e8a1"
LINK = "https://dl.example.test/download/LINKMARKER-93b7/subfile/a.srt"
MARKERS = (KEY, PASSWORD, TOKEN, "LINKMARKER-93b7")
HASH = "8e245d9679d31e12"


class Fake:
    """A transport that plays the queued replies in order and records the requests."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def reply(status, body="", **headers):
    raw = body if isinstance(body, bytes) else (json.dumps(body) if not isinstance(body, str) else body).encode()
    return Response(status, raw, headers)


def login_reply(base_url="api.opensubtitles.com", token=TOKEN):
    user = {"allowed_downloads": 20, "allowed_translations": 5, "level": "User", "user_id": 1, "vip": False}
    return reply(200, {"user": user, "base_url": base_url, "token": token, "status": 200})


def entry(sub_id, files=True, **attrs):
    attributes = {"subtitle_id": sub_id, "language": "de", "release": "Some.Show.S02E03.WEB", **attrs}
    attributes["files"] = [{"file_id": int(sub_id) - 500, "cd_number": 1, "file_name": "a.srt"}] if files else []
    return {"id": sub_id, "type": "subtitle", "attributes": attributes}


SEARCH = {
    "total_pages": 1,
    "total_count": 3,
    "per_page": 50,
    "page": 1,
    "data": [
        entry(
            "1001",
            moviehash_match=True,
            from_trusted=True,
            download_count=4200,
            ratings=8,
            fps=23.976,
            hearing_impaired=False,
            machine_translated=False,
            ai_translated=False,
        ),
        entry("1002", language="en", ai_translated=True, machine_translated=True, hearing_impaired=True),
        entry("1003", files=False),
    ],
}

EXPECTED_HITS = [
    SubtitleHit("1001", "de", "Some.Show.S02E03.WEB", True, False, False, False, True, 4200, 8.0, 23.976, 501),
    SubtitleHit("1002", "en", "Some.Show.S02E03.WEB", False, True, True, True, False, 0, 0.0, 0.0, 502),
]

DOWNLOAD = {
    "link": LINK,
    "file_name": "a.srt",
    "requests": 3,
    "remaining": 17,
    "message": "Your quota will be renewed in 07 hours and 40 minutes (2030-01-01 13:03:15 UTC) ",
    "reset_time": "07 hours and 40 minutes",
    "reset_time_utc": "2030-01-01T13:03:15.000Z",
}


def logged_in(*replies):
    fake = Fake(login_reply(), *replies)
    client = Client(KEY, fake)
    client.login("someone", PASSWORD)
    return client, fake


def test_login_sends_documented_request_and_keeps_token_for_later_calls():
    client, fake = logged_in(reply(200, SEARCH))
    login = fake.requests[0]
    assert (login.method, login.url) == ("POST", "https://api.opensubtitles.com/api/v1/login")
    assert json.loads(login.body) == {"username": "someone", "password": PASSWORD}
    assert login.headers["Api-Key"] == KEY
    assert login.headers["Content-Type"] == "application/json"
    assert re.fullmatch(r"PewPewSyncro v\S+", login.headers["User-Agent"])
    assert "Authorization" not in login.headers
    client.search_by_hash(HASH, ["de"])
    assert fake.requests[1].headers["Authorization"] == f"Bearer {TOKEN}"
    assert client.logged_in


def test_login_moves_the_client_to_the_vip_host():
    fake = Fake(login_reply("vip-api.opensubtitles.com"), reply(200, SEARCH))
    client = Client(KEY, fake)
    assert client.login("someone", PASSWORD).base_url == "vip-api.opensubtitles.com"
    client.search_by_hash(HASH, ["de"])
    assert fake.requests[1].url.startswith("https://vip-api.opensubtitles.com/api/v1/subtitles?")


def test_login_never_adopts_an_unknown_host():
    client = Client(KEY, Fake(login_reply("evil.example.test")))
    with pytest.raises(ApiError, match="unexpected host"):
        client.login("someone", PASSWORD)
    assert not client.logged_in


def test_search_by_hash_url_and_hits():
    client, fake = logged_in(reply(200, SEARCH))
    assert client.search_by_hash(HASH, ["EN", "de", "en"]) == EXPECTED_HITS
    assert fake.requests[1].method == "GET"
    assert fake.requests[1].url == f"https://api.opensubtitles.com/api/v1/subtitles?languages=de,en&moviehash={HASH}"


def test_search_by_hash_refuses_a_malformed_hash():
    with pytest.raises(ValueError, match="16 lowercase hex"):
        Client(KEY, Fake()).search_by_hash("8E245D96", ["de"])


def test_search_by_title_sorted_lowercase_parameters():
    client, fake = logged_in(reply(200, SEARCH))
    client.search_by_title("Some Show", ["de"], season=2, episode=3, year=2020)
    assert fake.requests[1].url == (
        "https://api.opensubtitles.com/api/v1/subtitles"
        "?episode_number=3&languages=de&query=some+show&season_number=2&year=2020"
    )


def test_machine_translated_hits_are_requested_only_on_demand():
    client, fake = logged_in(reply(200, SEARCH), reply(200, SEARCH))
    client.search_by_hash(HASH, ["de"], machine_translated=True)
    client.search_by_title("x", ["de"], machine_translated=True)
    assert fake.requests[1].url.endswith(f"languages=de&machine_translated=include&moviehash={HASH}")
    assert fake.requests[2].url.endswith("languages=de&machine_translated=include&query=x")


def test_search_without_usable_entry_is_no_hit():
    only_unusable = {**SEARCH, "data": [entry("1003", files=False)]}
    with pytest.raises(NoHitError, match="no subtitle found"):
        Client(KEY, Fake(reply(200, only_unusable))).search_by_title("x", ["de"])
    with pytest.raises(NoHitError):
        Client(KEY, Fake(reply(200, {"total_count": 0, "data": []}))).search_by_hash(HASH, ["de"])


def test_download_ticket_and_file_fetch_without_secrets():
    client, fake = logged_in(reply(200, DOWNLOAD), reply(200, b"1\n00:00:01,000 --> 00:00:02,000\nline\n"))
    ticket = client.request_download(501)
    assert (fake.requests[1].method, fake.requests[1].url) == ("POST", "https://api.opensubtitles.com/api/v1/download")
    assert json.loads(fake.requests[1].body) == {"file_id": 501}
    assert (ticket.file_name, ticket.remaining, ticket.reset_time_utc) == ("a.srt", 17, "2030-01-01T13:03:15.000Z")
    assert client.fetch_file(ticket).startswith(b"1\n")
    fetch = fake.requests[2]
    assert fetch.url == LINK
    assert not {"Api-Key", "Authorization"} & set(fetch.headers)


def test_download_answer_without_https_link_is_refused():
    client = Client(KEY, Fake(reply(200, {**DOWNLOAD, "link": "http://dl.example.test/a.srt"})))
    with pytest.raises(ApiError, match="no https link"):
        client.request_download(501)


def test_redirect_is_followed_with_method_and_body():
    moved = reply(301, "", Location="https://api.opensubtitles.com/api/v1/download?x=1")
    fake = Fake(moved, reply(200, DOWNLOAD))
    Client(KEY, fake).request_download(501)
    first, second = fake.requests
    assert second.url.endswith("/download?x=1")
    assert (second.method, second.body, second.headers["Api-Key"]) == ("POST", first.body, KEY)


def test_redirect_to_another_host_is_refused_for_api_calls():
    moved = reply(302, "", Location="https://elsewhere.example.test/x")
    fake = Fake(moved)
    with pytest.raises(ApiError, match="redirected to a host that is not used"):
        Client(KEY, fake).search_by_hash(HASH, ["de"])
    assert len(fake.requests) == 1


def test_redirect_loop_stops():
    loop = reply(302, "", Location="https://api.opensubtitles.com/api/v1/subtitles?a=1")
    with pytest.raises(ApiError, match="too many redirects"):
        Client(KEY, Fake(*[loop] * 5)).search_by_hash(HASH, ["de"])


QUOTA = {
    "requests": 21,
    "remaining": -1,
    "message": "You have downloaded your allowed 20 subtitles for 24h.",
    "reset_time": "23 hours and 57 minutes",
    "reset_time_utc": "2030-01-01T06:00:53.000Z",
}


def test_quota_error_carries_remaining_and_reset_time():
    client, _ = logged_in(reply(406, QUOTA))
    with pytest.raises(QuotaReachedError) as caught:
        client.request_download(501)
    err = caught.value
    assert (err.remaining, err.reset_time, err.reset_time_utc) == (
        -1,
        "23 hours and 57 minutes",
        QUOTA["reset_time_utc"],
    )
    assert "quota is used up" in str(err) and "23 hours and 57 minutes" in str(err) and "remaining: -1" in str(err)


def test_quota_error_without_details_still_says_what_happened():
    client, _ = logged_in(reply(406, {"reset_time": "soon"}))
    with pytest.raises(QuotaReachedError, match="quota is used up; renewed in soon") as caught:
        client.request_download(501)
    assert caught.value.remaining is None


ERRORS = [
    (
        "login_refused",
        401,
        {"message": "Error, invalid username/password", "status": 401},
        LoginRefusedError,
        "user name or password",
    ),
    ("invalid_key", 403, {"message": "You cannot consume this service"}, InvalidKeyError, "OPENSUBTITLES_API_KEY"),
    ("user_agent", 403, "403 User-Agent header is wrong; set it to YOUR App name", ApiError, "User-Agent"),
    ("expired_token_406", 406, {"message": "invalid token"}, TokenError, "log in again"),
    ("expired_token_500", 500, {"message": "invalid"}, TokenError, "log in again"),
    ("bad_file_id", 406, {"message": "Invalid file_id", "status": 406}, ApiError, "Invalid file_id"),
    ("rate_limited", 429, {"message": "Throttle limit reached. Retry later."}, RateLimitedError, "too many requests"),
    ("rate_limited_other_body", 429, {"message": "API rate limit exceeded"}, RateLimitedError, "too many requests"),
    ("server", 503, "upstream down", ServerError, "server error 503"),
    ("not_json", 200, "<html>", ApiError, "not JSON"),
    ("unexpected_shape", 200, "[1]", ApiError, "unexpected shape"),
]


@pytest.mark.parametrize(("name", "status", "body", "exc", "fragment"), ERRORS, ids=[e[0] for e in ERRORS])
def test_error_statuses_map_to_typed_errors(name, status, body, exc, fragment):
    with pytest.raises(exc, match=re.escape(fragment)):
        if name == "login_refused":
            Client(KEY, Fake(reply(status, body))).login("someone", PASSWORD)
        else:
            logged_in(reply(status, body))[0].request_download(501)


def test_expired_link_and_failed_fetch():
    ticket = DownloadTicket(LINK, "a.srt", 1, None)
    with pytest.raises(ApiError, match="link expired"):
        Client(KEY, Fake(reply(410, "Error 410 - Invalid or expired link"))).fetch_file(ticket)
    with pytest.raises(ServerError):
        Client(KEY, Fake(reply(502, ""))).fetch_file(ticket)


def test_network_error_from_the_transport():
    with pytest.raises(NetworkError, match=r"network error on subtitles \(ConnectionResetError\)"):
        Client(KEY, Fake(ConnectionResetError("reset"))).search_by_hash(HASH, ["de"])


def test_credentials_are_read_from_the_environment_only():
    with pytest.raises(CredentialsMissingError, match="OPENSUBTITLES_API_KEY is not set"):
        osc.api_key_from_env({})
    with pytest.raises(CredentialsMissingError, match="OPENSUBTITLES_USERNAME and OPENSUBTITLES_PASSWORD"):
        osc.login_from_env({})
    with pytest.raises(CredentialsMissingError) as caught:
        osc.login_from_env({"OPENSUBTITLES_USERNAME": "someone"})
    assert "OPENSUBTITLES_PASSWORD" in str(caught.value) and "OPENSUBTITLES_USERNAME" not in str(caught.value)
    env = {"OPENSUBTITLES_API_KEY": KEY, "OPENSUBTITLES_USERNAME": "someone", "OPENSUBTITLES_PASSWORD": PASSWORD}
    fake = Fake(login_reply())
    client = Client.from_env(fake, env)
    client.login_from_env(env)
    assert json.loads(fake.requests[0].body)["password"] == PASSWORD
    assert fake.requests[0].headers["Api-Key"] == KEY


def run_login_refused():
    client = Client(KEY, Fake(reply(401, {"message": f"bad {KEY} {PASSWORD}"})))
    client.login("someone", PASSWORD)


def run_invalid_key():
    Client(KEY, Fake(reply(403, {"message": f"no {KEY}"}))).search_by_hash(HASH, ["de"])


def run_user_agent():
    logged_in(reply(403, f"403 User-Agent header is wrong {KEY} {TOKEN}"))[0].search_by_hash(HASH, ["de"])


def run_quota():
    logged_in(reply(406, {**QUOTA, "reset_time": f"in {TOKEN}"}))[0].request_download(501)


def run_token():
    logged_in(reply(406, {"message": f"invalid token {TOKEN} {KEY}"}))[0].request_download(501)


def run_rate_limit():
    logged_in(reply(429, {"message": f"slow down {KEY}"}))[0].search_by_hash(HASH, ["de"])


def run_server_error():
    logged_in(reply(500, f"boom {KEY} {TOKEN} {PASSWORD}"))[0].search_by_hash(HASH, ["de"])


def run_other_status():
    logged_in(reply(406, {"message": f"Invalid file_id {KEY} {TOKEN}"}))[0].request_download(501)


def run_no_hit():
    logged_in(reply(200, {"data": []}))[0].search_by_title("some show", ["de"])


def run_network():
    logged_in(OSError(f"cannot reach {KEY} {TOKEN} {LINK}"))[0].search_by_hash(HASH, ["de"])


def run_redirect():
    logged_in(reply(302, "", Location=f"https://elsewhere.example.test/{KEY}"))[0].search_by_hash(HASH, ["de"])


def run_login_host():
    Client(KEY, Fake(login_reply(f"{KEY}.example.test"))).login("someone", PASSWORD)


def run_login_without_token():
    Client(KEY, Fake(reply(200, {"base_url": "api.opensubtitles.com", "user": {}}))).login("someone", PASSWORD)


def run_bad_link():
    logged_in(reply(200, {**DOWNLOAD, "link": f"http://{KEY}"}))[0].request_download(501)


def run_expired_link():
    Client(KEY, Fake(reply(410, f"gone {LINK}"))).fetch_file(DownloadTicket(LINK, "a.srt", 1, None))


def run_fetch_network():
    Client(KEY, Fake(OSError(f"cannot reach {LINK}"))).fetch_file(DownloadTicket(LINK, "a.srt", 1, None))


def run_credentials():
    osc.login_from_env({"OPENSUBTITLES_API_KEY": KEY, "OPENSUBTITLES_PASSWORD": PASSWORD})


def run_no_key():
    osc.api_key_from_env({"OPENSUBTITLES_PASSWORD": PASSWORD})


RUNS = [
    run_login_refused, run_invalid_key, run_user_agent, run_quota, run_token, run_rate_limit, run_server_error,
    run_other_status, run_no_hit, run_network, run_redirect, run_login_host, run_login_without_token, run_bad_link,
    run_expired_link, run_fetch_network, run_credentials, run_no_key,
]  # fmt: skip


@pytest.mark.parametrize("run", RUNS, ids=[r.__name__ for r in RUNS])
def test_no_secret_in_any_error_output(run, caplog, capsys):
    caplog.set_level(logging.DEBUG)
    with pytest.raises(osc.OpenSubtitlesError) as caught:
        run()
    err = caught.value
    outputs = [str(err), repr(err), "".join(traceback.format_exception(err)), caplog.text]
    out, errout = capsys.readouterr()
    outputs += [out, errout]
    for marker in MARKERS:
        for text in outputs:
            assert marker not in text


def test_no_secret_in_reprs_and_log_of_a_working_session(caplog):
    caplog.set_level(logging.DEBUG)
    fake = Fake(login_reply(), reply(200, SEARCH), reply(200, DOWNLOAD))
    client = Client(KEY, fake)
    info = client.login("someone", PASSWORD)
    client.search_by_hash(HASH, ["de"])
    ticket = client.request_download(501)
    shown = [repr(client), repr(info), repr(ticket), caplog.text, *map(repr, fake.requests)]
    for marker in MARKERS:
        assert not any(marker in text for text in shown)


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/moved":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
        else:
            code = 403 if self.path == "/denied" else 200
            self.send_response(code)
            self.end_headers()
            self.wfile.write(b'{"message":"x"}')

    def log_message(self, *args):
        pass


@pytest.fixture
def local_server():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    thread.join()
    server.server_close()


def test_urllib_transport_returns_statuses_without_following_redirects(local_server):
    ok = osc.urllib_transport(Request("GET", f"{local_server}/ok", {}))
    assert (ok.status, ok.body) == (200, b'{"message":"x"}')
    assert osc.urllib_transport(Request("GET", f"{local_server}/denied", {})).status == 403
    moved = osc.urllib_transport(Request("GET", f"{local_server}/moved", {}))
    assert (moved.status, moved.headers["Location"]) == (302, "/ok")


def test_urllib_transport_connection_failure_is_a_network_error():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with pytest.raises(
        NetworkError, match=r"network error while talking to OpenSubtitles \(ConnectionRefusedError\)"
    ) as caught:
        osc.urllib_transport(Request("GET", f"http://127.0.0.1:{port}/x?k={KEY}", {}))
    assert KEY not in str(caught.value) and KEY not in "".join(traceback.format_exception(caught.value))
