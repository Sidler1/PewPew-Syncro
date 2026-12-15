"""The opt-in separation model `bandit-v2-multi`: the option, the worker argument, the stems, the weights and their fetch.

No real weights and no network: a fake separator, a fake `msst`, `torch` and `librosa`, and a fake download.
"""

import hashlib
import io
import sys
import types
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pytest
import soundfile as sf
from test_separation import (
    RATE,
    WORKER_TRACK_SECONDS,
    WRITES_STEMS,
    FakeSeparator,
    calls_of,
    make_config,
    noise,
    write_fake_python,
)

from pewpew_syncro import fetch, separation, separation_worker
from pewpew_syncro.benchmarks import bench, separation_bench
from pewpew_syncro.cli import build_parser, config_from_args
from pewpew_syncro.config import DEFAULT_SEPARATION_MODEL, SEPARATION_MODELS, Config
from pewpew_syncro.pipeline import Pipeline
from pewpew_syncro.separation import (
    V2_CHECKPOINT,
    V2_CONFIG,
    V2_MODEL,
    V2_MODEL_ONLY,
    SeparateVoice,
    SeparationError,
)
from pewpew_syncro.steps.base import PipelineContext, SeparationStats
from pewpew_syncro.tools import ToolError

FETCH_V2 = "uv run pewpew-syncro-fetch-models --separation-model bandit-v2-multi --only-separation"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --- the option: CLI, Config, bench ----------------------------------------------------------------------------------


def test_the_models_are_bandit_plus_by_default_and_bandit_v2_multi_on_request():
    assert SEPARATION_MODELS == ("bandit-plus", "bandit-v2-multi")
    assert DEFAULT_SEPARATION_MODEL == "bandit-plus"
    assert Config(input_video=Path("clip.mp4")).separation_model == "bandit-plus"


def test_the_cli_takes_the_default_model_without_the_option_and_passes_the_chosen_one_to_the_config():
    default = config_from_args(build_parser().parse_args(["clip.mp4", "--separate-voice"]))
    chosen = config_from_args(
        build_parser().parse_args(["clip.mp4", "--separate-voice", "--separation-model", "bandit-v2-multi"])
    )

    assert default.separation_model == "bandit-plus"
    assert chosen.separation_model == "bandit-v2-multi"


def test_the_cli_rejects_an_unknown_model(capsys):
    with pytest.raises(SystemExit) as stopped:
        build_parser().parse_args(["clip.mp4", "--separation-model", "demucs"])

    assert stopped.value.code == 2
    assert "bandit-v2-multi" in capsys.readouterr().err


def test_the_config_rejects_an_unknown_model():
    with pytest.raises(ValueError, match="separation_model"):
        Config(input_video=Path("clip.mp4"), separation_model="demucs")


def test_the_web_job_config_keeps_the_default_model():
    # The jobs build their config from a Config without the option (web/jobs.py replaces only separate_voice).
    assert replace(Config(input_video=Path()), separate_voice=True).separation_model == "bandit-plus"


def test_the_bench_defaults_to_bandit_plus():
    assert bench.build_parser().parse_args([]).separation_model == "bandit-plus"


def run_separation_bench(monkeypatch, *args):
    """The Config the bench hands to `--separation`; the run itself is cut off there."""
    seen = []
    monkeypatch.setattr(bench, "_separation_only", lambda parsed, config: seen.append(config) or 0)
    assert bench.main(["--separation", *args]) == 0
    return seen[0]


def test_bench_separation_passes_the_model_to_the_config(monkeypatch):
    assert run_separation_bench(monkeypatch).separation_model == "bandit-plus"
    assert run_separation_bench(monkeypatch, "--separation-model", "bandit-v2-multi").separation_model == "bandit-v2-multi"


class Stop(SystemExit):
    """Ends the episode bench right after the configs are built."""


def test_bench_episode_with_separate_voice_passes_the_model_to_the_config(monkeypatch, tmp_path):
    episode = tmp_path / "episode.mkv"
    episode.touch()
    seen = []

    def preset_run(config):
        seen.append(config)
        raise Stop

    monkeypatch.setattr(bench, "PresetRun", preset_run)

    with pytest.raises(Stop):
        bench.main(["--episode", str(episode), "--separate-voice", "--separation-model", "bandit-v2-multi"])

    assert [(config.separate_voice, config.separation_model) for config in seen] == [(True, "bandit-v2-multi")]


def test_bench_model_without_a_separation_mode_is_an_error(capsys):
    with pytest.raises(SystemExit) as stopped:
        bench.main(["--separation-model", "bandit-v2-multi"])

    assert stopped.value.code == 2
    assert "--separation-model needs --separation" in capsys.readouterr().err


def test_bench_report_names_a_non_default_model_and_leaves_the_default_report_as_it_was():
    config = Config(input_video=Path(), separation_extra="cpu")
    system, now = {}, bench.datetime.now(bench.timezone.utc)

    default = separation_bench.build_separation_report(config, {}, {}, {}, now, system)
    chosen = separation_bench.build_separation_report(replace(config, separation_model="bandit-v2-multi"), {}, {}, {}, now, system)

    assert "separation_model" not in default["settings"]
    assert chosen["settings"]["separation_model"] == "bandit-v2-multi"
    assert "Bandit v2 multi worker" in separation_bench.render_separation_report(chosen)
    assert "BandIt Plus worker" in separation_bench.render_separation_report(default)


# --- the worker receives the model only when it is not the default -------------------------------------------------------


def v2_cache(monkeypatch, tmp_path, files=None):
    """Put (fake) bandit-v2-multi weights, pinned to their fake SHA-256, into a temporary cache; return their folder."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    files = files or {V2_CHECKPOINT: b"v2 checkpoint", V2_CONFIG: b"v2 config"}
    monkeypatch.setattr(separation, "V2_SHA256", {name: sha256(data) for name, data in files.items()})
    folder = tmp_path / "cache" / "pewpew-syncro" / "bandit-v2-multi"
    folder.mkdir(parents=True)
    for name, data in files.items():
        (folder / name).write_bytes(data)
    return folder


@pytest.fixture
def worker_env(monkeypatch, tmp_path):
    monkeypatch.setattr(separation, "ENV_DIR", tmp_path / "env")
    monkeypatch.setattr(separation, "check_ffmpeg", lambda: "/usr/bin/ffmpeg")
    return write_fake_python(tmp_path / "env", WRITES_STEMS)


def test_the_default_model_adds_nothing_to_the_worker_command(worker_env, monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(separation, "ensure_models", lambda: tmp_path / "plus")

    SeparateVoice().run(PipelineContext(make_config(tmp_path, separation_extra="rocm")))

    call = calls_of(worker_env)[0]
    assert "--separation-model" not in call
    assert call[call.index("--model-dir") + 1] == str(tmp_path / "plus")


def test_a_chosen_model_is_named_to_the_worker_with_its_own_weights_folder(worker_env, monkeypatch, tmp_path):
    folder = v2_cache(monkeypatch, tmp_path)

    SeparateVoice().run(PipelineContext(make_config(tmp_path, separation_extra="rocm", separation_model=V2_MODEL)))

    call = calls_of(worker_env)[0]
    assert call[call.index("--separation-model") + 1] == "bandit-v2-multi"
    assert call[call.index("--model-dir") + 1] == str(folder)
    assert (tmp_path / "out" / "clip.ja.voice.wav").is_file() and (tmp_path / "out" / "clip.ja.background.wav").is_file()


def test_the_step_does_not_fetch_the_chosen_model_on_the_fly(worker_env, monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(separation.urllib.request, "urlopen", lambda *a, **k: pytest.fail("a download was started"))

    with pytest.raises(SeparationError, match="pewpew-syncro-fetch-models"):
        SeparateVoice().run(PipelineContext(make_config(tmp_path, separation_model=V2_MODEL)))

    assert not Path(f"{worker_env}.log").exists()  # the worker never started


def worker_args(*extra):
    return [
        "clip.mp4", "--language", "ja", "--ffmpeg", "ffmpeg", "--model-dir", "models",
        "--voice-out", "v.wav", "--background-out", "b.wav", *extra,
    ]


def test_the_worker_parses_the_model_and_defaults_to_the_default(monkeypatch, capsys):
    parsed = []
    monkeypatch.setattr(separation_worker, "separate", lambda args: parsed.append(args) or SeparationStats(wall_seconds=1))

    separation_worker.main(worker_args())
    separation_worker.main(worker_args("--separation-model", "bandit-v2-multi"))

    capsys.readouterr()
    assert [args.separation_model for args in parsed] == ["bandit-plus", "bandit-v2-multi"]


# --- the stem mapping ---------------------------------------------------------------------------------------------------


def stems(**named):
    return {name: np.full((2, 4), value, np.float32) for name, value in named.items()}


def test_bandit_plus_stems_map_speech_to_voice_and_music_plus_effects_to_background():
    joined = separation_worker.join_stems(stems(speech=1.0, music=0.25, effects=0.5), "bandit-plus")

    np.testing.assert_array_equal(joined["voice"], np.full((4, 2), 1.0))
    np.testing.assert_array_equal(joined["background"], np.full((4, 2), 0.75))


def test_bandit_v2_stems_map_speech_to_voice_and_music_plus_sfx_to_background():
    joined = separation_worker.join_stems(stems(speech=1.0, music=0.25, sfx=0.5), "bandit-v2-multi")

    np.testing.assert_array_equal(joined["voice"], np.full((4, 2), 1.0))
    np.testing.assert_array_equal(joined["background"], np.full((4, 2), 0.75))
    assert joined["voice"].dtype == joined["background"].dtype == np.float32


@pytest.mark.parametrize(
    ("model", "returned", "missing"),
    [("bandit-v2-multi", {"speech": 0, "music": 0, "effects": 0}, "sfx"), ("bandit-plus", {"speech": 0, "music": 0, "sfx": 0}, "effects")],
)
def test_a_stem_of_another_model_is_not_accepted_and_the_error_names_what_was_returned(model, returned, missing):
    with pytest.raises(RuntimeError, match=f"no stem \\['{missing}'\\]"):
        separation_worker.join_stems(returned, model)


class V2Separator(FakeSeparator):
    """The model of Bandit v2: speech as the input, music a quarter and sfx a quarter of it, stems named as it names them."""

    def separate(self, audio, sample_rate=None):
        stems = super().separate(audio, sample_rate)
        return {"speech": stems["speech"], "music": stems["music"], "sfx": stems["effects"]}


def test_the_worker_writes_voice_and_background_of_a_v2_run_in_the_same_files_and_format(monkeypatch, tmp_path):
    loads = []
    separator = V2Separator()
    signal = noise(WORKER_TRACK_SECONDS)

    def load(model_dir, cpu, model=None):
        loads.append((model_dir, cpu, model))
        return separator

    def extract(ffmpeg, source, wav, language):
        sf.write(wav, signal, RATE, subtype="PCM_16")
        return 1 / 25

    monkeypatch.setattr(separation_worker, "load_separator", load)
    monkeypatch.setattr(separation_worker, "extract_track", extract)
    out = tmp_path / "out"

    status = separation_worker.main([
        "clip.mp4", "--language", "ja", "--ffmpeg", "ffmpeg", "--model-dir", str(tmp_path),
        "--voice-out", str(out / "clip.ja.voice.wav"), "--background-out", str(out / "clip.ja.background.wav"),
        "--cpu", "--separation-model", "bandit-v2-multi",
    ])

    voice, rate = sf.read(out / "clip.ja.voice.wav", dtype="float32", always_2d=True)
    background, _ = sf.read(out / "clip.ja.background.wav", dtype="float32", always_2d=True)
    info = sf.info(out / "clip.ja.voice.wav")
    assert status == 0
    assert loads == [(tmp_path, True, "bandit-v2-multi")]
    assert rate == RATE and (info.format, info.subtype) == ("WAV", "FLOAT")
    np.testing.assert_allclose(voice, signal, atol=1e-4)  # the speech stem
    np.testing.assert_allclose(background, signal * 0.5, atol=1e-4)  # music plus sfx
    assert sorted(path.name for path in out.iterdir()) == ["clip.ja.background.wav", "clip.ja.voice.wav"]


def test_the_worker_loads_the_default_model_with_the_two_arguments_it_always_used(monkeypatch, tmp_path):
    loads = []

    def load(model_dir, cpu):  # no third parameter: a call that names the model would fail
        loads.append((model_dir, cpu))
        return FakeSeparator()

    monkeypatch.setattr(separation_worker, "load_separator", load)
    monkeypatch.setattr(
        separation_worker, "extract_track", lambda ffmpeg, source, wav, language: (sf.write(wav, noise(1.0), RATE) or 1 / 25)
    )
    out = tmp_path / "out"

    status = separation_worker.main([
        "clip.mp4", "--language", "ja", "--ffmpeg", "ffmpeg", "--model-dir", str(tmp_path),
        "--voice-out", str(out / "v.wav"), "--background-out", str(out / "b.wav"), "--cpu",
    ])

    assert status == 0 and loads == [(tmp_path, True)]


# --- the loader: config, checkpoint, sample rate -----------------------------------------------------------------------


def test_the_training_checkpoint_is_reduced_to_the_weights_of_the_model():
    training = {"state_dict": {"model.stft.window": 1, "model.band.0.weight": 2, "loss_handler.loss.0": 3, "loss_handler.x": 4}}

    assert separation_worker.convert_checkpoint(training) == {"stft.window": 1, "band.0.weight": 2}
    assert separation_worker.convert_checkpoint({"model.a": 1, "other": 2}) == {"a": 1}  # a bare state dict as well


def test_a_checkpoint_without_model_weights_is_a_project_error_with_the_fetch_command():
    with pytest.raises(SeparationError, match="pewpew-syncro-fetch-models --separation-model bandit-v2-multi") as error:
        separation_worker.convert_checkpoint({"state_dict": {"loss_handler.x": 1}})

    assert isinstance(error.value, ToolError)


class FakeTorch:
    """`torch` with a load that must be told `weights_only=True` and a save that writes a marker file."""

    def __init__(self, checkpoint):
        self.checkpoint, self.loaded, self.saved = checkpoint, [], []

    def load(self, path, map_location=None, weights_only=False):
        assert weights_only is True  # no pickled code runs
        self.loaded.append(Path(path).name)
        return self.checkpoint

    def save(self, weights, path):
        self.saved.append(weights)
        Path(path).write_bytes(b"model only")


def test_the_model_only_checkpoint_is_made_once_next_to_the_download_and_appears_atomically(monkeypatch, tmp_path):
    torch = FakeTorch({"state_dict": {"model.a": 1, "loss_handler.b": 2}})
    monkeypatch.setitem(sys.modules, "torch", torch)

    first = separation_worker.model_only_checkpoint(tmp_path)
    second = separation_worker.model_only_checkpoint(tmp_path)

    assert first == second == tmp_path / V2_MODEL_ONLY
    assert first.read_bytes() == b"model only"
    assert torch.loaded == [V2_CHECKPOINT] and torch.saved == [{"a": 1}]  # converted once, not on the second call
    assert sorted(path.name for path in tmp_path.iterdir()) == [V2_MODEL_ONLY]  # no .part left


def test_a_failing_conversion_leaves_no_half_written_file(monkeypatch, tmp_path):
    class Full(FakeTorch):
        def save(self, weights, path):
            Path(path).write_bytes(b"half")
            raise OSError("disk full")

    monkeypatch.setitem(sys.modules, "torch", Full({"model.a": 1}))

    with pytest.raises(OSError, match="disk full"):
        separation_worker.model_only_checkpoint(tmp_path)

    assert list(tmp_path.iterdir()) == []


def fake_msst(monkeypatch, created):
    class Separator:
        def __init__(self, **kwargs):
            created.append(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            return None

        def separate(self, audio, sample_rate=None):
            return {"speech": audio, "music": audio, "sfx": audio}

    monkeypatch.setitem(sys.modules, "msst", types.SimpleNamespace(Separator=Separator))


def test_the_v2_loader_gives_msst_the_v2_config_the_model_only_checkpoint_and_its_model_type(monkeypatch, tmp_path):
    created = []
    fake_msst(monkeypatch, created)
    monkeypatch.setitem(sys.modules, "torch", FakeTorch({"model.a": 1}))

    separation_worker.load_separator(tmp_path, True, "bandit-v2-multi")
    separation_worker.load_separator(tmp_path, False, "bandit-v2-multi")

    assert created == [
        {"config_path": tmp_path / V2_CONFIG, "checkpoint_path": tmp_path / V2_MODEL_ONLY, "model_type": "bandit_v2", "force_cpu": True},
        {"config_path": tmp_path / V2_CONFIG, "checkpoint_path": tmp_path / V2_MODEL_ONLY, "model_type": "bandit_v2", "device_ids": 0},
    ]


def test_the_default_loader_still_gives_msst_the_bandit_plus_files(monkeypatch, tmp_path):
    created = []
    fake_msst(monkeypatch, created)

    separation_worker.load_separator(tmp_path, True)

    assert created == [{
        "config_path": tmp_path / separation.CONFIG, "checkpoint_path": tmp_path / separation.CHECKPOINT,
        "model_type": "bandit", "force_cpu": True,
    }]


def test_v2_stems_come_back_at_the_rate_of_the_input(monkeypatch):
    calls = []

    def resample(stem, orig_sr, target_sr, axis):
        calls.append((stem.shape, orig_sr, target_sr, axis))
        return stem[:, :2]

    monkeypatch.setitem(sys.modules, "librosa", types.SimpleNamespace(resample=resample))
    created = []
    fake_msst(monkeypatch, created)
    monkeypatch.setitem(sys.modules, "torch", FakeTorch({"model.a": 1}))
    tmp = Path(".")
    monkeypatch.setattr(separation_worker, "model_only_checkpoint", lambda folder: folder / V2_MODEL_ONLY)

    with separation_worker.load_separator(tmp, True, "bandit-v2-multi") as separator:
        out = separator.separate(np.zeros((2, 8), np.float32), sample_rate=44100)

    assert sorted(out) == ["music", "sfx", "speech"]
    assert all(value.shape == (2, 2) for value in out.values())
    assert calls == [((2, 8), 48000, 44100, -1)] * 3  # from the 48 kHz of the model to the input's 44.1 kHz


# --- the weights: fetch, checksum, check ----------------------------------------------------------------------------------


def test_the_pinned_sources_are_zenodo_and_the_msst_repository_and_the_checksums_are_the_recorded_ones():
    assert {urlparse(url).hostname for url in separation.V2_URLS.values()} == {"zenodo.org", "raw.githubusercontent.com"}
    assert separation.V2_URLS[V2_CHECKPOINT] == "https://zenodo.org/api/records/12701995/files/checkpoint-multi.ckpt/content"
    assert separation.V2_URLS[V2_CONFIG].endswith(
        "/Music-Source-Separation-Training/4918d9810e4b4238b98c00046c3f3f9169e0d246/configs/config_dnr_bandit_v2_mus64.yaml"
    )
    assert separation.V2_SHA256 == {
        "checkpoint-multi.ckpt": "abcfccf65446752a057f4a302c941479a54b7560ebf8d7bca039d2ea98e64cfc",
        "config_dnr_bandit_v2_mus64.yaml": "b7062645d3fcd996b2f6da6119775100faf3c5c91f7d048fe8f6d1a1f1453232",
    }


@pytest.fixture
def v2_downloads(monkeypatch, tmp_path):
    """Serve fixed bytes for the two v2 URLs instead of Zenodo and GitHub."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    files = {V2_CHECKPOINT: b"v2 checkpoint bytes", V2_CONFIG: b"v2 config bytes"}
    monkeypatch.setattr(separation, "V2_SHA256", {name: sha256(data) for name, data in files.items()})
    by_url = {separation.V2_URLS[name]: data for name, data in files.items()}
    requested = []

    def urlopen(url, timeout):
        requested.append(url)
        return io.BytesIO(by_url[url])

    monkeypatch.setattr(separation.urllib.request, "urlopen", urlopen)
    return files, requested


def test_the_fetch_downloads_the_v2_files_into_a_folder_next_to_bandit_plus_and_nothing_else(v2_downloads, tmp_path):
    files, requested = v2_downloads

    folder = separation.ensure_models(V2_MODEL)
    separation.ensure_models(V2_MODEL)

    assert folder == tmp_path / "cache" / "pewpew-syncro" / "bandit-v2-multi"
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == files
    assert requested == [separation.V2_URLS[V2_CHECKPOINT], separation.V2_URLS[V2_CONFIG]]  # the second call needed none
    assert not (tmp_path / "cache" / "pewpew-syncro" / "bandit-plus").exists()  # BandIt Plus is not fetched with it


def test_a_checksum_mismatch_of_the_v2_download_keeps_no_file_and_names_the_file_and_both_checksums(
    v2_downloads, monkeypatch, tmp_path
):
    monkeypatch.setattr(separation, "V2_SHA256", {**separation.V2_SHA256, V2_CHECKPOINT: sha256(b"something else")})

    with pytest.raises(SeparationError) as error:
        separation.ensure_models(V2_MODEL)

    message = str(error.value)
    assert isinstance(error.value, ToolError)
    assert V2_CHECKPOINT in message and "SHA-256" in message and sha256(b"v2 checkpoint bytes") in message
    assert sha256(b"something else") in message and "not kept" in message
    assert list((tmp_path / "cache" / "pewpew-syncro" / "bandit-v2-multi").iterdir()) == []


def test_a_failed_v2_download_names_the_hosts_to_reach(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))

    def unreachable(url, timeout):
        raise separation.urllib.error.URLError("no route")

    monkeypatch.setattr(separation.urllib.request, "urlopen", unreachable)

    with pytest.raises(SeparationError, match="zenodo.org and raw.githubusercontent.com must be reachable"):
        separation.ensure_models(V2_MODEL)


def test_a_failed_default_download_still_names_the_github_hosts(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))

    def unreachable(url, timeout):
        raise separation.urllib.error.URLError("no route")

    monkeypatch.setattr(separation.urllib.request, "urlopen", unreachable)

    with pytest.raises(SeparationError, match=r"github.com and release-assets.githubusercontent.com must be reachable"):
        separation.ensure_models()


@pytest.fixture
def separation_installed(monkeypatch, tmp_path):
    """A separation environment with msst."""
    monkeypatch.setattr(separation, "ENV_DIR", tmp_path / "env")
    write_fake_python(tmp_path / "env", "exit 0\n")


def test_the_check_reports_missing_v2_weights_with_the_fetch_command_and_downloads_nothing(
    separation_installed, monkeypatch, tmp_path
):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(separation.urllib.request, "urlopen", lambda *a, **k: pytest.fail("a download was started"))

    with pytest.raises(SeparationError) as error:
        separation.check_separation(make_config(tmp_path, separation_model=V2_MODEL))

    message = str(error.value)
    assert isinstance(error.value, ToolError)
    assert f"`{FETCH_V2}`" in message
    assert V2_CHECKPOINT in message and V2_CONFIG in message
    assert "zenodo.org" in message and "raw.githubusercontent.com" in message


def test_the_check_reports_a_corrupt_v2_checkpoint_as_missing(separation_installed, monkeypatch, tmp_path):
    folder = v2_cache(monkeypatch, tmp_path)
    (folder / V2_CHECKPOINT).write_bytes(b"truncated")

    with pytest.raises(SeparationError) as error:
        separation.check_separation(make_config(tmp_path, separation_model=V2_MODEL))

    message = str(error.value)
    assert V2_CHECKPOINT in message and V2_CONFIG not in message and FETCH_V2 in message


def test_the_check_passes_with_the_v2_weights_in_place(separation_installed, monkeypatch, tmp_path):
    v2_cache(monkeypatch, tmp_path)

    separation.check_separation(make_config(tmp_path, separation_model=V2_MODEL))


def test_the_check_of_the_chosen_model_still_asks_for_the_environment_first(monkeypatch, tmp_path):
    monkeypatch.setattr(separation, "ENV_DIR", tmp_path / "no-env")

    with pytest.raises(SeparationError, match="uv sync --extra separation-rocm"):
        separation.check_separation(make_config(tmp_path, separation_extra="rocm", separation_model=V2_MODEL))


def test_the_default_check_still_fetches_the_bandit_plus_files_itself(separation_installed, monkeypatch, tmp_path):
    fetched = []
    monkeypatch.setattr(separation, "ensure_models", lambda: fetched.append("plus"))

    separation.check_separation(make_config(tmp_path))

    assert fetched == ["plus"]


def test_the_pipeline_checks_the_chosen_model_before_the_asr_model():
    from pewpew_syncro.pipeline import default_pipeline

    config = Config(input_video=Path("clip.mp4"), separate_voice=True, separation_model=V2_MODEL)
    names = [getattr(check, "func", check).__name__ for check in default_pipeline(config).checks]

    assert names.index("check_separation") < names.index("check_asr_model")
    assert isinstance(default_pipeline(config), Pipeline)


def separation_step(pipeline):
    return next(step for step in pipeline.steps if step.name == "separate_voice")


def test_the_web_pipeline_runs_bandit_v2_with_one_chunk_per_forward_pass(worker_env, monkeypatch, tmp_path):
    from pewpew_syncro.web.jobs import web_pipeline

    v2_cache(monkeypatch, tmp_path)
    config = make_config(tmp_path, separation_extra="rocm", separation_model=V2_MODEL, separate_voice=True)

    separation_step(web_pipeline(config)).run(PipelineContext(config))

    call = calls_of(worker_env)[0]
    assert call[call.index("--inference-batch-size") + 1] == "1"
    assert call[call.index("--separation-model") + 1] == "bandit-v2-multi"


def test_the_web_pipeline_gives_the_bandit_plus_worker_the_arguments_it_always_had(worker_env, monkeypatch, tmp_path):
    from pewpew_syncro.web.jobs import web_pipeline

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(separation, "ensure_models", lambda: tmp_path / "plus")
    config = make_config(tmp_path, separation_extra="rocm", separate_voice=True)

    separation_step(web_pipeline(config)).run(PipelineContext(config))

    call = calls_of(worker_env)[0]
    assert "--inference-batch-size" not in call and "--separation-model" not in call


def test_the_default_pipeline_adds_no_batch_size_for_either_model(worker_env, monkeypatch, tmp_path):
    from pewpew_syncro.pipeline import default_pipeline

    v2_cache(monkeypatch, tmp_path)
    config = make_config(tmp_path, separation_extra="rocm", separation_model=V2_MODEL, separate_voice=True)

    separation_step(default_pipeline(config)).run(PipelineContext(config))  # as the CLI builds it

    assert "--inference-batch-size" not in calls_of(worker_env)[0]


# --- the fetch command ------------------------------------------------------------------------------------------------------


def test_the_fetch_command_fetches_only_the_separation_files_with_only_separation(v2_downloads, monkeypatch, capsys, tmp_path):
    files, requested = v2_downloads
    monkeypatch.setattr(fetch, "available_backends", lambda: pytest.fail("Whisper models were looked at"))
    monkeypatch.setattr(fetch, "_pull", lambda model: pytest.fail("Ollama was used"))

    status = fetch.main(["--separation-model", "bandit-v2-multi", "--only-separation"])

    out = capsys.readouterr().out
    assert status == 0
    assert "[1/1] Separation model bandit-v2-multi (from zenodo.org and raw.githubusercontent.com)" in out
    assert {path.name: path.read_bytes() for path in (tmp_path / "cache" / "pewpew-syncro" / "bandit-v2-multi").iterdir()} == files
    assert len(requested) == 2


def test_the_fetch_command_reports_a_bad_checksum_and_exits_non_zero(v2_downloads, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(separation, "V2_SHA256", {**separation.V2_SHA256, V2_CONFIG: sha256(b"something else")})

    status = fetch.main(["--separation-model", "bandit-v2-multi", "--only-separation"])

    out = capsys.readouterr().out
    assert status == 1
    assert "FAILED: Separation model bandit-v2-multi" in out and "SHA-256" in out
    assert not (tmp_path / "cache" / "pewpew-syncro" / "bandit-v2-multi" / V2_CONFIG).exists()


def test_only_separation_needs_a_model(capsys):
    with pytest.raises(SystemExit) as stopped:
        fetch.main(["--only-separation"])

    assert stopped.value.code == 2
    assert "--only-separation needs --separation-model" in capsys.readouterr().err


def test_the_fetch_command_adds_the_separation_model_to_the_others_and_adds_nothing_without_the_option(
    v2_downloads, monkeypatch, capsys
):
    monkeypatch.setattr(fetch, "available_backends", lambda: ["transformers"])
    downloaded = []
    monkeypatch.setattr(fetch, "_download", lambda backend, repo: downloaded.append(repo))
    monkeypatch.setattr(fetch, "_pull", lambda model: downloaded.append(model))

    assert fetch.main([]) == 0
    without = list(downloaded)
    capsys.readouterr()
    downloaded.clear()
    assert fetch.main(["--separation-model", "bandit-v2-multi"]) == 0

    assert downloaded == without  # the Whisper and Ollama models are the same
    assert "[5/5] Separation model bandit-v2-multi" in capsys.readouterr().out
    assert len(v2_downloads[1]) == 2  # fetched once, with the option only
