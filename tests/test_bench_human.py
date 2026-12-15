"""Clips with a human reference are scored in their own section, apart from the totals and the baseline."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from test_bench import LIMIT, VIDEO, fake_clock, fake_meter, fake_pipeline
from test_bench_report import SYSTEM, compact_json, the_block

from pewpew_syncro.benchmarks import bench
from pewpew_syncro.benchmarks.bench import ClipInput
from pewpew_syncro.config import Config
from pewpew_syncro.steps.base import Segment

ROOT = Path(__file__).resolve().parents[1]
WHEN = datetime(2026, 12, 14, tzinfo=UTC)
# The fake pipeline always hears "こんにちは" and "さようなら" and translates to "Hallo" and "Tschüss".
RANGES = "overlord-ranges.json"
HUMAN_META = {
    "local_only": True, "reference_kind": "human", "scene_type": "dialogue", "hearing_impaired_reference": True,
    "ranges_file": RANGES,
}
JA_SRT = "1\n00:00:00,000 --> 00:00:02,000\nこんにちは\n\n2\n00:00:03,000 --> 00:00:05,000\n（笑い）さよなら\n"
DE_SRT = "1\n00:00:00,000 --> 00:00:02,000\n[Musik] Hallo\n\n2\n00:00:03,000 --> 00:00:05,000\nTschüss\n"


def cues(*texts):
    return [Segment(3.0 * i, 3.0 * i + 2.0, text) for i, text in enumerate(texts)]


def scored(name, ja, de, human=False, scene=None):
    clip = ClipInput(name, VIDEO, cues(*ja), cues(*de), human_reference=human, scene=scene)
    return bench.benchmark_clip(
        clip, Config(input_video=VIDEO), LIMIT, build_pipeline=fake_pipeline, meter=fake_meter({}), clock=fake_clock(*range(6))
    )


def machine_results():
    return [scored("a", ["こんにちは", "さようなら"], ["Hallo", "Tschüss"]), scored("b", ["こんにちわ"], ["Hallo"])]


def human_results():
    return [
        # CER 1/9: the reference has 9 characters, the hypothesis has one more (う). chrF 100: same German text.
        scored("overlord-dialogue", ["こんにちは", "さよなら"], ["Hallo", "Tschüss"], human=True, scene="dialogue"),
        # CER 5/5: five inserted characters. chrF 66.64: "Hallo" against "HalloTschüss".
        scored("overlord-fight", ["さようなら"], ["Hallo"], human=True, scene="fight"),
    ]


def report_of(results, skipped=None):
    return json.loads(json.dumps(bench.build_report(
        Config(input_video=VIDEO, preset="fast"), 8.0, results, skipped or {}, {}, {}, WHEN
    )))


def test_the_human_section_has_cer_and_chrf_per_clip_and_in_total_with_written_out_values():
    human = report_of([*machine_results(), *human_results()])["human_reference"]
    assert human["reference"] == "human"
    assert {name: (s["scene"], s["cer"], s["chrf"]) for name, s in human["clips"].items()} == {
        "overlord-dialogue": ("dialogue", 0.1111, 100.0),
        "overlord-fight": ("fight", 1.0, 66.64),
    }
    # Totals over the joined texts: CER 6 edits over 14 reference characters; chrF of "HalloTschüssHallo"
    # against "HalloTschüssHalloTschüss".
    assert (human["total"]["cer"], human["total"]["chrf"]) == (0.4286, 91.12)
    assert "not comparable" in human["note"] and "freer translation, different segmentation" in human["note"]


def test_the_overall_figures_and_the_baseline_columns_are_the_same_with_and_without_human_clips():
    without = report_of(machine_results())
    with_human = report_of([*machine_results(), *human_results()])
    assert "human_reference" not in without
    assert {key: value for key, value in with_human.items() if key != "human_reference"} == without
    assert json.dumps(with_human["total"]) == json.dumps(without["total"])
    assert set(with_human["clips"]) == {"a", "b"}
    # byte-identical text of the machine part, the human section only follows it
    assert bench.format_report(with_human).startswith(bench.format_report(without) + "\n\n")


def test_the_block_shows_the_human_section_after_the_machine_tables_and_not_in_the_summary():
    machine = report_of(machine_results())
    both = report_of([*machine_results(), *human_results()])
    plain = bench.render_report(SYSTEM, [machine])
    block = bench.render_report(SYSTEM, [both])
    before, heading, after = block.partition(bench.HUMAN_HEADING)
    assert heading
    assert "overlord" not in before.split("result JSON")[0]  # not in the summary, per-clip or total tables
    assert before.rstrip("\n") == plain[: plain.index("\n\nresult JSON (one line per preset):")].rstrip("\n")
    rows = [line.split() for line in after.splitlines() if line.startswith(("overlord-", "HUMAN TOTAL"))]
    assert [row[:4] for row in rows] == [
        ["overlord-dialogue", "dialogue", "0.111", "100.0"],
        ["overlord-fight", "fight", "1.000", "66.6"],
        ["HUMAN", "TOTAL", "0.429", "91.1"],
    ]
    lines = after.splitlines()
    assert lines[1] == (
        "note: chrF against the human German translation is not comparable with the machine-reference baseline "
        "(freer translation, different segmentation)"
    )
    assert "human_reference" in block.splitlines()[-2]


def test_a_report_with_only_human_clips_is_shown_and_has_no_machine_total():
    report = report_of(human_results())
    assert report["clips"] == {} and report["total"] is None
    text = bench.render_report(SYSTEM, [report])
    assert bench.HUMAN_HEADING in text and "overlord-fight" in text
    assert "TOTAL" in text  # the HUMAN TOTAL row


def test_an_overlong_human_clip_still_raises_the_report_level_warning():
    result = bench.benchmark_clip(
        ClipInput("overlord-fight", VIDEO, cues("さようなら"), cues("Hallo"), human_reference=True),
        Config(input_video=VIDEO), LIMIT, build_pipeline=fake_pipeline,
        meter=fake_meter({"transcribe": 9 * bench.GIB}), clock=fake_clock(*range(6)),
    )
    report = report_of([*machine_results(), result])
    assert report["over_limit"] is True and report["total"]["over_limit"] is False
    assert report["human_reference"]["clips"]["overlord-fight"]["over_limit"] is True


# --- find_clips and the whole run, with tmp dirs only


def folder_with_clips(tmp_path, ranges):
    """Two machine clips and the human clip `overlord-dialogue`; `ranges` is its entry in the ranges file."""
    clips, media = tmp_path / "clips", tmp_path / "media"
    for name in ("a", "b"):
        (clips / name).mkdir(parents=True)
        (clips / name / "metadata.json").write_text("{}")
        (clips / name / "ja.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nあ\n", encoding="utf-8")
        (clips / name / "de.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nA\n", encoding="utf-8")
        (media / name).mkdir(parents=True)
        (media / name / "clip.mkv").write_bytes(b"")
    human = clips / "overlord-dialogue"
    human.mkdir()
    (human / "metadata.json").write_text(json.dumps(HUMAN_META), encoding="utf-8")
    (clips / RANGES).write_text(
        json.dumps({"episode": "episode 3", "release": "Release.Name", "clips": {"overlord-dialogue": ranges}}), encoding="utf-8"
    )
    return clips, media, human


SET = {"start": "00:10:00", "end": "00:10:40", "offset": 0.5}
OPEN = {"start": None, "end": None, "offset": None}


def add_files(human, video=True, ja=True, de=True):
    if video:
        (human / "clip.mp4").write_bytes(b"")
    if ja:
        (human / "ja.srt").write_text(JA_SRT, encoding="utf-8")
    if de:
        (human / "de.srt").write_text(DE_SRT, encoding="utf-8")


def test_find_clips_skips_a_clip_with_open_ranges_with_the_reason(tmp_path):
    clips, media, human = folder_with_clips(tmp_path, OPEN)
    add_files(human)  # files are there but the range is not set
    found, skipped = bench.find_clips(clips, media, human_reference=True)
    assert [clip.name for clip in found] == ["a", "b"]
    assert skipped == {
        "overlord-dialogue": "range of overlord-dialogue not set up in benchmarks/clips/overlord-ranges.json: "
        "start, end, offset not set"
    }


def test_find_clips_skips_a_set_clip_without_video_or_subtitle_with_a_clear_reason(tmp_path):
    clips, media, human = folder_with_clips(tmp_path, SET)
    cases = [
        ({"video": False}, "video missing: put the cut video (.mp4, .mkv or .webm) into benchmarks/clips/overlord-dialogue/"),
        ({"ja": False}, "ja.srt missing or empty in benchmarks/clips/overlord-dialogue/ (cut them with pewpew_syncro.benchmarks.subtitle_cut)"),
        ({"de": False}, "de.srt missing or empty in benchmarks/clips/overlord-dialogue/ (cut them with pewpew_syncro.benchmarks.subtitle_cut)"),
        ({"ja": False, "de": False}, "ja.srt and de.srt missing or empty in benchmarks/clips/overlord-dialogue/ (cut them with pewpew_syncro.benchmarks.subtitle_cut)"),
    ]
    for files, reason in cases:
        for old in human.glob("*"):
            if old.name != "metadata.json":
                old.unlink()
        add_files(human, **files)
        found, skipped = bench.find_clips(clips, media, human_reference=True)
        assert [clip.name for clip in found] == ["a", "b"]
        assert skipped == {"overlord-dialogue": reason}


def test_find_clips_reads_a_set_clip_cleaned_and_marked_human(tmp_path):
    clips, media, human = folder_with_clips(tmp_path, SET)
    add_files(human)
    found, skipped = bench.find_clips(clips, media, human_reference=True)
    clip = next(c for c in found if c.name == "overlord-dialogue")
    assert skipped == {}
    assert (clip.human_reference, clip.scene, clip.video) == (True, "dialogue", human / "clip.mp4")
    assert [c.text for c in clip.ja] == ["こんにちは", "さよなら"]  # （笑い） removed
    assert [c.text for c in clip.de] == ["Hallo", "Tschüss"]  # [Musik] removed
    assert not any(c.human_reference for c in found if c.name in ("a", "b"))


def test_the_other_modes_do_not_score_the_human_clip(tmp_path):
    clips, media, human = folder_with_clips(tmp_path, SET)
    add_files(human)
    found, skipped = bench.find_clips(clips, media)
    assert [clip.name for clip in found] == ["a", "b"]
    assert skipped == {"overlord-dialogue": "human-reference clip: scored only by the normal bench run, not in this mode"}


def run_main(tmp_path, monkeypatch, capsys, clips, media):
    monkeypatch.setattr(bench, "CLIPS_DIR", clips)
    monkeypatch.setattr(bench, "default_pipeline", fake_pipeline)
    monkeypatch.setattr(bench, "vram_meter", fake_meter({}))
    monkeypatch.setattr(bench, "collect_system_info", lambda host=None, ollama=True: SYSTEM)
    code = bench.main(["--preset", "fast", "--media", str(media), "--output", str(tmp_path / "out.json")])
    return code, the_block(capsys.readouterr().out)


def test_a_set_human_clip_runs_end_to_end_and_is_reported_apart(tmp_path, monkeypatch, capsys):
    clips, media, human = folder_with_clips(tmp_path, SET)
    add_files(human)
    code, block = run_main(tmp_path, monkeypatch, capsys, clips, media)
    report = compact_json(block)
    assert code == 0
    assert set(report["clips"]) == {"a", "b"}
    section = report["human_reference"]["clips"]["overlord-dialogue"]
    assert (section["scene"], section["cer"], section["chrf"]) == ("dialogue", 0.1111, 100.0)  # cleaned references
    assert (report["human_reference"]["total"]["cer"], report["human_reference"]["total"]["chrf"]) == (0.1111, 100.0)
    assert bench.HUMAN_HEADING in block and "skipped overlord" not in block


def stable(report):
    """What a run decides, without its measured seconds."""
    def clean(value):
        if isinstance(value, dict):
            return {k: clean(v) for k, v in value.items() if k not in ("seconds", "realtime", "steps", "timestamp", "translate_timing")}
        return value

    return clean({key: report[key] for key in ("clips", "total", "over_limit", "offload", "failed")})


def test_without_the_clips_set_up_the_run_is_clean_skips_them_with_the_reason_and_leaves_the_rest_unchanged(
    tmp_path, monkeypatch, capsys
):
    base, with_ranges = tmp_path / "base", tmp_path / "with"
    base.mkdir()
    with_ranges.mkdir()
    clips, media, _human = folder_with_clips(with_ranges, OPEN)  # ranges null, no files
    plain_clips, plain_media, plain_human = folder_with_clips(base, OPEN)
    shutil.rmtree(plain_human)
    (plain_clips / RANGES).unlink()

    code, block = run_main(with_ranges, monkeypatch, capsys, clips, media)
    plain_code, plain_block = run_main(base, monkeypatch, capsys, plain_clips, plain_media)

    assert code == plain_code == 0
    report, plain = compact_json(block), compact_json(plain_block)
    assert "human_reference" not in report
    assert stable(report) == stable(plain)
    assert report["skipped"] == {
        "overlord-dialogue": "range of overlord-dialogue not set up in benchmarks/clips/overlord-ranges.json: "
        "start, end, offset not set"
    }
    assert plain["skipped"] == {}
    assert "skipped overlord-dialogue: range of overlord-dialogue not set up" in block
    assert bench.HUMAN_HEADING not in block
    # the printed tables of the existing clips are the same (the lines with measured seconds aside)
    table = lambda text: [line.split()[:3] for line in text.splitlines() if line.startswith(("a ", "b ", "TOTAL "))]
    assert table(block) == table(plain_block)


def test_a_set_clip_with_a_missing_video_is_skipped_in_the_run_without_a_crash(tmp_path, monkeypatch, capsys):
    clips, media, human = folder_with_clips(tmp_path, SET)
    add_files(human, video=False)
    code, block = run_main(tmp_path, monkeypatch, capsys, clips, media)
    report = compact_json(block)
    assert code == 0 and "CRASH" not in block
    assert report["skipped"] == {
        "overlord-dialogue": "video missing: put the cut video (.mp4, .mkv or .webm) into benchmarks/clips/overlord-dialogue/"
    }
    assert "human_reference" not in report


def test_the_committed_overlord_clips_run_through_the_bench_as_skipped(tmp_path, monkeypatch, capsys):
    """The state of an environment without ranges: the real definitions, a ranges file of its own with every value null."""
    clips, media, _human = folder_with_clips(tmp_path, OPEN)
    names = []
    for source in (ROOT / "benchmarks" / "clips").glob("overlord-*/metadata.json"):
        names.append(source.parent.name)
        (clips / source.parent.name).mkdir(exist_ok=True)
        shutil.copy(source, clips / source.parent.name / "metadata.json")
    # Not the committed ranges file: it holds the founder's real ranges and changes with every measurement.
    open_ranges = {"episode": None, "release": None, "clips": {name: dict(OPEN) for name in names}}
    (clips / RANGES).write_text(json.dumps(open_ranges), encoding="utf-8")
    code, block = run_main(tmp_path, monkeypatch, capsys, clips, media)
    report = compact_json(block)
    assert code == 0
    assert set(report["clips"]) == {"a", "b"}
    assert sorted(report["skipped"]) == ["overlord-dialogue", "overlord-fight", "overlord-music", "overlord-quiet"]
    assert all("not set up in benchmarks/clips/overlord-ranges.json" in why for why in report["skipped"].values())
