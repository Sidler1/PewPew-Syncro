# OpenSubtitles

An optional command that finds and downloads existing subtitles for a video file from the OpenSubtitles.com REST API. This page describes the command and then records what the official documentation says about the API ([API facts](#api-facts-verified)).

Contents: [What it is and is not](#what-it-is-and-is-not), [Setup](#setup), [The command](#the-command), [Best hit](#best-hit), [Hash search and title fallback](#hash-search-and-title-fallback), [Offset check](#offset-check), [Limits and messages](#limits-and-messages), [Founder check](#founder-check), [Where the command differs from the docs](#where-the-command-differs-from-the-docs), [API facts](#api-facts-verified).

## What it is and is not

- **Strictly optional.** Nothing else in PewPew-Syncro needs it. Without the three environment variables the rest of the tool behaves as before, and the pipeline and the bench never import the package (`tests/test_opensubtitles_optional.py` checks that, and that a run behaves the same with the credentials set).
- **It only downloads.** The subtitle files are saved and reported. They are **not used in the pipeline yet**: they do not replace the speech recognition, they do not feed the glossary and they are not read by the bench. Using them for any of that is a later decision of the founder.
- **It never changes a file.** A subtitle that is found to be shifted against the video is reported, never shifted ([Offset check](#offset-check)).
- **It is a local tool for its own user.** It downloads for the person who runs it, with that person's own OpenSubtitles account, and keeps the file next to the work on that machine. That is inside the terms of use summarised [below](#terms-of-use-for-an-automated-client).

Subtitles on OpenSubtitles are uploaded by users and are **copyrighted**. Downloaded files stay on the local machine: they are git-ignored, never committed, never bundled, never used as training or benchmark data without the rights holders' permission, and never put into an issue, a report or a docs page.

Subtitles provided by <a href="https://opensubtitles.com">OpenSubtitles.com</a>. (The credit that the terms ask of applications on a free key. The command itself prints no credit line, because it shows no subtitle to anybody but its own user.)

## Setup

Three environment variables, set in the shell that runs the command:

| Variable | Content |
| --- | --- |
| `OPENSUBTITLES_API_KEY` | The API key of your own OpenSubtitles API consumer |
| `OPENSUBTITLES_USERNAME` | Your OpenSubtitles.com user name |
| `OPENSUBTITLES_PASSWORD` | Your OpenSubtitles.com password |

```bash
export OPENSUBTITLES_API_KEY=...        # your own key, see below
export OPENSUBTITLES_USERNAME=...
read -rs OPENSUBTITLES_PASSWORD && export OPENSUBTITLES_PASSWORD   # typed, not echoed, not in the shell history
```

- **Where to get the key:** register an account on opensubtitles.com, then create an API key there (the docs call it a consumer; see [Getting started](https://opensubtitles.stoplight.io/docs/opensubtitles-api/e3750fd63a100-getting-started), which says the documentation site itself is not the place to register). A free key is enough: each user signs in with their own account, and downloads count against that account's quota ([Limits](#limits)).
- **Never in the repository.** Do not write the key, the user name or the password into a file the repository tracks (no `.env` that is committed, no script, no docs, no test, no issue or report). Export them in the shell, or keep them in a file outside the repository that you `source`. The command reads them from the environment only, keeps them in memory, and prints none of them: not in the report, not in an error message, not in a log line. The key and the token are sent only to `api.opensubtitles.com` and `vip-api.opensubtitles.com`, never to the download link.
- Use your own key and account. Do not share them and do not create keys or accounts by script (the terms forbid pooling quota).

## The command

```bash
uv run pewpew-syncro-fetch-subtitles VIDEO --languages ja,de [--title T --season N --episode N] [--allow-machine-translated] [--output-dir DIR]
```

| Option | Meaning |
| --- | --- |
| `VIDEO` | The video file. It is read only at its head and tail for the hash |
| `--languages LIST` | Required. Language codes, comma separated, lowercase, for example `ja,de` or `pt-br` |
| `--title`, `--season`, `--episode` | For the title search. Default: parsed from the file name (`Some.Show.S02E03.1080p.mkv` gives the title `Some Show`, season 2, episode 3; `3x07` is read too; without an episode the title ends at a year or a resolution such as `1080p`) |
| `--allow-machine-translated` | Also choose machine- or AI-translated subtitles ([Best hit](#best-hit)) |
| `--output-dir DIR` | Where to save. Default `subtitles/` |

Example, with a made-up file name:

```bash
uv run pewpew-syncro-fetch-subtitles ~/videos/Some.Show.S02E03.1080p.mkv --languages ja,de
```

For each language the command prints a few lines starting with `[ja]`, `[de]` (invented values):

```text
video: Some.Show.S02E03.1080p.mkv, hash: 0000000000030d40
[de] hash search: 0 hash-matched hit(s), 0 excluded (machine or AI translated)
[de] title search for 'Some Show' S02E03: 4 hit(s), 2 excluded (machine or AI translated)
[de] chosen: Some.Show.S02E03.720p (no hash match, not trusted, release 90% like the file name, 5 downloads, rating 0)
[de] saved: subtitles/Some.Show.S02E03.1080p.de.srt (3 cues)
[de] offset check: ok, best shift +0.05 s is within 0.3 s (overlap with speech 80% as is, 82% at the best shift)
[de] quota: 16 download(s) remaining
2 of 2 language(s) saved
```

The report holds counts, release names, the saved path with the cue count, the offset verdict and the remaining quota. It never holds subtitle text, the key, the password or the token (`tests/test_opensubtitles_fetch.py` checks this with marker strings).

**Where the files go.** `subtitles/<video file name without extension>.<language>.srt` relative to the directory the command runs in (run it in the repository root). `/subtitles/` is in `.gitignore`. If you choose another `--output-dir` inside the repository, make sure it is ignored too; the command does not check. An existing file of the same name is overwritten. A download is saved only if it is a UTF-8 SRT with at least one cue; anything else (for example an error page) is refused and nothing is written.

**Languages are independent.** Each language is searched and reported on its own. A language that fails (no hit, quota) does not hide the other, and the command goes on. The exit code is that of the first failing language; every language is reported. Exit codes: 0 all saved, 2 bad input, 3 credentials missing, 4 login refused, 5 API key invalid, 6 quota reached, 7 no hit, 8 any other API or network failure.

## Best hit

Per language a search returns several subtitles. The command orders them by these keys; the first key that differs decides:

1. **Hash match** (the subtitle was matched by the file hash).
2. **Original text** before **AI-translated** before **machine-translated**.
3. **Trusted uploader**.
4. **Release name similarity** to the video file name, from 0 to 1, rounded to two decimals.
5. **More downloads**.
6. **Higher rating**.
7. **The lower subtitle id** (the older upload), so a tie never depends on the order of the answer.

`tests/test_opensubtitles_fetch.py::test_best_hit_ranking` has one case per step. The chosen hit is reported with the reasons in the same order (hash match or not, trusted or not, release similarity, downloads, rating).

**Machine and AI translations.** The API marks them with two flags (`machine_translated`, `ai_translated`, see [Quality fields](#quality-fields-for-ranking)). The command treats both as translations that are **excluded by default**: they are counted in the report (`N excluded (machine or AI translated)`) and not chosen. If every hit of a language is a translation, that language fails with "no usable ... subtitle" and the message names the flag. `--allow-machine-translated` accepts them; they still rank last among otherwise equal hits (step 2), and a chosen one is **marked** in the report line, `chosen: MACHINE-TRANSLATED ...` or `chosen: MACHINE-TRANSLATED (AI) ...`. The file name does not carry the mark, so check the report line before you use such a file. Whether a translated subtitle is good enough for anything is not decided by this command.

## Hash search and title fallback

1. **Hash search first.** The command computes the OpenSubtitles file hash of the video (size plus the first and last 64 KiB, see [File hash](#file-hash)) and searches by it. Only hits that the API marks as hash-matched count. A hash hit means the uploader had **exactly this file** (same bytes), so its timing fits the video by construction; no offset check is needed and none is made (`offset check: not needed (hash match)`).
2. **Title fallback.** Without a hash hit (a re-encoded or re-muxed file, another release, a file of 128 KiB or less that has no hash) the command searches by the title and the season and episode (from the options or the file name). The hits belong to the same work but not necessarily to this file: a different cut, frame rate or intro shifts the cues. That is why the offset check follows. If the file name gives no title and `--title` is missing, the command stops with exit code 2 and says to pass `--title`, `--season` and `--episode`.
3. Both searches ask for the first result page only.

The report line `hash search: ... hash-matched hit(s)` shows which of the two paths a language took: `title search for ...` follows only when the hash search found nothing usable.

## Offset check

After a title search the downloaded subtitle is compared with the speech of the video: the command runs the Silero VAD on the first audio stream (on the CPU, no GPU), shifts the cue times from -3 s to +3 s in steps of 0.02 s and measures at each step how much of the cue time lies in speech. The shift with the highest share is the estimate. The method, its edge rules and the sign convention are described in [Checking the subtitle offset](../benchmarks/clips.md#checking-the-subtitle-offset); this command uses the same function.

Verdicts in the report line:

| Verdict | Meaning |
| --- | --- |
| `ok` | The best shift is within 0.3 s |
| `WARNING` | The best shift is beyond 0.3 s. It is named and **not applied**: the saved file is the one that was downloaded. Shift it yourself if you decide to |
| `WEAK` | The estimate is not reliable (low overlap, a flat curve or a shift at the edge of the range). Music and fight scenes make the VAD less reliable. Check by ear |
| `not done (reason)` | The check could not run, for example `ffmpeg` is missing. The subtitle is still saved |

The shift in the line is the amount to add to the cue times. The command never applies it.

## Limits and messages

Numbers from the docs ([Limits](#limits) in the API facts has the sources): a signed-up user has 20 downloads per 24 hours, a VIP user 1000; searching is not limited by the quota. **Each language of each run costs one download** (the download is counted when the link is requested, also if the file is then refused as not being an SRT). The command always signs in, so it uses your own quota, not the 5 anonymous downloads per IP. The remaining quota and its renewal time are printed after each download.

| Case | What you see | Exit code |
| --- | --- | --- |
| Credentials missing | One line on stderr naming each missing variable, for example `missing environment variables: OPENSUBTITLES_USERNAME, OPENSUBTITLES_PASSWORD (set them ...)`. Nothing is sent to the API. The key counts as missing if it is blank | 3 |
| Login refused | `OpenSubtitles refused the user name or password` (stderr). No retry | 4 |
| API key invalid | `the API key is missing or not recognised (OPENSUBTITLES_API_KEY)` | 5 |
| Quota reached | Per language: `[de] FAILED: the download quota is used up; remaining: -1; renewed in 23 hours and 57 minutes (<UTC time>)`. Other languages that were downloaded before stay saved | 6 |
| No hit | `[de] FAILED: no de subtitle found for 'Some Show' S02E03`, or, when only translations were found, `no usable de subtitle ...: all N hit(s) are machine or AI translated; --allow-machine-translated accepts them` | 7 |
| Rate limit, server error, network error, expired token, a file that is not an SRT, any other refusal | A short message, no secret; try again later. The command does not retry on its own | 8 |
| Bad input (no language, malformed language code, missing video file, no title) | One line on stderr | 2 |

Anything printed as `FAILED` comes from the fixed messages of the client; server text is shortened and any secret in it is replaced before it is shown.

## Founder check

**Open (not run).** The command was built and tested against a fake server only; it has not been run with a real key against the real API. One script does the whole check for the founder, on the Overlord episode file, and prints one block to paste back:

```bash
scripts/founder-opensubtitles-check.sh EPISODE.mkv --languages ja,de
```

It needs the three environment variables ([Setup](#setup)), runs `uv sync` and the command once, and uses the CPU only. The block between `===== PEWPEW OPENSUBTITLES CHECK =====` and `===== END OPENSUBTITLES CHECK =====` contains:

- the video name, the command and the languages;
- per language whether it was found by **hash hit** or **title fallback**, and whether it was saved;
- the report of the command: hits found, hits excluded as machine or AI translated, the chosen subtitle with its release name and flags, the checked offset with its verdict, the remaining quota;
- the messages of the command (stderr, the last 40 lines) and the exit status with its meaning.

A failing command is shown in the block with its message. The block holds no subtitle text. The values of the key and the password, if one ever showed up, become `<redacted>`, and home, cache and repository path prefixes become `<home>`, `<cache>`, `<data>` and `<repo>`. Script and command with options: `scripts/founder-opensubtitles-check.sh VIDEO [--languages ja,de] [--title T --season N --episode N]`.

**Nothing waits for this check.** No other work, command or measurement depends on it. What the founder's run will show: whether a real hash search hits for the Overlord file, whether the title fallback finds a usable release, and what the offset verdicts are. Until then none of this is known, and this page states no result. The subtitle files stay on the founder's machine ([Overlord clips](../benchmarks/clips.md#overlord-clips-local-only-human-references)).

## Where the command differs from the docs

The facts below in [API facts](#api-facts-verified) were not changed. The built code applies some of them differently from a plain reading, for these reasons:

- **Anonymous downloads are not used.** The docs allow 5 downloads per IP without login on a free key. The command always signs in, so the download counts against the user's own quota, which is what the terms ask for a tool that is not a service.
- **Machine- and AI-translated are both excluded by default.** The API includes AI-translated uploads by default and excludes machine-translated ones. The command asks the API to include both (`machine_translated=include`) so that it can count what it excludes, and then filters locally. The ranking puts AI-translated before machine-translated, as the docs say AI translations should be much better.
- **Ranking is local.** The docs advise against server-side ordering (slow, uncached), so the command does not send `order_by` and ranks the first page itself.
- **No retry and no logout.** The docs say to retry a 5xx after one second and to call `DELETE /logout` when finished. The command does neither: it reports the failure and ends, and the token expires by itself after 24 hours.
- **File size range.** The hash is refused for files of 131072 bytes or less. The upper limit of 9,000,000,000 bytes is not checked; for a larger file the hash search simply finds nothing and the title fallback takes over.
- **Error bodies.** The two documented 429 bodies and the two answers for an expired token are mapped by status code and text as the docs advise; the quota error is recognised by its 406 status and the `reset_time` field in the body.

## API facts (verified)

Read on 2026-12-14, unauthenticated, from the official documentation site. The documentation wins over any earlier assumption. Response shapes below list field names only; every value is invented.

Sources (all on `opensubtitles.stoplight.io/docs/opensubtitles-api/`, called "docs" below):

| Short name | Page |
| --- | --- |
| Getting started | [e3750fd63a100-getting-started](https://opensubtitles.stoplight.io/docs/opensubtitles-api/e3750fd63a100-getting-started) |
| Best practices | [6ef2e232095c7-best-practices](https://opensubtitles.stoplight.io/docs/opensubtitles-api/6ef2e232095c7-best-practices) |
| Error codes | [12f131ce12132-error-codes](https://opensubtitles.stoplight.io/docs/opensubtitles-api/12f131ce12132-error-codes) |
| Hash source codes | [xpbw6cpowt72j-hash-source-codes](https://opensubtitles.stoplight.io/docs/opensubtitles-api/xpbw6cpowt72j-hash-source-codes) |
| Subscription prices | [fcgiyz3p7sqn9-api-subscription-prices](https://opensubtitles.stoplight.io/docs/opensubtitles-api/fcgiyz3p7sqn9-api-subscription-prices) |
| Terms of use for integrators | [f43c0749230b3-terms-of-use-for-integrators](https://opensubtitles.stoplight.io/docs/opensubtitles-api/f43c0749230b3-terms-of-use-for-integrators) |
| Changelog | [51ea4c484e6e5-changelog](https://opensubtitles.stoplight.io/docs/opensubtitles-api/51ea4c484e6e5-changelog) |
| Getting help | [q6tjqz7aay7vc-getting-help](https://opensubtitles.stoplight.io/docs/opensubtitles-api/q6tjqz7aay7vc-getting-help) |
| OpenAPI file (endpoint reference, "OpenAPI" below) | [open_api.json](https://opensubtitles.stoplight.io/api/v1/projects/opensubtitles/opensubtitles-api/nodes/open_api.json), version 1.0.1 |

The newest changelog entry is dated 10 November 2026.

### Summary

| Assumption | Result |
| --- | --- |
| Hash: file size plus first and last 64 KiB, 64-bit sum, 16 hex digits | Confirmed, with extra rules (padding, little-endian, size range) |
| API key header plus login that returns a token | Confirmed |
| Token needed for downloads | Differs: not needed on a paid plan, and 5 downloads per IP per 24 h work without login on a free key |
| Required `User-Agent` form | Confirmed: application name plus version |
| One base URL | Differs: login returns a `base_url`, VIP users are moved to a second host |
| Search by moviehash, by title/season/episode, language filter | Confirmed, endpoint and parameters below |
| Download request returns a temporary link, remaining quota and reset time | Confirmed |
| Daily download limits, VIP | Confirmed, numbers below |
| Error bodies for quota, login refused, invalid key | Confirmed, bodies below; the docs give two different 429 bodies and two different answers for an expired token |
| Error body for no hit | Not documented (see [Not documented](#not-documented)) |
| Terms of use for an automated client | Confirmed, summary below |
| Marking of machine- and AI-translated uploads | Confirmed: two boolean fields, see [Quality fields](#quality-fields-for-ranking) |

### File hash

Source: Hash source codes; Changelog (6 October 2026).

- **Confirmed.** The hash is the file size plus a 64-bit checksum of the first and last 64 KB (65536 bytes each, even where they overlap in a small file). It is the Media Player Classic hash and does not depend on the file name.
- The words are summed as little-endian unsigned 64-bit integers, wrapping modulo 2^64. The result is written as 16 lowercase hex digits **with zero padding** (the docs warn that `101eae5380a4769` must be `0101eae5380a4769`). The search parameter accepts exactly `^[a-f0-9]{16}$`.
- OpenSubtitles only accepts files with `131072 < size < 9000000000` bytes. The Python reference implementation returns an error value below 128 KiB, although the prose says overlapping reads are allowed.
- Reference value (the only one documented):

| File | Size | Expected hash |
| --- | --- | --- |
| `breakdance.avi` (linked from the docs on opensubtitles.org) | 12,909,756 bytes | `8e245d9679d31e12` |

- An earlier second test vector (`dummy.rar`) was removed from the docs because the file is no longer available.

### Authentication, headers, base URL

Source: Getting started; Best practices; OpenAPI `/login`; Getting help.

- **Confirmed: two mechanisms.** A static `Api-Key` header identifies the application (the "consumer") and goes on every request. A user JWT goes in `Authorization: Bearer <token>`. Using one key per application is mandatory; a key per user is banned. Never put your own username and password into a released application.
- **Login:** `POST /login`, JSON body fields `username` and `password`, header `Content-Type: application/json`. The 200 response has `user` (`allowed_translations`, `allowed_downloads`, `level`, `user_id`, `ext_installed`, `vip`), `base_url`, `token`, `status`. The token is valid 24 hours and carries its own expiry in the `exp` claim. `DELETE /logout` ends the session; the docs ask clients to call it when finished.
- **Differs: a token is not always needed for downloads.** Only `/download` and `/infos/user` need the token. A free key can download 5 subtitles per IP per 24 h without login (the key owner can switch this off). Any paid plan can call `/download` with the `Api-Key` header only. A consumer marked "Under Development" gets up to 100 downloads per day without login, temporarily.
- **`User-Agent` (confirmed):** the application name plus version, for example `MyApp v1.2.3`; the wrong form is refused (see error table). `X-User-Agent` works if `User-Agent` cannot be set. The docs ask to tell them about a released application.
- **Other headers:** `Accept: */*` (a `406` without body is the symptom of a missing one), and curl-style clients must follow redirects.
- **Base URL (differs):** the default server is `https://api.opensubtitles.com/api/v1`. The login response `base_url` is either `api.opensubtitles.com` or `vip-api.opensubtitles.com` (a second server, `https://vip-api.opensubtitles.com/api/v1`, is listed in OpenAPI). Further requests must go to the returned host, which can have different search-cache time and rate limits. On the VIP host the JWT must be sent with every request, otherwise a 4xx may follow.

### Endpoints and parameters

Source: OpenAPI `/subtitles`, `/download`, `/infos/languages`; Best practices; Changelog.

**Search:** `GET /subtitles`. All parameters can be combined and are treated best as filters.

| Purpose | Parameters |
| --- | --- |
| By file hash | `moviehash` (16 hex digits); `moviehash_match` = `include` (default) or `only`. With `moviehash` the result gets a `moviehash_match` boolean and matching subtitles come first. Adding the file name as `query` improves results. |
| By title | `query` (file name or text), `year`, `type` (`movie`, `episode`, `all`) |
| By external id | `imdb_id`, `tmdb_id`, `id` (movie or episode); an id is more precise than a query |
| Series episode | `parent_imdb_id` or `parent_tmdb_id` or `parent_feature_id`, plus `season_number` and `episode_number`. With the unique id of an episode, send only that id. |
| Language | `languages`: comma separated codes, sorted alphabetically, lowercase, for example `de,en`. Codes come from `GET /infos/languages` (`language_code`, `language_name`); the list includes regional codes such as `pt-pt`, `pt-br`, `zh-cn`, `zh-tw`. |
| Filters | `hearing_impaired` (`include` default, `exclude`, `only`), `foreign_parts_only` (`include` default, `exclude`, `only`), `trusted_sources` (`include` default, `only`), `machine_translated` (`exclude` default, `include`), `ai_translated` (`include` default, `exclude`), `uploader_id` |
| Order and paging | `order_by`, `order_direction` (`asc`, `desc`), `page` |

`order_by` accepts `language`, `download_count`, `new_download_count`, `hearing_impaired`, `hd`, `fps`, `votes`, `points`, `ratings`, `from_trusted`, `foreign_parts_only`, `ai_translated`, `machine_translated`, `upload_date`, `release`, `comments`. The docs advise against server-side ordering (slow, uncached).

Response shape: `total_pages`, `total_count`, `per_page`, `page`, `data[]`. Each entry has `id`, `type`, `attributes` with the fields listed under [Quality fields](#quality-fields-for-ranking) plus `feature_details` (`feature_id`, `feature_type`, `year`, `title`, `movie_name`, `imdb_id`, `tmdb_id`, `season_number`, `episode_number`, `parent_*` ids), `url`, `related_links[]` and `files[]` (`file_id`, `cd_number`, `file_name`). The `file_id` goes to `/download`; it is not the `subtitle_id`.

Search request rules from the docs (performance, they avoid a redirect): send parameters in alphabetical order and lowercase, drop defaults, remove `tt` from IMDB ids and leading zeros from ids, use `+` for spaces. Older clients had `auto_translation`; it is now `machine_translated`.

**Download:** `POST /download`, JSON body: `file_id` (required, integer); optional `sub_format` (from `GET /infos/formats`), `file_name`, `in_fps` and `out_fps` (both needed for a conversion), `timeshift` (seconds), `force_download`. The 200 response has `link`, `file_name`, `requests`, `remaining`, `message`, `reset_time`, `reset_time_utc`:

| Field | Meaning |
| --- | --- |
| `link` | Temporary URL of the file, always UTF-8, SRT unless `sub_format` says otherwise |
| `requests` | Number of downloads counted so far |
| `remaining` | Downloads left (`-1` once the quota is exceeded) |
| `message` | Text with the renewal time |
| `reset_time`, `reset_time_utc` | Time until renewal as text, and as an ISO time in UTC |

The link is temporary and valid for at most 3 hours; do not cache it (the file can be fetched more than once within that time). The download is counted when `/download` is called, not when the file is fetched. `GET /infos/formats` returns `data.output_formats` (a list of format names).

### Limits

Source: Getting started; Best practices; Subscription prices; OpenAPI `/login`; Error codes.

- **Download quota per 24 h:** 5 per IP without login on a free key; 20 for a signed-up user; 1000 for a VIP user. Paid plans: Light 2000, Startup 5000, Basic 15000, Premium 50000, Pro 100000; Enterprise on request. The docs say the counters reset at midnight UTC; the sample quota message in Error codes shows another time of day, so read `reset_time_utc` from the response instead of computing it.
- **VIP:** raises the user's quota from 20 to 1000 per day and moves the client to `vip-api.opensubtitles.com` after login.
- **Search is not limited** by quota ("there is no limit for SearchSubtitles"); only downloads and request speed are.
- **Request rate:** 5 requests per second per IP; 50 per second on Basic and above. `/features` has its own limit of 40 per 10 seconds. `/login` allows 1 per second (Best practices); OpenAPI adds 10 per minute and 30 per hour. Response headers `ratelimit-limit`, `ratelimit-remaining`, `ratelimit-reset` and `x-ratelimit-limit-second`, `x-ratelimit-remaining-second` report the state.
- A client should stop retrying a login that returned 401 with the same credentials. After a 5xx the docs say to retry the same request after one second.

### Error responses

Source: Error codes; Best practices; Getting help. Bodies are JSON unless noted.

| Case | Status | Body fields (invented values) |
| --- | --- | --- |
| Quota reached (`/download`) | `406` | `requests`, `remaining` (`-1`), `message`, `reset_time`, `reset_time_utc` |
| Login refused | `401` | `message` ("Error, invalid username/password"), `status` |
| Invalid or missing `Api-Key` | `403` | `message` ("You cannot consume this service"); a live check on 2026-12-14 without a key also returned a `request_id` field |
| Wrong `User-Agent` | `403` | plain text `403 User-Agent header is wrong; set it to YOUR App name with version eg: MyApp v1.2.3`, not JSON |
| Unknown `file_id` (`/download`) | `406` | `message` ("Invalid file_id"), `status` |
| Wrong or expired token | `406` on `/download` (`message` "invalid token"); Getting started says `500` with a message containing "invalid" | see note |
| Download link expired | `410` | plain text `Error 410 - Invalid or expired link` |
| Rate limit | `429` | Error codes: `message` ("Throttle limit reached. Retry later."), `status`. Best practices: `message` ("API rate limit exceeded"). Both are documented. |
| Server error | `5xx` | retry after one second |

The docs contradict themselves on the expired token and on the 429 body, so a client must key on the status code and treat the body text as informational. A `406` with no body means the `Accept` header is missing.

### Terms of use for an automated client

Source: Terms of use for integrators, last updated 13 October 2026. The page is readable from the docs host; the text matches the copy supplied by the project owner on 2026-12-14. Summary in our own words:

- Each user's own use is free, shared or bulk use is paid. When each user signs in with their own account, downloads count against that user's own quota and a free key is enough, also for paid or ad-supported applications. Commercial use is allowed without approval.
- One key per application. Do not make users create their own API key to run the application (a person creating a key for their own scripts and tools is the intended use). Never ship a username and password in the application.
- Free key: 5 downloads per IP per 24 h work without login, only so that an application works straight after installation; it is not a quota to build on. Serving users without accounts through one key needs a paid plan.
- A free-key application must show the credit "Subtitles provided by OpenSubtitles.com" with a link to `https://opensubtitles.com`, where subtitles are searched or picked. Paid plans do not have to.
- Allowed: keeping a downloaded subtitle for the user who asked for it, on their device or server, next to the video, without time limit; fetching automatically for one signed-in user's own library on that user's quota.
- Not allowed: scraping the website; bulk downloading; mirroring or building a competing database; fetching subtitles nobody asked for to fill a cache or dataset; shipping subtitles downloaded in advance inside the application; keeping a copy on your servers to serve other users; reselling or sublicensing; circumventing quotas, including accounts or keys created by automation to pool quota.
- The `/download` link is temporary: store the file, not the link. If a subtitle is removed and OpenSubtitles asks for deletion, delete the copies on your servers.
- Machine translation of a downloaded subtitle with your own tools is allowed for the user who downloaded it only; do not store the translation on your servers or serve it to others. Reading it aloud for that user is allowed; computing statistics that reproduce no subtitle text is allowed.
- Training or fine-tuning a model on subtitles is not allowed. Access to the API is not a licence to the subtitles; the rights holders' permission is the integrator's responsibility.

For this project this means: a local tool that downloads a subtitle for its own user, with that user's account, and keeps it next to the video is inside the terms. Subtitles must not be committed to the repository, bundled with the application, or used as training or benchmark data without the rights holders' permission.

### Quality fields for ranking

Source: OpenAPI `/subtitles` and the `Subtitle` model; Getting started; a live unauthenticated search on 2026-12-14 (field names only).

| Field (in `attributes`) | Type | Use |
| --- | --- | --- |
| `moviehash_match` | boolean | Present when `moviehash` was sent: the subtitle was matched by the file hash. The OpenAPI response schema does not list it, the prose and the live response do. |
| `machine_translated` | boolean | Machine-translated upload; excluded from results unless `machine_translated=include` |
| `ai_translated` | boolean | AI-translated upload; included by default. The docs say AI-translated subtitles should be much better than machine-translated ones. |
| `from_trusted` | boolean | Uploaded by a trusted source (filter: `trusted_sources=only`) |
| `hearing_impaired` | boolean | Hearing-impaired version (filter available) |
| `foreign_parts_only` | boolean | Foreign-parts-only flag (filter available) |
| `hd` | boolean | HD flag |
| `download_count`, `new_download_count` | integer | Total and recent downloads |
| `ratings`, `votes`, `points` | number | Rating, number of votes, points. `points` is orderable and in the model, but not in the search response schema. |
| `release` | string | Release name the subtitle was made for |
| `fps` | number | Frame rate stored with the subtitle (`0` in some entries); the docs say to take `in_fps` for a conversion from here |
| `upload_date`, `language`, `nb_cd`, `comments`, `uploader` (`uploader_id`, `name`, `rank`) | mixed | Further context |

The live response also contained a `thanks` field that the documentation does not describe.

### Not documented

- **No hit:** neither the docs nor the OpenAPI file give a body or status for a search without a match. The shape (`total_count`, `data`) suggests an empty `data` list, but this could not be checked: an uncached search needs a key, and workers hold none. The client must treat an empty `data` and a missing `moviehash_match` as "no match" and not depend on a specific error.
- **Unauthenticated search:** the documentation requires `Api-Key` on every request. A live search for the documented reference hash succeeded without a key (the response carried a public cache header), while other requests without a key answered `403`. Do not rely on keyless search.
- **Per-endpoint rate limit of `/download`** and the exact length of a `reset_time` window are not stated apart from the values above.
