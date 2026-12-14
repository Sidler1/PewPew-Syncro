"""Find and download subtitles for a video file from OpenSubtitles.

    pewpew-syncro-fetch-subtitles VIDEO --languages ja,de [--title T --season N --episode N]
        [--allow-machine-translated] [--output-dir DIR]

Credentials come from OPENSUBTITLES_API_KEY, OPENSUBTITLES_USERNAME and OPENSUBTITLES_PASSWORD. Per language the file
hash is searched first; with a hash match the best hit is downloaded. Without one the title and episode (options, else
parsed from the file name) are searched, the best hit is downloaded and the subtitle offset against the speech of the
video is checked and reported. The offset is never applied. The files go to `--output-dir` (default `subtitles/`, git
ignored) as `<video stem>.<language>.srt`. The report shows no subtitle text and no secret.

Best hit: the hits are ordered by these keys, the first that differs decides (see `rank_key`):

1. hash match
2. original text before AI-translated before machine-translated (both are excluded unless
   --allow-machine-translated; a chosen one is marked MACHINE-TRANSLATED)
3. trusted uploader
4. release name similarity to the file name (0 to 1, rounded to two decimals)
5. more downloads
6. higher rating
7. the lower subtitle id (the older upload)

Exit code: 0 all languages saved; 2 bad input or no title for the title search; 3 credentials missing; 4 login
refused; 5 API key invalid; 6 download quota reached; 7 no hit; 8 network, server, rate limit or any other API
failure. When languages fail differently the code is that of the first failing language; every language is reported.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from difflib import SequenceMatcher
from pathlib import Path

from pewpew_syncro import tools
from pewpew_syncro.benchmarks import overlord_prepare, subtitle_offset
from pewpew_syncro.benchmarks.metrics import parse_srt
from pewpew_syncro.opensubtitles.client import (
    ENV_API_KEY,
    ENV_PASSWORD,
    ENV_USERNAME,
    ApiError,
    Client,
    CredentialsMissingError,
    InvalidKeyError,
    LoginRefusedError,
    NoHitError,
    OpenSubtitlesError,
    QuotaReachedError,
    SubtitleHit,
    Transport,
    urllib_transport,
)
from pewpew_syncro.opensubtitles.hash import FileTooSmallError, moviehash

EXIT_OK, EXIT_USAGE, EXIT_CREDENTIALS, EXIT_LOGIN, EXIT_KEY, EXIT_QUOTA, EXIT_NO_HIT, EXIT_ERROR = 0, 2, 3, 4, 5, 6, 7, 8
DEFAULT_OUTPUT_DIR = Path("subtitles")
Spans = list[tuple[float, float]]
SpeechSpans = Callable[[Path], Spans]  # video -> speech spans in seconds

_LANGUAGE = re.compile(r"[a-z]{2,3}(-[a-z0-9]{2,4})?")
_EPISODE = re.compile(r"\bs(\d{1,2})[ -]?e(\d{1,3})\b|\b(\d{1,2})x(\d{2,3})\b", re.IGNORECASE)
_RELEASE_TAIL = re.compile(r"\b(?:(?:19|20)\d\d|\d{3,4}p)\b", re.IGNORECASE)
_NAME_LIMIT = 120


class NoTitleError(OpenSubtitlesError):
    """The title search has no title: none was given and the file name has none."""


def parse_video_name(stem: str) -> tuple[str | None, int | None, int | None]:
    """Title, season and episode from a file name stem such as `Some.Show.S02E03.1080p`; None where it gives none."""
    text = re.sub(r"[._]+", " ", stem)
    season = episode = None
    match = _EPISODE.search(text)
    if match:
        season, episode = int(match.group(1) or match.group(3)), int(match.group(2) or match.group(4))
        text = text[: match.start()]
    else:
        tail = _RELEASE_TAIL.search(text, 1)
        if tail:
            text = text[: tail.start()]
    return re.sub(r"\s+", " ", text).strip(" -[]()") or None, season, episode


def _normal(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text.casefold()).strip()


def release_similarity(release: str, stem: str) -> float:
    """How alike the release name of a subtitle and the video file name are, from 0 to 1."""
    return SequenceMatcher(None, _normal(release), _normal(stem)).ratio()


def is_translated(hit: SubtitleHit) -> bool:
    return hit.machine_translated or hit.ai_translated


def rank_key(hit: SubtitleHit, stem: str) -> tuple:
    """Sort key of a hit: the smallest is the best. The order is in the module docstring."""
    translation = 2 if hit.machine_translated else 1 if hit.ai_translated else 0
    number = int(hit.subtitle_id) if hit.subtitle_id.isdigit() else sys.maxsize
    return (
        not hit.hash_match,
        translation,
        not hit.trusted,
        -round(release_similarity(hit.release, stem), 2),
        -hit.download_count,
        -hit.rating,
        number,
        hit.subtitle_id,
    )


def best_hit(hits: Sequence[SubtitleHit], stem: str) -> SubtitleHit:
    return min(hits, key=lambda hit: rank_key(hit, stem))


def _one_line(text: str) -> str:
    return " ".join(text.split())[:_NAME_LIMIT]


def _marker(hit: SubtitleHit) -> str:
    if hit.machine_translated:
        return "MACHINE-TRANSLATED"
    return "MACHINE-TRANSLATED (AI)" if hit.ai_translated else ""


def _why(hit: SubtitleHit, stem: str) -> str:
    parts = ["hash match" if hit.hash_match else "no hash match", "trusted uploader" if hit.trusted else "not trusted"]
    parts += [f"release {release_similarity(hit.release, stem):.0%} like the file name"]
    parts += [f"{hit.download_count} downloads", f"rating {hit.rating:g}"]
    return ", ".join(parts)


def offset_line(estimate: subtitle_offset.OffsetEstimate) -> str:
    """The report line of an offset estimate; the shift is the one to add to the cue times and is never applied."""
    shares = f"overlap with speech {estimate.share_zero:.0%} as is, {estimate.share_best:.0%} at the best shift"
    tolerance = subtitle_offset.TOLERANCE_S
    if estimate.verdict == "ok":
        return f"offset check: ok, best shift {estimate.best:+.2f} s is within {tolerance:g} s ({shares})"
    if estimate.verdict == "warning":
        return f"offset check: WARNING best shift {estimate.best:+.2f} s is beyond {tolerance:g} s, not applied ({shares})"
    return (
        f"offset check: WEAK estimate, best shift {estimate.best:+.2f} s, not applied; "
        f"low or flat overlap, check by ear ({shares})"
    )


def video_speech_spans(video: Path) -> Spans:
    """Speech spans of the first audio stream of the video, from Silero VAD."""
    return overlord_prepare.silero_spans(overlord_prepare.read_clip_audio(tools.check_ffmpeg(), video))


def check_credentials(env: Mapping[str, str]) -> None:
    missing = [name for name in (ENV_API_KEY, ENV_USERNAME, ENV_PASSWORD) if not env.get(name, "").strip()]
    if missing:
        raise CredentialsMissingError(
            f"missing environment variables: {', '.join(missing)} (set them to your OpenSubtitles API key and "
            "login, see docs/features/opensubtitles.md)"
        )


def exit_code(err: OpenSubtitlesError) -> int:
    for kind, code in (
        (CredentialsMissingError, EXIT_CREDENTIALS),
        (LoginRefusedError, EXIT_LOGIN),
        (InvalidKeyError, EXIT_KEY),
        (QuotaReachedError, EXIT_QUOTA),
        (NoHitError, EXIT_NO_HIT),
        (NoTitleError, EXIT_USAGE),
    ):
        if isinstance(err, kind):
            return code
    return EXIT_ERROR


class _Job:
    """What every language of one run shares."""

    def __init__(
        self,
        client: Client,
        video: Path,
        file_hash: str | None,
        title: str | None,
        season: int | None,
        episode: int | None,
        allow_machine_translated: bool,
        output_dir: Path,
        speech_spans: SpeechSpans,
    ):
        self.client, self.video, self.file_hash = client, video, file_hash
        self.title, self.season, self.episode = title, season, episode
        self.allow = allow_machine_translated
        self.output_dir = output_dir
        self._speech_spans = speech_spans
        self._spans: Spans | None = None

    def spans(self) -> Spans:
        if self._spans is None:
            self._spans = self._speech_spans(self.video)
        return self._spans

    def split(self, hits: list[SubtitleHit]) -> tuple[list[SubtitleHit], int]:
        """The usable hits and the number excluded as machine or AI translated."""
        if self.allow:
            return hits, 0
        usable = [hit for hit in hits if not is_translated(hit)]
        return usable, len(hits) - len(usable)


def _hash_hits(job: _Job, lang: str, lines: list[str]) -> list[SubtitleHit]:
    if job.file_hash is None:
        lines.append("hash search: skipped, the file is too small for a hash")
        return []
    try:
        found = job.client.search_by_hash(job.file_hash, [lang], machine_translated=True)
    except NoHitError:
        found = []
    hits = [hit for hit in found if hit.language == lang and hit.hash_match]
    usable, excluded = job.split(hits)
    lines.append(f"hash search: {len(hits)} hash-matched hit(s), {excluded} excluded (machine or AI translated)")
    return usable


def _title_hits(job: _Job, lang: str, lines: list[str]) -> list[SubtitleHit]:
    if not job.title:
        raise NoTitleError("the file name gives no title for a title search; pass --title (and --season, --episode)")
    episode = f" S{job.season or 0:02d}E{job.episode or 0:02d}" if job.season or job.episode else ""
    found = job.client.search_by_title(job.title, [lang], job.season, job.episode, machine_translated=True)
    hits = [hit for hit in found if hit.language == lang]
    usable, excluded = job.split(hits)
    lines.append(f"title search for {job.title!r}{episode}: {len(hits)} hit(s), {excluded} excluded (machine or AI translated)")
    if not usable:
        raise NoHitError(
            f"no usable {lang} subtitle for {job.title!r}{episode}: all {len(hits)} hit(s) are machine or AI "
            "translated; --allow-machine-translated accepts them"
            if hits
            else f"no {lang} subtitle found for {job.title!r}{episode}"
        )
    return usable


def fetch_language(job: _Job, lang: str, lines: list[str]) -> None:
    """Search, download and save one language, appending its report to `lines`. Raises OpenSubtitlesError."""
    stem = job.video.stem
    hits = _hash_hits(job, lang, lines)
    by_hash = bool(hits)
    if not by_hash:
        hits = _title_hits(job, lang, lines)
    hit = best_hit(hits, stem)
    marker = f" {_marker(hit)}" if is_translated(hit) else ""
    lines.append(f"chosen:{marker} {_one_line(hit.release) or '(no release name)'} ({_why(hit, stem)})")
    ticket = job.client.request_download(hit.file_id)
    data = job.client.fetch_file(ticket)
    try:
        cues = parse_srt(data.decode("utf-8"))
    except UnicodeDecodeError:
        cues = []
    if not cues:
        raise ApiError("the downloaded file is not a UTF-8 SRT with cues")
    job.output_dir.mkdir(parents=True, exist_ok=True)
    target = job.output_dir / f"{stem}.{lang}.srt"
    target.write_bytes(data)
    lines.append(f"saved: {target} ({len(cues)} cues)")
    if by_hash:
        lines.append("offset check: not needed (hash match)")
    else:
        try:
            estimate = subtitle_offset.estimate_offset([(cue.start, cue.end) for cue in cues], job.spans())
            lines.append(offset_line(estimate))
        except (tools.ToolError, OSError, RuntimeError, ImportError) as err:
            lines.append(f"offset check: not done ({_one_line(str(err))})")
    if ticket.remaining is not None:
        renews = f", renews {ticket.reset_time_utc}" if isinstance(ticket.reset_time_utc, str) else ""
        lines.append(f"quota: {ticket.remaining} download(s) remaining{renews}")


def _languages(text: str) -> list[str]:
    languages = list(dict.fromkeys(part.strip().lower() for part in text.split(",") if part.strip()))
    bad = [lang for lang in languages if not _LANGUAGE.fullmatch(lang)]
    if bad or not languages:
        raise ValueError(f"--languages needs codes such as ja,de or pt-br; got {text!r}")
    return languages


def main(
    argv: list[str] | None = None,
    env: Mapping[str, str] | None = None,
    transport: Transport = urllib_transport,
    speech_spans: SpeechSpans = video_speech_spans,
) -> int:
    parser = argparse.ArgumentParser(
        description="Find and download OpenSubtitles subtitles for a video file: by file hash, else by title and episode.",
        epilog=f"Needs {ENV_API_KEY}, {ENV_USERNAME} and {ENV_PASSWORD} in the environment. "
        "After a title search the subtitle offset against the video is checked and reported, never applied.",
    )
    parser.add_argument("video", type=Path, help="the video file")
    parser.add_argument("--languages", required=True, metavar="LIST", help="language codes, comma separated, e.g. ja,de")
    parser.add_argument("--title", help="title for the title search (default: from the file name)")
    parser.add_argument("--season", type=int, help="season number (default: from the file name)")
    parser.add_argument("--episode", type=int, help="episode number (default: from the file name)")
    parser.add_argument(
        "--allow-machine-translated", action="store_true", help="also choose machine- or AI-translated subtitles (marked)"
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="where to save (default: %(default)s)")
    args = parser.parse_args(argv)
    env = os.environ if env is None else env

    def fail(message: str, code: int) -> int:
        print(message, file=sys.stderr)
        return code

    try:
        languages = _languages(args.languages)
    except ValueError as err:
        return fail(str(err), EXIT_USAGE)
    if not args.video.is_file():
        return fail(f"the video file {args.video} does not exist", EXIT_USAGE)
    try:
        check_credentials(env)
        client = Client.from_env(transport, env)
        client.login_from_env(env)
    except OpenSubtitlesError as err:
        return fail(str(err), exit_code(err))
    try:
        file_hash = moviehash(args.video)
    except FileTooSmallError:
        file_hash = None
    parsed_title, parsed_season, parsed_episode = parse_video_name(args.video.stem)
    job = _Job(
        client,
        args.video,
        file_hash,
        args.title or parsed_title,
        args.season if args.season is not None else parsed_season,
        args.episode if args.episode is not None else parsed_episode,
        args.allow_machine_translated,
        args.output_dir,
        speech_spans,
    )
    print(f"video: {args.video.name}, hash: {file_hash or 'none (file too small)'}")
    code, saved = EXIT_OK, 0
    for lang in languages:
        lines: list[str] = []
        try:
            fetch_language(job, lang, lines)
            saved += 1
        except OpenSubtitlesError as err:
            lines.append(f"FAILED: {err}")
            code = code or exit_code(err)
        print("\n".join(f"[{lang}] {line}" for line in lines))
    print(f"{saved} of {len(languages)} language(s) saved")
    return code


if __name__ == "__main__":
    sys.exit(main())
