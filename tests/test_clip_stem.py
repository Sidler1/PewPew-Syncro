"""The one-clip voice stem for `cue_events --stems`: layout, sidecar, the model and batch size it asks the step for.

The pipeline's separation step is faked at its boundary: no worker, no weights, no ffmpeg.
"""

import dataclasses
import hashlib
import json
from pathlib import Path
from typing import ClassVar

import pytest

from pewpew_syncro.benchmarks import clip_stem, cue_events
from pewpew_syncro.separation import SeparationError

VIDEO = b"invented clip video"
STEM = b"invented voice stem"


class FakeStep:
    """Stands for SeparateVoice: remembers what it was asked and writes a voice stem where the pipeline would."""

    runs: ClassVar[list] = []
    fail = False

    def __init__(self, worker_args=()):
        self.worker_args = list(worker_args)

    def run(self, context):
        config = context.config
        FakeStep.runs.append((config, self.worker_args))
        if FakeStep.fail:
            raise SeparationError("Voice separation failed with exit code 1")
        config.voice_path.write_bytes(STEM)
        return dataclasses.replace(context, artifacts={"voice": config.voice_path})


@pytest.fixture
def clips(tmp_path, monkeypatch):
    FakeStep.runs, FakeStep.fail = [], False
    monkeypatch.setattr(clip_stem, "SeparateVoice", FakeStep)
    root = tmp_path / "clips"
    (root / "fight").mkdir(parents=True)
    (root / "fight" / "metadata.json").write_text("{}", encoding="utf-8")
    (tmp_path / "media" / "fight").mkdir(parents=True)
    (tmp_path / "media" / "fight" / "clip.mkv").write_bytes(VIDEO)
    monkeypatch.setattr(clip_stem, "CLIPS_DIR", root)
    return tmp_path


def run_main(root: Path, *extra: str) -> int:
    return clip_stem.main([
        "--clip", "fight", "--separation-model", "bandit-v2-multi", "--separation-extra", "cpu",
        "--inference-batch-size", "1", "--media", str(root / "media"), "--out", str(root / "stems"), *extra,
    ])


def test_the_stem_is_written_as_clip_dot_voice_wav_with_the_layout_of_cue_events(clips):
    assert run_main(clips) == 0

    assert (clips / "stems" / f"fight{cue_events.STEM_SUFFIX}").read_bytes() == STEM


def test_the_step_gets_this_one_clip_the_model_the_extra_and_batch_size_1(clips):
    assert run_main(clips) == 0

    ((config, worker_args),) = FakeStep.runs  # one run, one clip
    assert config.input_video == clips / "media" / "fight" / "clip.mkv"
    assert (config.separation_model, config.separation_extra) == ("bandit-v2-multi", "cpu")
    assert worker_args == ["--inference-batch-size", "1"]


def test_the_sidecar_names_the_model_and_the_hashes_of_the_video_and_the_stem(clips):
    run_main(clips)

    record = json.loads((clips / "stems" / "fight.voice.json").read_text(encoding="utf-8"))
    assert record["separation_model"] == "bandit-v2-multi" and record["clip"] == "fight"
    assert record["inference_batch_size"] == 1
    assert record["video_sha256"] == hashlib.sha256(VIDEO).hexdigest()
    assert record["stem_sha256"] == hashlib.sha256(STEM).hexdigest()


def test_a_failed_separation_exits_1_names_the_error_and_leaves_no_sidecar_of_an_earlier_stem(clips, capsys):
    stems = clips / "stems"
    stems.mkdir()
    (stems / "fight.voice.json").write_text("{}", encoding="utf-8")
    FakeStep.fail = True

    assert run_main(clips) == 1

    assert "Error: Voice separation failed with exit code 1" in capsys.readouterr().err
    assert not (stems / "fight.voice.json").exists()  # an old sidecar must not vouch for a stem that is now unproven


def test_a_clip_without_its_video_exits_1_and_runs_no_separation(clips, capsys):
    (clips / "media" / "fight" / "clip.mkv").unlink()

    assert run_main(clips) == 1

    assert "video is missing" in capsys.readouterr().err and FakeStep.runs == []


def test_an_unknown_clip_exits_2(clips, capsys):
    assert clip_stem.main(["--clip", "nope", "--out", str(clips / "stems")]) == 2

    assert "no clip nope" in capsys.readouterr().err and FakeStep.runs == []
