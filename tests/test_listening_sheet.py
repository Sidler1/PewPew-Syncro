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
    main,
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
