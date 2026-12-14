"""The worker's opt-in --inference-batch-size: the value is checked, reaches the model's config copy and nothing else changes.

A fake `msst` records the config it is given; no model, no GPU.
"""

import sys
import types
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from pewpew_syncro import separation, separation_worker
from pewpew_syncro.separation import V2_CONFIG, V2_MODEL_ONLY, SeparationError

V2_NAME = separation.V2_MODEL

# The shape of the pinned configs: the training section has a batch size of its own, which must stay as it is.
CONFIG_TEXT = """cls: Bandit

training:
  batch_size: 4
  lr: 9.0e-05

inference:
  batch_size: 8 # chunks per forward pass
  dim_t: 256
  num_overlap: 4
"""


def fake_msst(monkeypatch, created):
    """A `msst.Separator` that keeps its arguments and the text of the config it was given when it was built."""

    class Separator:
        def __init__(self, **kwargs):
            created.append({**kwargs, "config_text": Path(kwargs["config_path"]).read_text(encoding="utf-8")})

        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            return None

    monkeypatch.setitem(sys.modules, "msst", types.SimpleNamespace(Separator=Separator))


def test_only_the_inference_batch_size_changes_and_the_rest_of_the_text_stays():
    lowered = separation_worker.config_with_batch_size(CONFIG_TEXT, 2)

    assert lowered == CONFIG_TEXT.replace("batch_size: 8", "batch_size: 2")
    assert "training:\n  batch_size: 4\n" in lowered


def test_a_config_without_an_inference_batch_size_is_refused_with_what_to_do():
    for text in ("training:\n  batch_size: 4\n", "inference:\n  num_overlap: 4\n", ""):
        with pytest.raises(SeparationError, match=r"(?s)no `inference.batch_size`.*fetch the weights again"):
            separation_worker.config_with_batch_size(text, 2)


@pytest.mark.parametrize("model", [separation.V2_MODEL, separation.DEFAULT_SEPARATION_MODEL])
def test_the_model_reads_a_lowered_copy_of_its_config_and_the_file_on_disk_is_not_edited(monkeypatch, tmp_path, model):
    created = []
    fake_msst(monkeypatch, created)
    monkeypatch.setattr(separation_worker, "model_only_checkpoint", lambda folder: folder / V2_MODEL_ONLY)
    name = V2_CONFIG if model == separation.V2_MODEL else separation.CONFIG
    (tmp_path / name).write_text(CONFIG_TEXT, encoding="utf-8")

    separation_worker.load_separator(tmp_path, True, model, 2)

    [call] = created
    assert call["config_text"] == CONFIG_TEXT.replace("batch_size: 8", "batch_size: 2")
    assert call["config_path"] != tmp_path / name and Path(call["config_path"]).name == name
    assert not Path(call["config_path"]).exists()  # the copy is gone after the load
    assert (tmp_path / name).read_text(encoding="utf-8") == CONFIG_TEXT  # the pinned file is untouched
    assert call["model_type"] == ("bandit_v2" if model == separation.V2_MODEL else "bandit")
    assert call["checkpoint_path"] == (
        tmp_path / V2_MODEL_ONLY if model == separation.V2_MODEL else tmp_path / separation.CHECKPOINT
    )


def test_without_a_batch_size_msst_gets_the_pinned_config_file_itself(monkeypatch, tmp_path):
    created = []
    fake_msst(monkeypatch, created)
    (tmp_path / separation.CONFIG).write_text(CONFIG_TEXT, encoding="utf-8")

    separation_worker.load_separator(tmp_path, True)

    assert created[0]["config_path"] == tmp_path / separation.CONFIG
    assert created[0]["config_text"] == CONFIG_TEXT


def run_main(monkeypatch, tmp_path, *extra):
    loads = []

    def load(*args):
        loads.append(args)
        raise SeparationError("stop here")  # the load is what is checked; main reports it and returns 1

    monkeypatch.setattr(separation_worker, "load_separator", load)
    monkeypatch.setattr(
        separation_worker, "extract_track", lambda ffmpeg, source, wav, language: (sf.write(wav, np.zeros((800, 2)), 8000) or 1 / 25)
    )
    out = tmp_path / "out"
    status = separation_worker.main([
        "clip.mp4", "--language", "ja", "--ffmpeg", "ffmpeg", "--model-dir", str(tmp_path),
        "--voice-out", str(out / "v.wav"), "--background-out", str(out / "b.wav"), "--cpu", *extra,
    ])
    return status, loads


def test_the_option_reaches_the_loader_for_both_models(monkeypatch, tmp_path):
    _, loads = run_main(monkeypatch, tmp_path, "--inference-batch-size", "2")
    _, v2_loads = run_main(monkeypatch, tmp_path, "--separation-model", V2_NAME, "--inference-batch-size", "3")

    assert loads == [(tmp_path, True, "bandit-plus", 2)]
    assert v2_loads == [(tmp_path, True, "bandit-v2-multi", 3)]


def test_unset_the_loader_is_called_exactly_as_before(monkeypatch, tmp_path):
    _, loads = run_main(monkeypatch, tmp_path)
    _, v2_loads = run_main(monkeypatch, tmp_path, "--separation-model", V2_NAME)

    assert loads == [(tmp_path, True)]  # no batch size, not even a model name
    assert v2_loads == [(tmp_path, True, "bandit-v2-multi")]


@pytest.mark.parametrize("value", ["0", "-1", "1.5", "abc", ""])
def test_a_batch_size_that_is_not_a_positive_whole_number_is_refused_before_any_work(monkeypatch, tmp_path, capsys, value):
    with pytest.raises(SystemExit) as stopped:
        run_main(monkeypatch, tmp_path, "--inference-batch-size", value)

    assert stopped.value.code == 2
    assert "--inference-batch-size" in capsys.readouterr().err
    assert not (tmp_path / "out" / "v.wav").exists()


def test_the_refusal_says_what_a_batch_size_must_be(monkeypatch, tmp_path, capsys):
    with pytest.raises(SystemExit):
        run_main(monkeypatch, tmp_path, "--inference-batch-size", "0")

    assert "a whole number of at least 1" in capsys.readouterr().err
