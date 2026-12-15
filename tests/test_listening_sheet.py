"""The listening sheet: rows from the result JSONs of the separation runs, pairing by model, missing metrics, redaction and
the states without a sheet. Fixture JSONs only, no audio; the module reads no WAV file.
"""

from __future__ import annotations

import json
from pathlib import Path

from pewpew_syncro.benchmarks.listening_sheet import (
    ABSENT,
    NO_PART,
    NO_ROWS,
    add_missing,
    main,
    plan_episode_reuse,
    plan_reuse,
    redact,
    rows_of,
    sort_rows,
    write_sheet,
)

METRICS = {"voice_leakage": 0.123456, "leakage_floor": 0.05, "voice_rms_in_cues_db": -3.5}
PARTED = {"voice_leakage": 0.2, "leakage_floor": 0.07, "voice_rms_in_cues_db": -4.5}


def clip_json(folder: Path, name: str = "clip-a", model: str | None = None, **extra) -> Path:
    """A `result.json` of a clip run: mix and background excerpts and, with `seam`, the seam excerpts of the parted run."""
    clip = {
        **METRICS,
        "excerpts": {"mix": f"excerpts/{name}.mix.wav", "background": f"excerpts/{name}.background.wav"},
        **extra,
    }
    settings = {"language": "ja", **({} if model is None else {"separation_model": model})}
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "result.json"
    path.write_text(json.dumps({"mode": "separation", "settings": settings, "clips": {name: clip}}), encoding="utf-8")
    return path


def episode_json(folder: Path, name: str = "ep1", quality: dict | None = None, seams: tuple[int, ...] = (1, 2)) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "excerpts").mkdir(exist_ok=True)
    for number in seams:
        (folder / "excerpts" / f"{name}.background_seam{number}.wav").write_bytes(b"")
    section = {"separation_quality": quality if quality is not None else {**METRICS, "not_computed": None}}
    path = folder / "episode.json"
    path.write_text(
        json.dumps({"mode": "episode", "settings": {"separation_model": "bandit-plus"}, "clips": {name: section}}),
        encoding="utf-8",
    )
    return path


def test_a_clip_run_gives_a_row_per_excerpt_with_the_metrics_of_its_stem(tmp_path):
    seam = {"seam": {"parted": PARTED, "excerpt": "excerpts/clip-a.background_seam1.wav",
                     "max_excerpt": "excerpts/clip-a.background_seam_max.wav"}}
    rows = rows_of(clip_json(tmp_path / "run", **seam))

    by_kind = {row.kind: row for row in rows}
    assert list(by_kind) == ["mix", "background", "seam 1", "seam max"]
    assert by_kind["background"].path == (tmp_path / "run" / "excerpts" / "clip-a.background.wav").as_posix()
    assert (by_kind["background"].voice_leakage, by_kind["background"].leakage_floor, by_kind["background"].voice_db) == (
        0.123456, 0.05, -3.5,
    )
    # the seam excerpts are cut from the parted run's background, so they carry that run's metrics
    for kind in ("seam 1", "seam max"):
        assert (by_kind[kind].voice_leakage, by_kind[kind].leakage_floor, by_kind[kind].voice_db) == (0.2, 0.07, -4.5)
    # the mix is no stem: no metric of its own
    assert (by_kind["mix"].voice_leakage, by_kind["mix"].leakage_floor, by_kind["mix"].voice_db) == (None, None, None)


def test_a_missing_seam_max_excerpt_gives_no_row_for_it(tmp_path):
    rows = rows_of(clip_json(tmp_path, seam={"parted": PARTED, "excerpt": "excerpts/clip-a.background_seam1.wav"}))

    assert [row.kind for row in rows] == ["mix", "background", "seam 1"]


def test_an_episode_run_gives_one_row_per_seam_excerpt_on_disk_with_the_whole_stem_metrics(tmp_path):
    rows = rows_of(episode_json(tmp_path, seams=(2, 1)))

    assert [(row.clip, row.kind) for row in rows] == [("ep1", "seam 1"), ("ep1", "seam 2")]
    assert {(row.voice_leakage, row.leakage_floor, row.voice_db) for row in rows} == {(0.123456, 0.05, -3.5)}


def test_a_run_without_a_model_setting_is_the_default_model_and_the_setting_names_the_other(tmp_path):
    assert {row.model for row in rows_of(clip_json(tmp_path / "a"))} == {"bandit-plus"}
    assert {row.model for row in rows_of(clip_json(tmp_path / "b", model="bandit-v2-multi"))} == {"bandit-v2-multi"}


def test_rows_of_different_models_of_one_excerpt_stand_next_to_each_other_sorted_by_clip_kind_model(tmp_path):
    seam = {"seam": {"parted": PARTED, "excerpt": "excerpts/clip-a.background_seam1.wav"}}
    rows = [
        *rows_of(clip_json(tmp_path / "v2", model="bandit-v2-multi", **seam)),
        *rows_of(clip_json(tmp_path / "plus", **seam)),
        *rows_of(clip_json(tmp_path / "other", name="clip-0", model="bandit-v2-multi")),
    ]

    ordered = [(row.clip, row.kind, row.model) for row in sort_rows(rows)]

    assert ordered == [
        ("clip-0", "mix", "bandit-v2-multi"),
        ("clip-0", "background", "bandit-v2-multi"),
        ("clip-a", "mix", "bandit-plus"),
        ("clip-a", "mix", "bandit-v2-multi"),
        ("clip-a", "background", "bandit-plus"),
        ("clip-a", "background", "bandit-v2-multi"),
        ("clip-a", "seam 1", "bandit-plus"),
        ("clip-a", "seam 1", "bandit-v2-multi"),
    ]


def test_seam_excerpts_sort_by_their_number_and_seam_max_comes_last(tmp_path):
    rows = [
        *rows_of(episode_json(tmp_path / "e", name="clip-a", seams=(10, 2, 1))),
        *rows_of(clip_json(tmp_path / "c", seam={"parted": PARTED, "max_excerpt": "excerpts/clip-a.background_seam_max.wav"})),
    ]

    assert [row.kind for row in sort_rows(rows)] == ["mix", "background", "seam 1", "seam 2", "seam 10", "seam max"]


def test_a_missing_or_unusable_metric_is_written_as_absent(tmp_path):
    folder = tmp_path / "run"
    path = clip_json(folder, voice_leakage=None, leakage_floor="n/a", voice_rms_in_cues_db=float("nan"))
    sheet, count, _state, _notes = write_sheet([path], tmp_path / "out", "20261231", env={}, cwd=str(tmp_path))

    assert sheet is not None and count == 2
    background = next(line for line in sheet.read_text(encoding="utf-8").splitlines() if "| background |" in line)
    cells = [cell.strip() for cell in background.strip("|").split("|")]
    assert cells[4:7] == [ABSENT, ABSENT, ABSENT]


def test_a_json_without_the_new_metrics_still_gives_its_rows_with_absent(tmp_path):
    folder = tmp_path / "old"
    folder.mkdir()
    (folder / "result.json").write_text(
        json.dumps({"mode": "separation", "settings": {}, "clips": {"c": {"excerpts": {"background": "excerpts/c.background.wav"}}}}),
        encoding="utf-8",
    )
    sheet, _count, _state, _notes = write_sheet([folder / "result.json"], tmp_path / "out", "20261231", env={}, cwd=str(tmp_path))

    row = next(line for line in sheet.read_text(encoding="utf-8").splitlines() if "| background |" in line)
    assert row.count(ABSENT) == 3 and row.endswith("|  |  |  |")


def test_the_sheet_has_the_header_the_columns_and_empty_cells_to_fill_in(tmp_path):
    sheet, count, state, notes = write_sheet(
        [clip_json(tmp_path / "run")], tmp_path / "out", "20261231", env={}, cwd="/nowhere",
    )

    text = sheet.read_text(encoding="utf-8")
    assert count == 2 and notes == [] and state == f"listening sheet: {sheet.as_posix()} (2 rows)"
    assert sheet.name == "listening-sheet_20261231.md"
    assert "Nothing needs typing in a terminal" in text
    assert "send it back" in text.lower()
    table = [line for line in text.splitlines() if line.startswith("|")]
    assert table[0] == (
        "| clip or episode | model | kind | excerpt | voice_leakage | leakage_floor | voice_dB | "
        "speech audible in background (yes/no) | artefacts 1–5 | seam audible (yes/no) |"
    )
    background = [cell.strip() for cell in table[3].strip("|").split("|")]
    assert background[:3] == ["clip-a", "bandit-plus", "background"] and background[4:] == ["0.123", "0.050", "-3.5", "", "", ""]


def test_home_cache_data_and_repository_prefixes_are_replaced():
    env = {"HOME": "/home/alice", "XDG_CACHE_HOME": "/home/alice/.cache", "XDG_DATA_HOME": "/home/alice/.local/share", "PWD": "/work/repo"}

    assert redact("/work/repo/docs/x.md", env, "/work/repo") == "<repo>/docs/x.md"
    assert redact("/home/alice/.cache/uv/w.wav", env, "/work/repo") == "<cache>/uv/w.wav"
    assert redact("/home/alice/.local/share/runa/a", env, "/work/repo") == "<data>/runa/a"
    assert redact("/home/alice/Videos/e.mkv", env, "/work/repo") == "<home>/Videos/e.mkv"
    assert redact("/home/bob/x and /Users/carol/y", env, "/work/repo") == "<home>/x and <home>/y"
    assert redact("benchmarks/results/a.wav", env, "/work/repo") == "benchmarks/results/a.wav"


def test_the_sheet_and_its_state_line_hold_no_local_path(tmp_path):
    home = tmp_path / "home" / "alice"
    run = home / ".cache" / "run"
    path = clip_json(run, name="clip-a")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["clips"]["clip-a"]["excerpts"]["mix"] = f"{home}/Videos/clip-a.mix.wav"  # an absolute path inside the JSON
    path.write_text(json.dumps(data), encoding="utf-8")
    env = {"HOME": str(home), "XDG_CACHE_HOME": str(home / ".cache"), "PWD": str(tmp_path / "repo")}

    sheet, _count, state, _notes = write_sheet([path], tmp_path / "repo" / "out", "20261231", env=env, cwd=str(tmp_path / "repo"))

    text = sheet.read_text(encoding="utf-8")
    assert "alice" not in text and str(tmp_path) not in text
    assert "<cache>/run/excerpts/clip-a.background.wav" in text and "<home>/Videos/clip-a.mix.wav" in text
    assert "<repo>/out/listening-sheet_20261231.md" in state and "alice" not in state


def test_no_result_file_gives_no_sheet_and_the_no_part_state(tmp_path):
    sheet, count, state, notes = write_sheet([], tmp_path / "out", "20261231")

    assert (sheet, count, state, notes) == (None, 0, "no separation part ran, no listening sheet", [])
    assert not (tmp_path / "out").exists()


def test_result_files_without_a_usable_excerpt_give_no_sheet_and_name_the_unusable_files(tmp_path):
    other = tmp_path / "bench.json"
    other.write_text(json.dumps({"mode": "vad_only", "clips": {}}), encoding="utf-8")
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    empty = tmp_path / "empty" / "result.json"
    empty.parent.mkdir()
    empty.write_text(json.dumps({"mode": "separation", "settings": {}, "clips": {}, "failed": {"c": "boom"}}), encoding="utf-8")

    sheet, count, state, notes = write_sheet([other, broken, empty, tmp_path / "missing.json"], tmp_path / "out", "20261231")

    assert (sheet, count, state) == (None, 0, NO_ROWS)
    assert len(notes) == 3 and any("not a separation or episode result" in note for note in notes)
    assert not (tmp_path / "out").exists()


def test_an_existing_sheet_is_not_overwritten_and_the_next_gets_a_suffix(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "listening-sheet_20261231.md").write_text("an earlier sheet\n", encoding="utf-8")
    (out / "listening-sheet_20261231_2.md").write_text("another\n", encoding="utf-8")

    sheet, _count, _state, _notes = write_sheet([clip_json(tmp_path / "run")], out, "20261231", env={}, cwd="/nowhere")

    assert sheet.name == "listening-sheet_20261231_3.md"
    assert (out / "listening-sheet_20261231.md").read_text(encoding="utf-8") == "an earlier sheet\n"


def test_the_command_line_prints_the_state_and_the_notes_go_to_standard_error(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    good = clip_json(Path("run"))

    assert main(["--out-dir", "out", "--date", "20261231", str(good), "nope.json"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "listening sheet: out/listening-sheet_20261231.md (2 rows)\n"
    assert "nope.json" in captured.err
    assert main(["--out-dir", "out2"]) == 0
    assert capsys.readouterr().out == NO_PART + "\n"


STAMP_OLD, STAMP_MID, STAMP_NEW, STAMP_THIS = "20261201T080000Z", "20261203T080000Z", "20261205T080000Z", "20261207T143326Z"


def separation_root(tmp_path: Path) -> Path:
    return tmp_path / "benchmarks" / "results" / "separation"


def this_run(root: Path, stamp: str = STAMP_THIS) -> Path:
    """The result of the run being written up: a clip run of the non-default model."""
    return clip_json(root / stamp, model="bandit-v2-multi")


def test_the_newest_earlier_default_model_clip_run_is_picked_by_its_folder_timestamp(tmp_path):
    root = separation_root(tmp_path)
    clip_json(root / STAMP_OLD)
    newest = clip_json(root / STAMP_NEW, model="bandit-plus")  # an explicit default model counts too
    clip_json(root / STAMP_MID)

    reuse = plan_reuse([this_run(root)], root, env={}, cwd="/nowhere")

    assert reuse.file == newest
    assert reuse.line == f"reused, not run again: {newest.as_posix()} (newest earlier bandit-plus clip run by folder timestamp)"


def test_a_missing_earlier_run_is_a_note_and_picks_nothing(tmp_path):
    root = separation_root(tmp_path)

    for earlier in (None, "not-a-stamp"):  # no folder at all, or a folder without a timestamp name
        if earlier:
            clip_json(root / earlier)
        reuse = plan_reuse([this_run(root)], root, env={}, cwd="/nowhere")
        assert reuse.file is None
        assert reuse.line is not None and reuse.line.startswith("note: no earlier default-model clip run under ")
        assert "reused" not in reuse.line


def test_an_earlier_run_of_another_model_is_never_picked(tmp_path):
    root = separation_root(tmp_path)
    clip_json(root / STAMP_NEW, model="bandit-v2-multi")
    episode_json(root / STAMP_MID)  # a default-model episode result is no clip result
    older_default = clip_json(root / STAMP_OLD)

    assert plan_reuse([this_run(root)], root, env={}, cwd="/nowhere").file == older_default
    older_default.unlink()
    reuse = plan_reuse([this_run(root)], root, env={}, cwd="/nowhere")
    assert reuse.file is None and reuse.line.startswith("note: no earlier default-model clip run")


def test_a_later_run_is_never_picked_and_neither_is_a_folder_of_the_run_itself(tmp_path):
    root = separation_root(tmp_path)
    this = this_run(root)
    clip_json(root / "20261231T000000Z")  # a default-model run made after this one
    earlier = clip_json(root / STAMP_OLD)

    reuse = plan_reuse([this], root, env={}, cwd="/nowhere")

    assert reuse.file == earlier
    this.unlink()  # the run's own folder holds no default result in any case; only the later run is left
    (root / STAMP_OLD / "result.json").unlink()
    assert plan_reuse([clip_json(root / STAMP_THIS, model="bandit-v2-multi")], root, env={}, cwd="/nowhere").file is None


def test_a_run_with_the_default_model_or_without_a_clip_run_needs_no_reuse(tmp_path):
    root = separation_root(tmp_path)
    clip_json(root / STAMP_OLD)

    assert plan_reuse([clip_json(root / STAMP_THIS)], root) == plan_reuse([], root)
    assert plan_reuse([clip_json(root / STAMP_THIS)], root).line is None
    both = [clip_json(root / STAMP_THIS), clip_json(root / "20261207T150000Z", model="bandit-v2-multi")]
    assert plan_reuse(both, root).line is None
    assert plan_reuse([episode_json(root / STAMP_THIS)], root).line is None  # an episode run triggers nothing


def test_the_reused_rows_pair_with_the_new_models_and_show_absent_for_missing_metrics(tmp_path):
    root = separation_root(tmp_path)
    folder = root / STAMP_OLD
    folder.mkdir(parents=True)
    # the earlier default run recorded only voice_leakage
    (folder / "result.json").write_text(
        json.dumps({
            "mode": "separation", "settings": {},
            "clips": {"clip-a": {"voice_leakage": 0.4, "excerpts": {"mix": "excerpts/clip-a.mix.wav", "background": "excerpts/clip-a.background.wav"}}},
        }),
        encoding="utf-8",
    )
    new = this_run(root)
    reuse = plan_reuse([new], root, env={}, cwd="/nowhere")

    sheet, count, _state, notes = write_sheet([new], tmp_path / "out", "20261231", env={}, cwd="/nowhere", reused=reuse.file)

    text = sheet.read_text(encoding="utf-8")
    table = [[cell.strip() for cell in line.strip("|").split("|")] for line in text.splitlines() if line.startswith("| ")][1:]
    assert count == 4 and notes == []
    assert [(row[0], row[1], row[2]) for row in table] == [
        ("clip-a", "bandit-plus", "mix"),
        ("clip-a", "bandit-v2-multi", "mix"),
        ("clip-a", "bandit-plus", "background"),
        ("clip-a", "bandit-v2-multi", "background"),
    ]
    assert table[2][4:7] == ["0.400", ABSENT, ABSENT]  # reused: only the recorded metric
    assert table[3][4:7] == ["0.123", "0.050", "-3.5"]
    assert "reused, not run again" in text and f"`{reuse.file.as_posix()}`" in text


def test_a_sheet_without_a_reused_run_has_no_reuse_paragraph(tmp_path):
    sheet, _count, _state, _notes = write_sheet([this_run(separation_root(tmp_path))], tmp_path / "out", "20261231", env={}, cwd="/nowhere")

    assert "not run again" not in sheet.read_text(encoding="utf-8")


def test_the_command_line_names_the_reused_file_or_the_note_and_exits_0(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = Path("benchmarks") / "results" / "separation"
    new = this_run(root)

    assert main(["--out-dir", "out", "--date", "20261231", "--reuse-from", str(root), str(new)]) == 0
    first = capsys.readouterr().out.splitlines()
    assert first[0] == "listening sheet: out/listening-sheet_20261231.md (2 rows)"
    assert first[1].startswith("note: no earlier default-model clip run under benchmarks/results/separation") and len(first) == 2

    clip_json(root / STAMP_OLD)
    assert main(["--out-dir", "out", "--date", "20261231", "--reuse-from", str(root), str(new)]) == 0
    second = capsys.readouterr().out.splitlines()
    assert second[0] == "listening sheet: out/listening-sheet_20261231_2.md (4 rows)"
    assert second[1].startswith(f"reused, not run again: {(root / STAMP_OLD / 'result.json').as_posix()} ")


def test_the_reused_path_is_redacted(tmp_path):
    home = tmp_path / "home" / "alice"
    root = home / ".cache" / "separation"
    earlier = clip_json(root / STAMP_OLD)
    env = {"HOME": str(home), "XDG_CACHE_HOME": str(home / ".cache"), "PWD": str(tmp_path / "repo")}

    reuse = plan_reuse([this_run(root)], root, env=env, cwd=str(tmp_path / "repo"))
    sheet, _count, _state, _notes = write_sheet(
        [this_run(root)], tmp_path / "repo" / "out", "20261231", env=env, cwd=str(tmp_path / "repo"), reused=earlier,
    )

    assert "alice" not in reuse.line and reuse.line.startswith("reused, not run again: <cache>/separation/")
    assert "alice" not in sheet.read_text(encoding="utf-8")


def episode_result(
    folder: Path, name: str = "ep1", model: str | None = None, video: str | None = "ep1.mkv", audio: float | None = 1422.1,
    seams: tuple[int, ...] = (1, 2),
) -> Path:
    """An `episode.json` as the bench writes it (file name, audio seconds, model) with empty seam excerpt files."""
    (folder / "excerpts").mkdir(parents=True, exist_ok=True)
    for number in seams:
        (folder / "excerpts" / f"{name}.background_seam{number}.wav").write_bytes(b"")
    section = {"separation_quality": dict(METRICS), **({} if audio is None else {"audio_seconds": audio})}
    report = {
        "mode": "episode", "settings": {} if model is None else {"separation_model": model}, "clips": {name: section},
        **({} if video is None else {"episode": video}),
    }
    path = folder / "episode.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    return path


def test_the_same_episode_of_two_models_is_paired_per_seam_and_a_seam_only_one_has_gets_a_missing_row(tmp_path):
    plus = rows_of(episode_result(tmp_path / "plus", seams=(1,)))
    v2 = rows_of(episode_result(tmp_path / "v2", model="bandit-v2-multi", seams=(1, 2, 3)))

    rows = sort_rows(add_missing([*plus, *v2]))

    assert [(row.kind, row.model, row.missing) for row in rows] == [
        ("seam 1", "bandit-plus", False),
        ("seam 1", "bandit-v2-multi", False),
        ("seam 2", "bandit-plus", True),
        ("seam 2", "bandit-v2-multi", False),
        ("seam 3", "bandit-plus", True),
        ("seam 3", "bandit-v2-multi", False),
    ]
    assert all(row.path == "" and row.voice_leakage is None for row in rows if row.missing)


def test_one_model_alone_gets_no_missing_row_whichever_model_it_is(tmp_path):
    for model in (None, "bandit-v2-multi"):
        rows = rows_of(episode_result(tmp_path / str(model), model=model))

        assert add_missing(rows) == rows


def test_episodes_with_another_file_name_or_audio_length_are_not_paired_and_get_no_missing_rows(tmp_path):
    plus = rows_of(episode_result(tmp_path / "plus", seams=(1, 2)))
    other_length = rows_of(episode_result(tmp_path / "len", model="bandit-v2-multi", audio=900.0, seams=(1,)))
    other_name = rows_of(episode_result(tmp_path / "name", model="bandit-v2-multi", video="other.mkv", seams=(1,)))
    unknown_length = rows_of(episode_result(tmp_path / "unknown", model="bandit-v2-multi", audio=None, seams=(1,)))

    for different in (other_length, other_name, unknown_length):
        assert not any(row.missing for row in add_missing([*plus, *different]))
    # the same name and rounded length is the same episode, a missing video key falls back to the clip name
    assert plus[0].episode == "ep1.mkv|1422"
    assert rows_of(episode_result(tmp_path / "old", video=None))[0].episode == "ep1|1422"


def test_a_clip_row_is_never_a_candidate_for_a_missing_row(tmp_path):
    clip = rows_of(clip_json(tmp_path / "clip", model="bandit-v2-multi"))
    episode = rows_of(episode_result(tmp_path / "ep"))

    assert add_missing([*clip, *episode]) == [*clip, *episode]


def test_the_sheet_marks_the_missing_excerpt_and_counts_only_real_excerpts(tmp_path):
    plus = episode_result(tmp_path / "plus", seams=(1,))
    v2 = episode_result(tmp_path / "v2", model="bandit-v2-multi", seams=(1, 2))

    sheet, count, state, notes = write_sheet([plus, v2], tmp_path / "out", "20261231", env={}, cwd=str(tmp_path))

    assert sheet is not None and count == 3 and "(3 rows)" in state and notes == []
    lines = [line for line in sheet.read_text(encoding="utf-8").splitlines() if line.startswith("| ep1 ")]
    assert [line.split(" | ")[1:3] for line in lines] == [
        ["bandit-plus", "seam 1"], ["bandit-v2-multi", "seam 1"], ["bandit-plus", "seam 2"], ["bandit-v2-multi", "seam 2"],
    ]
    assert "missing: this model's run has no such excerpt | absent | absent | absent |  |  |  |" in lines[2]


def test_a_broken_or_partial_episode_file_is_noted_and_the_other_models_rows_stay(tmp_path):
    good = episode_result(tmp_path / "good", model="bandit-v2-multi", seams=(1,))
    broken = tmp_path / "broken" / "episode.json"
    broken.parent.mkdir()
    broken.write_text('{"mode": "episode", "clips": ', encoding="utf-8")
    partial = tmp_path / "partial" / "episode.json"
    partial.parent.mkdir()
    partial.write_text(json.dumps({"mode": "episode", "episode": 7, "clips": {"ep1": {"audio_seconds": "x"}, "bad": 3}}), encoding="utf-8")

    sheet, count, _state, notes = write_sheet([broken, partial, good], tmp_path / "out", "20261231", env={}, cwd=str(tmp_path))

    assert sheet is not None and count == 1
    assert len(notes) == 1 and "broken" in notes[0]  # only the unreadable one is named; the partial one just has no excerpts


def _earlier(root: Path, stamp: str, **kwargs) -> Path:
    return episode_result(root / stamp, **kwargs)


def test_the_newest_earlier_default_episode_run_of_the_same_episode_with_excerpts_is_reused(tmp_path):
    root = tmp_path / "separation"
    _earlier(root, "20261201T080000Z")
    newest = _earlier(root, "20261205T080000Z")
    _earlier(root, "20261206T080000Z", audio=900.0)  # newer, another episode
    _earlier(root, "20261207T080000Z", video="other.mkv")  # newer, another episode name
    _earlier(root, "20261208T080000Z", model="bandit-v2-multi")  # newer, another model
    _earlier(root, "20261209T080000Z", seams=())  # newer, no excerpt files on disk
    current = episode_result(root / "20261210T080000Z", model="bandit-v2-multi")

    reuse = plan_episode_reuse([current], root, env={}, cwd="/nowhere")

    assert reuse.file == newest
    assert reuse.line is not None and reuse.line.startswith("reused, not run again: ") and f"{newest.as_posix()}" in reuse.line


def test_no_episode_reuse_is_planned_when_the_default_model_ran_or_no_episode_ran(tmp_path):
    root = tmp_path / "separation"
    _earlier(root, "20261201T080000Z")
    default = episode_result(root / "20261210T080000Z")
    other = episode_result(root / "20261211T080000Z", model="bandit-v2-multi")

    assert plan_episode_reuse([default], root).file is None and plan_episode_reuse([default], root).line is None
    assert plan_episode_reuse([default, other], root).line is None
    assert plan_episode_reuse([clip_json(tmp_path / "clip", model="bandit-v2-multi")], root).line is None  # no episode run: no episode reuse
    assert plan_episode_reuse([], root).line is None


def test_an_earlier_run_that_is_unusable_gives_a_note_and_no_file(tmp_path):
    root = tmp_path / "separation"
    broken = root / "20261201T080000Z" / "episode.json"
    broken.parent.mkdir(parents=True)
    broken.write_text("{", encoding="utf-8")
    _earlier(root, "20261202T080000Z", audio=900.0)
    _earlier(root, "20261203T080000Z", seams=())
    current = episode_result(root / "20261210T080000Z", model="bandit-v2-multi")

    reuse = plan_episode_reuse([current], root, env={}, cwd="/nowhere")

    assert reuse.file is None
    assert reuse.line == (
        f"note: no earlier default-model run of the same episode with excerpts under {root.as_posix()}, "
        "so the sheet has no bandit-plus episode rows"
    )


def test_the_main_function_writes_the_paired_sheet_with_the_reused_episode_run_and_prints_its_line(tmp_path, capsys):
    root = tmp_path / "separation"
    reused = _earlier(root, "20261205T080000Z", seams=(1, 2))
    current = episode_result(root / "20261210T080000Z", model="bandit-v2-multi", seams=(1,))

    code = main([str(current), "--out-dir", str(tmp_path / "out"), "--date", "20261231", "--reuse-from", str(root)])

    out = capsys.readouterr().out.splitlines()
    assert code == 0
    assert out[0].endswith("(3 rows)") and out[1].startswith("reused, not run again: ") and reused.as_posix() in out[1]
    text = (tmp_path / "out" / "listening-sheet_20261231.md").read_text(encoding="utf-8")
    assert "episode rows were not measured in this run" in text
    assert text.count("missing: this model's run has no such excerpt") == 1
