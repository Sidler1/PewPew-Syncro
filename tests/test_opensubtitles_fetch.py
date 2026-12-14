"""The fetch-subtitles command against a fake transport and fake speech spans; rebuilt responses, invented values and
made-up SRT text, no network and no real key."""

import json
import subprocess
import tomllib
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from test_opensubtitles_client import (
    DOWNLOAD,
    KEY,
    LINK,
    PASSWORD,
    QUOTA,
    TOKEN,
    entry,
    login_reply,
    reply,
)

from pewpew_syncro.opensubtitles import fetch
from pewpew_syncro.opensubtitles.client import Response, SubtitleHit

ROOT = Path(__file__).resolve().parents[1]
ENV = {"OPENSUBTITLES_API_KEY": KEY, "OPENSUBTITLES_USERNAME": "someone", "OPENSUBTITLES_PASSWORD": PASSWORD}
SIZE = 200_000
FILE_HASH = f"{SIZE:016x}"  # a zero-filled file: the hash is the size alone
STEM = "Some.Show.S02E03.1080p"
SRT = (
    "1\n00:00:05,000 --> 00:00:08,000\nTEXTMARKER first line\n\n"
    "2\n00:00:15,000 --> 00:00:18,000\nsecond line\n\n"
    "3\n00:00:25,000 --> 00:00:29,000\nthird line\n"
)
CUES = [(5.0, 8.0), (15.0, 18.0), (25.0, 29.0)]
LATE_SPEECH = [(6.0, 9.0), (16.0, 19.0), (26.0, 30.0)]  # the cues are 1 s early


class Api:
    """A fake OpenSubtitles server: logs in, searches the given entries by language, downloads, serves the SRT."""

    def __init__(self, hash_hits=(), title_hits=(), quota_file_ids=(), srt=SRT, login=None):
        self.hash_hits, self.title_hits = list(hash_hits), list(title_hits)
        self.quota_file_ids, self.srt = set(quota_file_ids), srt
        self.login = login or login_reply()
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        parts = urlsplit(request.url)
        name = parts.path.rsplit("/", 1)[-1]
        if parts.hostname == "dl.example.test":
            return Response(200, self.srt.encode())
        if name == "login":
            return self.login
        if name == "subtitles":
            query = parse_qs(parts.query)
            source = self.hash_hits if "moviehash" in query else self.title_hits
            data = [e for e in source if e["attributes"]["language"] in query["languages"][0].split(",")]
            return reply(200, {"total_count": len(data), "data": data})
        if name == "download":
            if json.loads(request.body)["file_id"] in self.quota_file_ids:
                return reply(406, QUOTA)
            return reply(200, DOWNLOAD)
        raise AssertionError(request.url)

    def searches(self):
        return [r.url for r in self.requests if urlsplit(r.url).path.endswith("/subtitles")]


def hash_entry(sub_id, lang, **attrs):
    return entry(sub_id, language=lang, moviehash_match=True, release="Some.Show.S02E03.1080p.WEB", **attrs)


def title_entry(sub_id, lang, **attrs):
    return entry(sub_id, language=lang, release="Some.Show.S02E03.720p", **attrs)


def make_video(tmp_path, name=f"{STEM}.mkv", size=SIZE):
    video = tmp_path / name
    video.write_bytes(bytes(size))
    return video


def no_spans(_video):
    raise AssertionError("the offset check must not run")


class Spans:
    def __init__(self, spans):
        self.spans, self.calls = spans, 0

    def __call__(self, _video):
        self.calls += 1
        return self.spans


def run(video, *args, api, env=ENV, spans=no_spans):
    return fetch.main([str(video), *args], env=env, transport=api, speech_spans=spans)


def test_hash_hit_downloads_the_best_hit_and_skips_the_offset_check(tmp_path, capsys):
    api = Api(
        hash_hits=[
            hash_entry("1001", "ja", from_trusted=True, download_count=4200, ratings=8),
            hash_entry("1002", "de"),
            entry("1003", language="ja"),  # no hash match: not a hash hit
        ]
    )
    out_dir = tmp_path / "out"
    code = run(make_video(tmp_path), "--languages", "ja,de", "--output-dir", str(out_dir), api=api)
    assert code == 0
    assert (out_dir / f"{STEM}.ja.srt").read_text(encoding="utf-8") == SRT
    assert (out_dir / f"{STEM}.de.srt").read_text(encoding="utf-8") == SRT
    assert api.searches() == [
        f"https://api.opensubtitles.com/api/v1/subtitles?languages=ja&machine_translated=include&moviehash={FILE_HASH}",
        f"https://api.opensubtitles.com/api/v1/subtitles?languages=de&machine_translated=include&moviehash={FILE_HASH}",
    ]
    out = capsys.readouterr().out
    assert f"video: {STEM}.mkv, hash: {FILE_HASH}" in out
    assert "[ja] hash search: 1 hash-matched hit(s), 0 excluded (machine or AI translated)" in out
    assert "[ja] chosen: Some.Show.S02E03.1080p.WEB (hash match, trusted uploader, release" in out
    assert "4200 downloads, rating 8)" in out
    assert f"[ja] saved: {out_dir / (STEM + '.ja.srt')} (3 cues)" in out
    assert "[ja] offset check: not needed (hash match)" in out
    assert "[ja] quota: 17 download(s) remaining, renews 2030-01-01T13:03:15.000Z" in out
    assert "2 of 2 language(s) saved" in out


def test_without_a_hash_hit_the_title_and_episode_are_searched_and_the_offset_is_reported_not_applied(tmp_path, capsys):
    api = Api(title_hits=[title_entry("2001", "ja"), title_entry("2002", "de")])
    spans = Spans(LATE_SPEECH)
    out_dir = tmp_path / "out"
    code = run(make_video(tmp_path), "--languages", "ja,de", "--output-dir", str(out_dir), api=api, spans=spans)
    assert code == 0
    assert api.searches()[1] == (
        "https://api.opensubtitles.com/api/v1/subtitles"
        "?episode_number=3&languages=ja&machine_translated=include&query=some+show&season_number=2"
    )
    assert (out_dir / f"{STEM}.ja.srt").read_text(encoding="utf-8") == SRT  # the offset is not applied
    out = capsys.readouterr().out
    assert "[ja] hash search: 0 hash-matched hit(s), 0 excluded" in out
    assert "[ja] title search for 'Some Show' S02E03: 1 hit(s), 0 excluded" in out
    assert (
        "[ja] offset check: WARNING best shift +1.00 s is beyond 0.3 s, not applied "
        "(overlap with speech 70% as is, 100% at the best shift)"
    ) in out
    assert spans.calls == 1  # the speech of the video is analysed once for both languages


def test_a_fitting_subtitle_gets_an_ok_offset_line(tmp_path, capsys):
    api = Api(title_hits=[title_entry("2001", "ja")])
    assert run(make_video(tmp_path), "--languages", "ja", "--output-dir", str(tmp_path), api=api, spans=Spans(CUES)) == 0
    assert (
        "[ja] offset check: ok, best shift +0.00 s is within 0.3 s (overlap with speech 100% as is, 100% at the best shift)"
        in capsys.readouterr().out
    )


def test_a_failing_offset_check_does_not_lose_the_download(tmp_path, capsys):
    def broken(_video):
        raise RuntimeError("ffmpeg is missing")

    api = Api(title_hits=[title_entry("2001", "ja")])
    code = run(make_video(tmp_path), "--languages", "ja", "--output-dir", str(tmp_path), api=api, spans=broken)
    assert code == 0
    assert (tmp_path / f"{STEM}.ja.srt").is_file()
    assert "[ja] offset check: not done (ffmpeg is missing)" in capsys.readouterr().out


def test_title_options_override_the_file_name(tmp_path):
    api = Api(title_hits=[title_entry("2001", "ja")])
    args = ("--languages", "ja", "--title", "Other Show", "--season", "1", "--episode", "5", "--output-dir", str(tmp_path))
    assert run(make_video(tmp_path), *args, api=api, spans=Spans(CUES)) == 0
    assert api.searches()[1].endswith("episode_number=5&languages=ja&machine_translated=include&query=other+show&season_number=1")


def test_no_title_anywhere_is_said_clearly(tmp_path, capsys):
    api = Api()
    code = run(make_video(tmp_path, "S01E02.mkv"), "--languages", "ja", "--output-dir", str(tmp_path), api=api)
    assert code == 2
    out = capsys.readouterr().out
    assert "[ja] FAILED: the file name gives no title for a title search; pass --title" in out
    assert len(api.searches()) == 1  # only the hash search ran


def test_a_file_too_small_for_a_hash_goes_straight_to_the_title_search(tmp_path, capsys):
    api = Api(title_hits=[title_entry("2001", "ja")])
    code = run(make_video(tmp_path, size=1000), "--languages", "ja", "--output-dir", str(tmp_path), api=api, spans=Spans(CUES))
    assert code == 0
    assert not any("moviehash" in url for url in api.searches())
    out = capsys.readouterr().out
    assert "hash: none (file too small)" in out and "[ja] hash search: skipped" in out


def test_machine_and_ai_translated_hits_are_excluded_and_counted(tmp_path, capsys):
    api = Api(
        hash_hits=[
            hash_entry("1001", "ja", ai_translated=True, from_trusted=True, download_count=9999),
            hash_entry("1002", "ja", machine_translated=True),
            hash_entry("1003", "ja"),
        ]
    )
    assert run(make_video(tmp_path), "--languages", "ja", "--output-dir", str(tmp_path), api=api) == 0
    out = capsys.readouterr().out
    assert "[ja] hash search: 3 hash-matched hit(s), 2 excluded (machine or AI translated)" in out
    assert "MACHINE-TRANSLATED" not in out
    downloads = [json.loads(r.body) for r in api.requests if r.url.endswith("/download")]
    assert downloads == [{"file_id": 503}]


def test_when_all_hash_hits_are_translated_the_title_search_follows(tmp_path, capsys):
    api = Api(hash_hits=[hash_entry("1001", "ja", machine_translated=True)], title_hits=[title_entry("2001", "ja")])
    assert run(make_video(tmp_path), "--languages", "ja", "--output-dir", str(tmp_path), api=api, spans=Spans(CUES)) == 0
    out = capsys.readouterr().out
    assert "[ja] hash search: 1 hash-matched hit(s), 1 excluded" in out
    assert "[ja] title search for" in out and "offset check: ok" in out


@pytest.mark.parametrize(
    ("attrs", "marker"),
    [({"machine_translated": True}, "MACHINE-TRANSLATED"), ({"ai_translated": True}, "MACHINE-TRANSLATED (AI)")],
)
def test_allowed_translated_hits_are_marked(tmp_path, capsys, attrs, marker):
    api = Api(hash_hits=[hash_entry("1001", "ja", **attrs)])
    code = run(make_video(tmp_path), "--languages", "ja", "--allow-machine-translated", "--output-dir", str(tmp_path), api=api)
    assert code == 0
    out = capsys.readouterr().out
    assert f"[ja] chosen: {marker} Some.Show.S02E03.1080p.WEB" in out
    assert "0 excluded" in out


def test_only_translated_title_hits_say_how_to_allow_them(tmp_path, capsys):
    api = Api(title_hits=[title_entry("2001", "ja", machine_translated=True)])
    code = run(make_video(tmp_path), "--languages", "ja", "--output-dir", str(tmp_path), api=api, spans=no_spans)
    assert code == 7
    out = capsys.readouterr().out
    assert "1 hit(s), 1 excluded" in out
    assert "all 1 hit(s) are machine or AI translated; --allow-machine-translated accepts them" in out
    assert not list(tmp_path.glob("*.srt"))


def test_missing_credentials_name_every_missing_variable_and_send_nothing(tmp_path, capsys):
    api = Api()
    video = make_video(tmp_path)
    assert run(video, "--languages", "ja", api=api, env={}) == 3
    err = capsys.readouterr().err
    assert err.count("\n") == 1
    for name in ("OPENSUBTITLES_API_KEY", "OPENSUBTITLES_USERNAME", "OPENSUBTITLES_PASSWORD"):
        assert name in err
    assert run(video, "--languages", "ja", api=api, env={"OPENSUBTITLES_API_KEY": KEY}) == 3
    err = capsys.readouterr().err
    assert "OPENSUBTITLES_USERNAME, OPENSUBTITLES_PASSWORD" in err and "OPENSUBTITLES_API_KEY" not in err
    assert api.requests == []


def test_a_refused_login_and_an_invalid_key_have_their_own_exit_codes(tmp_path, capsys):
    video = make_video(tmp_path)
    refused = Api(login=reply(401, {"message": "Error, invalid username/password", "status": 401}))
    assert run(video, "--languages", "ja", api=refused) == 4
    assert "refused the user name or password" in capsys.readouterr().err
    bad_key = Api(login=reply(403, {"message": "You cannot consume this service"}))
    assert run(video, "--languages", "ja", api=bad_key) == 5
    assert "OPENSUBTITLES_API_KEY" in capsys.readouterr().err


def test_one_language_reaching_the_quota_does_not_hide_the_other(tmp_path, capsys):
    api = Api(hash_hits=[hash_entry("1001", "ja"), hash_entry("1002", "de")], quota_file_ids=[502])
    code = run(make_video(tmp_path), "--languages", "ja,de", "--output-dir", str(tmp_path), api=api)
    assert code == 6
    out = capsys.readouterr().out
    assert "[ja] saved:" in out
    assert "[de] FAILED: the download quota is used up; remaining: -1; renewed in 23 hours and 57 minutes" in out
    assert "1 of 2 language(s) saved" in out
    assert (tmp_path / f"{STEM}.ja.srt").is_file() and not (tmp_path / f"{STEM}.de.srt").exists()


def test_no_hit_for_one_language_is_reported_and_the_other_saved(tmp_path, capsys):
    api = Api(hash_hits=[hash_entry("1001", "ja")])
    code = run(make_video(tmp_path), "--languages", "de,ja", "--output-dir", str(tmp_path), api=api)
    assert code == 7
    out = capsys.readouterr().out
    assert "[de] FAILED: no subtitle found for title 'Some Show'" in out
    assert "[ja] saved:" in out


def test_a_download_that_is_not_an_srt_is_refused_and_not_saved(tmp_path, capsys):
    api = Api(hash_hits=[hash_entry("1001", "ja")], srt="<html>blocked</html>")
    assert run(make_video(tmp_path), "--languages", "ja", "--output-dir", str(tmp_path / "out"), api=api) == 8
    assert "[ja] FAILED: the downloaded file is not a UTF-8 SRT with cues" in capsys.readouterr().out
    assert not (tmp_path / "out").exists()


def test_the_default_output_folder_is_subtitles_in_the_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    api = Api(hash_hits=[hash_entry("1001", "ja")])
    assert run(make_video(tmp_path), "--languages", "ja", api=api) == 0
    assert (tmp_path / "subtitles" / f"{STEM}.ja.srt").read_text(encoding="utf-8") == SRT


def test_bad_input_exits_with_the_usage_code_before_any_request(tmp_path, capsys):
    api = Api()
    assert run(tmp_path / "missing.mkv", "--languages", "ja", api=api) == 2
    assert "does not exist" in capsys.readouterr().err
    assert run(make_video(tmp_path), "--languages", "japanese!", api=api) == 2
    assert "--languages needs codes" in capsys.readouterr().err
    assert api.requests == []


def test_no_secret_and_no_subtitle_text_in_the_output(tmp_path, capsys):
    api = Api(
        hash_hits=[hash_entry("1001", "ja"), hash_entry("1002", "de")],
        title_hits=[title_entry("2001", "en")],
        quota_file_ids=[502],
    )
    run(make_video(tmp_path), "--languages", "ja,de,en", "--output-dir", str(tmp_path), api=api, spans=Spans(CUES))
    run(make_video(tmp_path), "--languages", "ja", api=Api(login=reply(401, {"message": f"bad {KEY} {PASSWORD}"})))
    out, err = capsys.readouterr()
    assert "[ja] saved:" in out and "FAILED" in out and err
    for marker in (KEY, PASSWORD, TOKEN, "LINKMARKER-93b7", LINK, "TEXTMARKER", "first line"):
        assert marker not in out + err


RELEASE = "Some.Show.S02E03.1080p"


def hit(sub_id="1", **fields):
    values = {
        "subtitle_id": sub_id, "language": "de", "release": RELEASE, "hash_match": False,
        "machine_translated": False, "ai_translated": False, "hearing_impaired": False, "trusted": False,
        "download_count": 0, "rating": 0.0, "fps": 0.0, "file_id": int(sub_id),
    }  # fmt: skip
    return SubtitleHit(**{**values, **fields})


# (name, better, worse): the better hit wins whatever the later keys say.
RANKING = [
    ("hash match beats everything", hit(hash_match=True, machine_translated=True), hit(trusted=True, download_count=99, rating=9)),
    ("original beats AI-translated", hit(), hit(ai_translated=True, trusted=True, download_count=99, rating=9)),
    ("AI-translated beats machine-translated", hit(ai_translated=True), hit(machine_translated=True, trusted=True, rating=9)),
    ("trusted beats a closer release", hit(trusted=True, release="Other.Name"), hit(download_count=99, rating=9)),
    ("closer release beats downloads", hit(), hit(release="Other.Show.S09E09.720p", download_count=99, rating=9)),
    ("downloads beat rating", hit(download_count=10), hit(rating=9)),
    ("rating beats the id", hit("9", rating=8), hit("1", rating=7)),
    ("the lower id breaks the last tie", hit("5"), hit("7")),
]  # fmt: skip


@pytest.mark.parametrize(("better", "worse"), [(b, w) for _, b, w in RANKING], ids=[name for name, _, _ in RANKING])
def test_best_hit_ranking(better, worse):
    assert fetch.best_hit([worse, better], STEM) == better
    assert fetch.best_hit([better, worse], STEM) == better


def test_release_similarity_is_one_for_the_same_name_and_low_for_another():
    assert fetch.release_similarity("Some.Show.S02E03.1080p", STEM) == 1.0
    assert fetch.release_similarity("Totally.Different", STEM) < 0.5


@pytest.mark.parametrize(
    ("stem", "expected"),
    [
        ("Some.Show.S02E03.1080p.WEB", ("Some Show", 2, 3)),
        ("Some Show - 2x05 - Name", ("Some Show", 2, 5)),
        ("some_show_s1e12", ("some show", 1, 12)),
        ("Some.Movie.2019.1080p.BluRay", ("Some Movie", None, None)),
        ("2001.A.Space.Odyssey", ("2001 A Space Odyssey", None, None)),
        ("S01E02", (None, 1, 2)),
    ],
)
def test_video_name_parsing(stem, expected):
    assert fetch.parse_video_name(stem) == expected


def test_downloads_are_git_ignored():
    result = subprocess.run(["git", "check-ignore", "-q", f"subtitles/{STEM}.ja.srt"], cwd=ROOT, check=False)
    assert result.returncode == 0


def test_the_console_script_is_declared():
    scripts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["scripts"]
    assert scripts["pewpew-syncro-fetch-subtitles"] == "pewpew_syncro.opensubtitles.fetch:main"
