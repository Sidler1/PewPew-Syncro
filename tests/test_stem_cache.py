"""The stem cache of `stem_window`: what is part of the key, which entries are not used, the off switch and the timing paths.

The separation worker and ffmpeg are faked at the process boundary (`subprocess.run` and `extract_track` of `stem_window`);
the cache, the hashing and the scoring are the real ones. A window of 2 s at constant levels has simple spec values: the
mix at 0.5 and a stem at 0.25 is -6.0206 dB (20 log10 of 1/2), at 0.125 it is -12.0412 dB, at 0.05 it is -20 dB; the fake
Silero judge hears speech (1 s of the 2 s cue) in any signal with a peak of 0.2 or more, so the share is 0.5 or 0.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile

from pewpew_syncro.benchmarks import separation_metrics, stem_cache, stem_window

REPO = Path(__file__).parent.parent
RATE = 8000
STATS = {"wall_seconds": 12.5, "extract_seconds": 1.0, "model_seconds": 10.0, "mix_seconds": 1.5, "peak_rss_gib": 3.0}


class Env:
    """A fake clip and worker: `calls` lists the worker's commands; `amps` and `level` are what the stems and the mix hold."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.tmp, self.calls = tmp_path, []
        self.level, self.rate, self.model, self.batch, self.clip_name = 0.5, RATE, "bandit-plus", None, "clip"
        self.amps = {"speech": 0.25, "music": 0.05, "effects": 0.5}
        self.models = tmp_path / "models"
        self.models.mkdir()
        (self.models / "model.chpt").write_bytes(b"weights one")
        (self.models / "config.yaml").write_bytes(b"config one")
        self.cache = stem_cache.StemCache(tmp_path / "cache")
        monkeypatch.setattr(stem_window, "extract_track", self.extract)
        monkeypatch.setattr(stem_window.subprocess, "run", self.worker)
        monkeypatch.setattr(
            separation_metrics, "silero_speech_spans",
            lambda signal, rate: [(0.0, 1.0)] if float(np.max(np.abs(signal))) >= 0.2 else [],
        )

    def extract(self, ffmpeg: str, source: Path, wav: Path, language: str) -> float:
        soundfile.write(str(wav), np.full((4 * self.rate, 2), self.level, dtype=np.float32), self.rate, subtype="PCM_16")
        return 1 / 24

    def worker(self, command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        self.calls.append(command)
        window = Path(command[3])
        frames, rate = soundfile.info(str(window)).frames, soundfile.info(str(window)).samplerate
        stems = Path(command[command.index("--stems-dir") + 1])
        stems.mkdir(parents=True, exist_ok=True)
        targets = {
            "speech": Path(command[command.index("--voice-out") + 1]), "music": stems / "music.wav", "effects": stems / "effects.wav",
        }
        for name, target in targets.items():
            soundfile.write(str(target), np.full((frames, 2), self.amps[name], dtype=np.float32), rate, subtype="FLOAT")
        return subprocess.CompletedProcess(command, 0, "loading\n" + json.dumps(STATS) + "\n", "")

    def weights(self) -> dict[str, str]:
        return stem_cache.file_digests(self.models, ["model.chpt", "config.yaml"])

    def run(self, cache: stem_cache.StemCache | None | str = "default") -> dict:
        clip = SimpleNamespace(name=self.clip_name, video=Path("clip.mkv"), ja=[SimpleNamespace(start=0.0, end=2.0)])
        cache = self.cache if cache == "default" else cache
        return stem_window.run_clip(
            clip, 2.0, self.tmp / "out", Path("py"), self.models, "ffmpeg", self.model, self.batch, cache, self.weights()
        )

    def entry_files(self) -> dict[str, bytes]:
        return {str(p.relative_to(self.cache.root)): p.read_bytes() for p in sorted(self.cache.root.rglob("*")) if p.is_file()}

    def entry_folders(self) -> list[Path]:
        return [p for p in self.cache.root.iterdir() if not p.name.startswith(stem_cache.PARTIAL_PREFIX)]


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Env:
    return Env(tmp_path, monkeypatch)


def scored(row: dict) -> dict:
    """The part of a row that is the score of the stems, without where they came from."""
    return {key: value for key, value in row.items() if key not in ("stems_from", "cache", "worker", "timing")}


def speech(row: dict) -> tuple[float, float]:
    values = row["stems"]["speech"]
    return values["rms_in_cues_db"], values["silero_share"]


def test_the_same_window_model_weights_and_configuration_separate_once_and_score_the_same(env):
    first = env.run()
    second = env.run()

    assert len(env.calls) == 1
    assert (first["stems_from"], first["cache"]) == ("separated", "stored in the cache")
    assert (second["stems_from"], second["cache"]) == ("cache", "hit")
    assert scored(first) == scored(second)
    assert speech(first)[0] == pytest.approx(-6.0206, abs=1e-3) and speech(first)[1] == pytest.approx(0.5)
    assert first["stems"]["music"]["rms_in_cues_db"] == pytest.approx(-20.0, abs=1e-3)
    assert first["stems"]["effects"]["rms_in_cues_db"] == pytest.approx(0.0, abs=1e-3)
    assert first["stems"]["music"]["silero_share"] == 0.0


def mutate_model(env, monkeypatch):
    env.model = "bandit-v2-multi"


def mutate_weights(env, monkeypatch):
    (env.models / "model.chpt").write_bytes(b"weights two")  # same file name, other content


def mutate_config_file(env, monkeypatch):
    (env.models / "config.yaml").write_bytes(b"config two")


def mutate_batch_size(env, monkeypatch):
    env.batch = 1


def mutate_part_length(env, monkeypatch):
    monkeypatch.setattr(stem_window, "PART_SECONDS", stem_window.PART_SECONDS + 1)


def mutate_overlap(env, monkeypatch):
    monkeypatch.setattr(stem_window, "OVERLAP_SECONDS", stem_window.OVERLAP_SECONDS + 1)


def mutate_sample_rate(env, monkeypatch):
    env.rate = 16000


def mutate_clip(env, monkeypatch):
    env.clip_name = "other-clip"


def mutate_audio(env, monkeypatch):
    env.level = 0.25  # same clip, same range, other samples


# What the new stems are (speech 0.125) against a mix at the level, and the judge's share for them.
CHANGES = [
    (mutate_model, -12.0412, 0.0), (mutate_weights, -12.0412, 0.0), (mutate_config_file, -12.0412, 0.0),
    (mutate_batch_size, -12.0412, 0.0), (mutate_part_length, -12.0412, 0.0), (mutate_overlap, -12.0412, 0.0),
    (mutate_sample_rate, -12.0412, 0.0), (mutate_clip, -12.0412, 0.0), (mutate_audio, -6.0206, 0.0),
]


@pytest.mark.parametrize(("mutation", "db", "share"), CHANGES, ids=[change[0].__name__ for change in CHANGES])
def test_a_changed_key_part_separates_again_and_returns_the_new_stems_never_the_old(env, monkeypatch, mutation, db, share):
    env.run()
    env.amps["speech"] = 0.125
    mutation(env, monkeypatch)

    changed = env.run()

    assert len(env.calls) == 2
    assert changed["stems_from"] == "separated"
    assert speech(changed)[0] == pytest.approx(db, abs=1e-3) and speech(changed)[1] == pytest.approx(share)
    again = env.run()  # the same changed key now hits, with the new stems
    assert len(env.calls) == 2 and again["stems_from"] == "cache" and scored(again) == scored(changed)


def test_the_old_key_still_gets_its_own_stems_after_a_change(env):
    first = env.run()
    env.batch = 1
    env.amps["speech"] = 0.125
    env.run()
    env.batch = None

    back = env.run()

    assert len(env.calls) == 2 and back["stems_from"] == "cache"
    assert speech(back)[0] == pytest.approx(-6.0206, abs=1e-3) and scored(back) == scored(first)


def truncate_stem(entry: Path):
    stem = entry / "music.wav"
    stem.write_bytes(stem.read_bytes()[:100])


def remove_stem(entry: Path):
    (entry / "effects.wav").unlink()


def same_size_other_bytes(entry: Path):
    stem = entry / "speech.wav"
    data = bytearray(stem.read_bytes())
    data[-1] ^= 0xFF
    stem.write_bytes(bytes(data))


def remove_manifest(entry: Path):
    (entry / stem_cache.MANIFEST).unlink()


def break_manifest(entry: Path):
    (entry / stem_cache.MANIFEST).write_text('{"format": 1, "key": ', encoding="utf-8")


def incomplete_manifest(entry: Path):
    manifest = json.loads((entry / stem_cache.MANIFEST).read_text(encoding="utf-8"))
    del manifest["files"]["music"]
    (entry / stem_cache.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")


def manifest_without_files(entry: Path):
    manifest = json.loads((entry / stem_cache.MANIFEST).read_text(encoding="utf-8"))
    del manifest["files"]
    (entry / stem_cache.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")


def manifest_of_another_key(entry: Path):
    manifest = json.loads((entry / stem_cache.MANIFEST).read_text(encoding="utf-8"))
    manifest["key"]["model"] = "bandit-v2-multi"
    (entry / stem_cache.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")


def manifest_of_another_format(entry: Path):
    manifest = json.loads((entry / stem_cache.MANIFEST).read_text(encoding="utf-8"))
    manifest["format"] = stem_cache.FORMAT_VERSION + 1
    (entry / stem_cache.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")


def manifest_with_a_path(entry: Path):
    manifest = json.loads((entry / stem_cache.MANIFEST).read_text(encoding="utf-8"))
    manifest["files"]["speech"]["file"] = "../speech.wav"
    (entry / stem_cache.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")


DAMAGE = [
    truncate_stem, remove_stem, same_size_other_bytes, remove_manifest, break_manifest, incomplete_manifest,
    manifest_without_files, manifest_of_another_key, manifest_of_another_format, manifest_with_a_path,
]


@pytest.mark.parametrize("damage", DAMAGE, ids=[damage.__name__ for damage in DAMAGE])
def test_a_damaged_entry_is_not_used_but_separated_again_and_replaced(env, damage):
    env.run()
    [entry] = env.entry_folders()
    damage(entry)
    env.amps["speech"] = 0.125

    redone = env.run()

    assert len(env.calls) == 2
    assert redone["stems_from"] == "separated" and redone["cache"] == "stored in the cache"
    assert speech(redone)[0] == pytest.approx(-12.0412, abs=1e-3)  # the new stems, not the damaged entry's
    hit = env.run()
    assert len(env.calls) == 2 and hit["stems_from"] == "cache" and scored(hit) == scored(redone)


def test_a_leftover_temp_folder_of_an_interrupted_store_is_not_used(env):
    env.run()
    [entry] = env.entry_folders()
    entry.rename(entry.with_name(stem_cache.PARTIAL_PREFIX + "killed"))  # complete files, but never renamed into place
    env.amps["speech"] = 0.125

    redone = env.run()

    assert len(env.calls) == 2 and redone["stems_from"] == "separated"
    assert speech(redone)[0] == pytest.approx(-12.0412, abs=1e-3)


def test_a_store_that_fails_halfway_leaves_nothing_behind(tmp_path):
    source = tmp_path / "speech.wav"
    source.write_bytes(b"speech")
    cache = stem_cache.StemCache(tmp_path / "cache")
    key = base_key()

    with pytest.raises(OSError):
        cache.store(key, {"speech": source, "music": tmp_path / "missing.wav"})

    assert list((tmp_path / "cache").iterdir()) == []
    assert cache.lookup(key, {"speech": tmp_path / "s.wav", "music": tmp_path / "m.wav"}) is False


def test_a_cache_that_cannot_be_written_does_not_fail_the_check(env, monkeypatch):
    def refuse(key, sources):
        raise OSError("disk full")

    monkeypatch.setattr(env.cache, "store", refuse)

    row = env.run()

    assert row["stems_from"] == "separated" and row["cache"] == "not stored in the cache: disk full"
    assert speech(row)[0] == pytest.approx(-6.0206, abs=1e-3)


def test_with_the_cache_off_every_run_separates_and_the_cache_is_neither_read_nor_written(env):
    env.run()  # an entry that would be a hit
    before = env.entry_files()
    env.amps["speech"] = 0.125

    first, second = env.run(cache=None), env.run(cache=None)

    assert len(env.calls) == 3
    assert [first["stems_from"], first["cache"]] == ["separated", "off"]
    assert second["stems_from"] == "separated"
    assert speech(first)[0] == pytest.approx(-12.0412, abs=1e-3)  # the entry's -6.02 stems were not read
    assert env.entry_files() == before


def test_with_the_cache_off_no_cache_folder_is_created(env):
    env.run(cache=None)

    assert not env.cache.root.exists()


def test_a_hit_has_no_separation_time_runtime_or_memory_figure_and_says_so(env):
    miss, hit = env.run(), env.run()

    assert miss["worker"]["wall_seconds"] == 12.5 and miss["worker"]["peak_rss_gib"] == 3.0 and "timing" not in miss
    assert hit["worker"] is None and hit["timing"] == "from cache, not measured"
    assert not {"wall_seconds", "model_seconds", "extract_seconds", "mix_seconds", "peak_rss_gib"} & set(json.dumps(hit))
    text = stem_window.render({"clip": hit})
    assert "stems of clip: from the cache (from cache, not measured: no separation time, no memory figure)" in text
    assert "12.5" not in text and "3.0 GiB" not in text
    assert "stems of clip: separated (stored in the cache)" in stem_window.render({"clip": miss})
    assert "stems of clip: separated (off)" in stem_window.render({"clip": env.run(cache=None)})


def test_a_hit_does_not_leave_the_log_of_an_earlier_run_as_if_it_were_its_own(env):
    env.run()
    log = env.tmp / "out" / "clip" / "worker.log"
    assert log.is_file()

    env.run()

    assert not log.exists()


def base_key(**changes):
    values = {
        "clip": "clip", "start": 44.2, "end": 74.2, "audio": "a" * 64, "model": "bandit-plus",
        "weights": {"model.chpt": "b" * 64, "config.yaml": "c" * 64}, "part_seconds": 300.0, "overlap_seconds": 5.0,
        "batch_size": None, "device": "cpu", "sample_rate": 44100, "channels": 2,
    }
    return stem_cache.make_key(**{**values, **changes})


KEY_CHANGES = {
    "clip": {"clip": "other"}, "start": {"start": 44.3}, "end": {"end": 74.3}, "audio": {"audio": "d" * 64},
    "model": {"model": "bandit-v2-multi"}, "weights file content": {"weights": {"model.chpt": "e" * 64, "config.yaml": "c" * 64}},
    "config file content": {"weights": {"model.chpt": "b" * 64, "config.yaml": "e" * 64}},
    "weights file name": {"weights": {"other.chpt": "b" * 64, "config.yaml": "c" * 64}},
    "part length": {"part_seconds": 45.0}, "overlap": {"overlap_seconds": 4.0}, "batch size": {"batch_size": 1},
    "device": {"device": "cuda"}, "sample rate": {"sample_rate": 48000}, "channels": {"channels": 1},
}


@pytest.mark.parametrize("change", KEY_CHANGES.values(), ids=list(KEY_CHANGES))
def test_an_entry_is_found_only_under_exactly_its_key(tmp_path, change):
    cache = stem_cache.StemCache(tmp_path / "cache")
    sources = {}
    for name in stem_window.STEMS:
        sources[name] = tmp_path / f"{name}.wav"
        sources[name].write_bytes(name.encode() * 10)
    cache.store(base_key(), sources)
    targets = {name: tmp_path / "got" / f"{name}.wav" for name in stem_window.STEMS}

    assert cache.lookup(base_key(**change), targets) is False
    assert not (tmp_path / "got").exists() or not list((tmp_path / "got").iterdir())
    assert cache.lookup(base_key(), targets) is True
    assert {name: path.read_bytes() for name, path in targets.items()} == {
        "speech": b"speech" * 10, "music": b"music" * 10, "effects": b"effects" * 10,
    }


def test_a_changed_format_version_is_another_key(tmp_path, monkeypatch):
    old = base_key()
    monkeypatch.setattr(stem_cache, "FORMAT_VERSION", stem_cache.FORMAT_VERSION + 1)

    assert stem_cache.key_digest(base_key()) != stem_cache.key_digest(old)
    assert base_key()["format"] == old["format"] + 1


def test_the_manifest_holds_the_key_parts_in_clear_text_and_each_stem_with_its_size_and_checksum(tmp_path):
    cache = stem_cache.StemCache(tmp_path / "cache")
    speech_bytes = b"abc"
    (tmp_path / "speech.wav").write_bytes(speech_bytes)
    key = base_key()

    cache.store(key, {"speech": tmp_path / "speech.wav"})

    manifest = json.loads((cache.entry(key) / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["format"] == 1
    assert manifest["key"]["clip"] == "clip" and manifest["key"]["model"] == "bandit-plus"
    assert (manifest["key"]["window_start_s"], manifest["key"]["window_end_s"]) == (44.2, 74.2)
    assert manifest["key"]["part_seconds"] == 300.0 and manifest["key"]["device"] == "cpu"
    assert manifest["files"]["speech"] == {
        "file": "speech.wav", "size": 3, "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
    }  # SHA-256 of "abc"


def test_a_file_hash_is_the_sha256_of_its_content_not_of_its_name_or_time(tmp_path):
    (tmp_path / "a.bin").write_bytes(b"abc")

    assert stem_cache.file_digests(tmp_path, ["a.bin"]) == {
        "a.bin": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    }
    with pytest.raises(OSError):
        stem_cache.file_digests(tmp_path, ["missing.bin"])


def test_the_audio_hash_changes_with_one_sample_the_rate_and_the_shape():
    samples = np.zeros((100, 2), dtype=np.float32)
    other = samples.copy()
    other[99, 1] = 1e-6

    base = stem_cache.audio_sha256(samples, 44100)

    assert stem_cache.audio_sha256(samples.copy(), 44100) == base
    assert len({base, stem_cache.audio_sha256(other, 44100), stem_cache.audio_sha256(samples, 48000),
                stem_cache.audio_sha256(samples.reshape(200, 1), 44100)}) == 4


def test_the_cache_folder_is_the_option_then_the_environment_then_the_default_and_none_when_off():
    environ = {stem_cache.ENV_VAR: "from-env"}

    assert stem_cache.cache_root(False, Path("from-option"), environ) == Path("from-option")
    assert stem_cache.cache_root(False, None, environ) == Path("from-env")
    assert stem_cache.cache_root(False, None, {}) == Path("benchmarks/results/stem-cache")
    assert stem_cache.cache_root(False, None, {stem_cache.ENV_VAR: ""}) == Path("benchmarks/results/stem-cache")
    assert stem_cache.cache_root(True, Path("from-option"), environ) is None


def test_the_option_and_the_off_switch_exclude_each_other(capsys):
    with pytest.raises(SystemExit) as stopped:
        stem_window.main(["--out", "o", "--stem-cache", "c", "--no-stem-cache"])

    assert stopped.value.code == 2 and "--no-stem-cache" in capsys.readouterr().err


def command_lines(path: Path) -> list[str]:
    """The non-comment lines of a shell script with its continued lines joined."""
    joined = path.read_text(encoding="utf-8").replace("\\\n", " ")
    return [line for line in joined.splitlines() if not line.lstrip().startswith("#")]


def test_every_script_command_that_runs_stem_window_switches_the_cache_off():
    runs = [
        (script.name, line)
        for script in sorted((REPO / "scripts").glob("*.sh"))
        for line in command_lines(script)
        if "benchmarks.stem_window" in line
    ]

    assert [name for name, _ in runs] == ["separation-mini.sh"]  # the only script that runs it: a timed run
    assert all("--no-stem-cache" in line and "--stem-cache" not in line.replace("--no-stem-cache", "") for _, line in runs)


def test_no_timing_path_can_reach_the_cache_because_only_stem_window_imports_it():
    users = sorted(
        path.relative_to(REPO).as_posix()
        for path in (REPO / "src").rglob("*.py")
        if "stem_cache" in path.read_text(encoding="utf-8") and path.name != "stem_cache.py"
    )

    assert users == ["src/pewpew_syncro/benchmarks/stem_window.py"]
    for script in (REPO / "scripts").glob("*.sh"):  # no script names the cache except to switch it off
        text = "\n".join(command_lines(script)).replace("--no-stem-cache", "")
        assert "stem_cache" not in text and "stem-cache" not in text, script.name
