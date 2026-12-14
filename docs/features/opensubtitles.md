# OpenSubtitles

Notes on using the OpenSubtitles.com REST API as a source of existing subtitles. This page records what the official documentation says before anything is built on it. It is research only: no client exists yet.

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
