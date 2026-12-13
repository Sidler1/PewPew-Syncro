import hashlib
import io
import json
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
import pytest

from pewpew_syncro.benchmarks import built_clip, fetch

ROOT = Path(__file__).resolve().parent.parent
BUILT = [path for path in sorted((ROOT / "benchmarks" / "clips").glob("*/metadata.json")) if fetch.is_built(path)]
RATE = 1000  # a low rate keeps the synthetic signals small; the recipe takes the rate from its own section


def recipe(**overrides) -> built_clip.Recipe:
    """Two seconds: speech at 0.5 s, a music bed over the whole clip, one effect at 1.5 s."""
    build = {
        "sample_rate": RATE, "duration_s": 2.0, "edge_fade_s": 0.0,
        "sources": {"talk": {}, "bed": {}, "ding": {}},
        "utterances": [{"id": "u1", "source": "talk", "start": 0.25, "end": 0.75, "at": 0.5, "gain_db": 0.0, "text": "a"}],
        "music": {"source": "bed", "start": 0.0, "fade_in_s": 0.0, "fade_out_s": 0.0, "gain_db": -6.0},
        "effects": [{"id": "e1", "source": "ding", "at": 1.5, "gain_db": 0.0, "fade_out_s": 0.0}],
        "levels": {"speech_to_background_db": None},
    } | overrides
    return built_clip.load_build({"build": build})


def sources() -> dict[str, np.ndarray]:
    return {
        "talk": np.full(RATE, 1000.0),  # mono, one second
        "bed": np.full((3 * RATE, 2), 400.0),  # stereo, longer than the clip
        "ding": np.full(RATE // 2, 100.0),  # mono, ends exactly with the clip
    }


def test_stems_have_the_clip_length_and_two_channels():
    speech, background = built_clip.render(recipe(), sources())
    assert speech.shape == background.shape == (2 * RATE, 2)


def test_speech_is_placed_at_its_time_and_nowhere_else():
    speech, _ = built_clip.render(recipe(), sources())
    nonzero = np.flatnonzero(speech[:, 0])
    assert (nonzero[0], nonzero[-1] + 1) == (500, 1000)  # 0.5 s to 1.0 s: the 0.5 s cut of the source
    assert speech[500, 0] == speech[999, 1] == 1000.0  # mono is copied to both channels, gain 0 dB


def test_levels_are_applied_in_db():
    _, background = built_clip.render(recipe(), sources())
    music = 400.0 * 10 ** (-6 / 20)
    assert background[100, 0] == pytest.approx(music)  # bed only
    assert background[1600, 1] == pytest.approx(music + 100.0)  # bed plus the effect at 0 dB
    speech, _ = built_clip.render(recipe(utterances=[{**recipe().utterances[0], "gain_db": 20.0}]), sources())
    assert speech[600, 0] == pytest.approx(10000.0)


def test_effect_past_the_end_is_cut_to_the_clip():
    effects = [{"id": "e1", "source": "ding", "at": 1.75, "gain_db": 0.0, "fade_out_s": 0.0}]
    _, background = built_clip.render(recipe(effects=effects), sources())
    assert background.shape[0] == 2 * RATE
    assert background[-1, 0] == pytest.approx(400.0 * 10 ** (-6 / 20) + 100.0)


def test_music_fades_in_and_out():
    music = {"source": "bed", "start": 0.0, "fade_in_s": 0.5, "fade_out_s": 0.5, "gain_db": 0.0}
    _, background = built_clip.render(recipe(music=music, effects=[]), sources())
    assert background[0, 0] == 0.0
    assert background[250, 0] == pytest.approx(200.0)
    assert background[1000, 0] == pytest.approx(400.0)
    assert background[-1, 0] < 1.0


def test_range_outside_a_source_is_an_error():
    utterance = {"id": "u1", "source": "talk", "start": 0.5, "end": 1.5, "at": 0.0, "gain_db": 0.0, "text": "a"}
    with pytest.raises(built_clip.BuildError, match="outside the source"):
        built_clip.render(recipe(utterances=[utterance]), sources())


def test_speech_plus_background_is_the_mix_exactly():
    rng = np.random.default_rng(0)  # fixed seed: the test input is the same every run
    speech, background = rng.normal(0, 3000, (2, 5000, 2))
    mix, speech_q, background_q = built_clip.quantize(speech, background)
    assert np.array_equal(speech_q.astype(int) + background_q, mix.astype(int))
    assert np.abs(mix - np.rint(speech + background)).max() == 0
    assert np.abs(speech_q - speech).max() <= 0.5
    assert np.abs(background_q - background).max() <= 1.0


def test_a_mix_above_16_bits_is_an_error():
    loud = np.full((10, 2), 30000.0)
    with pytest.raises(built_clip.BuildError, match="16 bits"):
        built_clip.quantize(loud, loud)


def test_ratio_is_the_energy_ratio_in_db():
    speech, background = np.full((100, 2), 2000.0), np.full((100, 2), 1000.0)
    assert built_clip.ratio_db(speech, background) == pytest.approx(6.0206, abs=1e-3)


def test_build_files_ratio_follows_the_gains():
    speech, background = built_clip.render(recipe(effects=[]), sources())
    expected = 10 * np.log10(np.sum(speech**2) / np.sum(background**2))
    stems, measured = built_clip.build_files(recipe(effects=[]), sources())
    assert measured == pytest.approx(expected)
    assert set(stems) == {"mix", "speech", "background"}
    assert all(array.dtype == np.int16 and array.shape == (2 * RATE, 2) for array in stems.values())


def test_wav_is_16_bit_pcm_and_reproducible():
    samples = np.array([[0, 1], [-2, 32767]], dtype=np.int16)
    data = built_clip.wav_bytes(samples, 44100)
    assert data == built_clip.wav_bytes(samples, 44100)
    with wave.open(io.BytesIO(data)) as handle:
        assert (handle.getnchannels(), handle.getsampwidth(), handle.getframerate(), handle.getnframes()) == (2, 2, 44100, 2)
        assert handle.readframes(2) == samples.astype("<i2").tobytes()


def test_cues_are_the_placement_times():
    two = [
        {"id": "b", "source": "talk", "start": 0.0, "end": 0.5, "at": 1.0, "gain_db": 0.0, "text": "second"},
        {"id": "a", "source": "talk", "start": 0.25, "end": 0.75, "at": 0.25, "gain_db": 0.0, "text": "first"},
    ]
    assert built_clip.cues(recipe(utterances=two)) == [(0.25, 0.75, "first"), (1.0, 1.5, "second")]
    srt = built_clip.render_cues(recipe(utterances=two))
    assert srt.startswith("1\n00:00:00,250 --> 00:00:00,750\nfirst\n\n2\n00:00:01,000 --> 00:00:01,500\nsecond\n")


@pytest.mark.parametrize("path", BUILT, ids=lambda path: path.parent.name)
def test_shipped_built_clip_is_consistent(path):
    meta = json.loads(path.read_text(encoding="utf-8"))
    parsed = built_clip.load_build(meta)
    assert meta["name"] == path.parent.name
    assert meta["references"]["speech"] == "reference-speech.wav"
    assert meta["references"]["background"] == "reference-background.wav"
    assert parsed.rate == 44100 and 55 <= parsed.duration <= 65
    assert (path.parent / "ja.srt").read_text(encoding="utf-8") == built_clip.render_cues(parsed)
    for item in parsed.utterances:
        assert item["at"] + item["end"] - item["start"] <= parsed.duration
    for info in parsed.sources.values():
        assert len(info["sha1"]) == 40 and len(info["sha256"]) == 64
        assert info["licence"] and info["licence_url"] and info["author"] and info["download_url"]
    assert meta["licence"]["attribution"]
    assert parsed.ratio_db is not None
    assert set(meta["build"]["output_sha256"]) == {"mix", "speech", "background"}


def test_a_source_that_is_used_but_not_defined_is_an_error():
    with pytest.raises(built_clip.BuildError, match="not defined"):
        recipe(sources={"talk": {}, "bed": {}})


def test_missing_build_field_is_an_error():
    with pytest.raises(built_clip.BuildError, match="duration_s"):
        built_clip.load_build({"build": {"sample_rate": 44100}})


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is not installed")
def test_build_clip_end_to_end_from_local_sources(tmp_path):
    """Real ffmpeg on generated tones; the sources are local files, so there is no network."""
    sources_dir = tmp_path / "in"
    sources_dir.mkdir()
    files = {"talk": "sine=f=300:d=2", "bed": "sine=f=100:d=4"}
    for name, graph in files.items():
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", graph, "-ar", "44100", str(sources_dir / f"{name}.wav")], check=True)
    info = {}
    for name in files:
        data = (sources_dir / f"{name}.wav").read_bytes()
        info[name] = {
            "download_url": (sources_dir / f"{name}.wav").as_uri(), "size_bytes": len(data), "sha1": hashlib.sha1(data).hexdigest(),
            "sha256": hashlib.sha256(data).hexdigest(), "cache_name": f"src-{name}",
        }
    build = {
        "sample_rate": 44100, "duration_s": 3.0, "edge_fade_s": 0.01, "sources": info,
        "utterances": [{"id": "u1", "source": "talk", "start": 0.0, "end": 1.0, "at": 1.0, "gain_db": -6.0, "text": "a"}],
        "music": {"source": "bed", "start": 0.5, "fade_in_s": 0.1, "fade_out_s": 0.1, "gain_db": -20.0},
        "effects": [], "levels": {"speech_to_background_db": None},
    }
    path = tmp_path / "clips" / "tone" / "metadata.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"name": "tone", "build": build}), encoding="utf-8")

    status = built_clip.build_clip(path, tmp_path / "media", tmp_path / "cache")
    assert status.startswith("built")
    first = {name: (path.parent / name).read_bytes() for name in built_clip.REFERENCE_NAMES.values()}

    def samples(data):
        with wave.open(io.BytesIO(data)) as handle:
            return handle.getframerate(), handle.getnchannels(), np.frombuffer(handle.readframes(handle.getnframes()), "<i2")

    (rate, channels, speech), (_, _, background) = (samples(first[name]) for name in built_clip.REFERENCE_NAMES.values())
    assert (rate, channels, len(speech), len(background)) == (44100, 2, 3 * 44100 * 2, 3 * 44100 * 2)
    start, end = 44100 * 2, 2 * 44100 * 2  # interleaved samples of 1.0 s and 2.0 s: the utterance is placed in between
    assert not speech[:start].any() and speech[start:end].any() and not speech[end:].any()

    # The clip file carries exactly speech + background, and a second run builds nothing and reads no source.
    extracted = tmp_path / "extracted.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(tmp_path / "media" / "tone" / "clip.mkv"), "-vn", "-ac", "2", "-ar", "44100",
                    "-c:a", "pcm_s16le", str(extracted)], check=True)
    mix = samples(extracted.read_bytes())[2]
    assert np.array_equal(speech.astype(int) + background, mix.astype(int))
    for file in (tmp_path / "cache").iterdir():
        file.unlink()
    assert built_clip.build_clip(path, tmp_path / "media", tmp_path / "cache") == "skipped, build exists"

    # Rebuilding from scratch gives the same samples.
    shutil.rmtree(tmp_path / "media")
    built_clip.build_clip(path, tmp_path / "media", tmp_path / "cache")
    assert {name: (path.parent / name).read_bytes() for name in built_clip.REFERENCE_NAMES.values()} == first
