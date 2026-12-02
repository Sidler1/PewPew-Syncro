import subprocess
import sys
import urllib.error

from pewpew_syncro import tools
from pewpew_syncro.benchmarks import sysinfo

KEYS = {
    "commit", "date", "gpu", "vram_total", "torch", "torch_hip", "torch_cuda", "rocm",
    "env", "cpu_model", "cpu_cores", "ram_total", "os", "ollama",
}  # fmt: skip


def break_everything(monkeypatch):
    def fail(*args, **kwargs):
        raise FileNotFoundError("missing")

    monkeypatch.setitem(sys.modules, "torch", None)  # import torch raises ImportError
    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(sysinfo, "_cpuinfo", fail)
    monkeypatch.setattr(sysinfo, "ROCM_VERSION_FILE", sysinfo.Path("/nonexistent/version"))
    monkeypatch.setattr(sysinfo, "_ram_total", fail)
    monkeypatch.setattr(sysinfo.platform, "system", fail)
    monkeypatch.setattr(tools, "_get_json", lambda url: fail())


def test_all_keys_are_present_as_strings():
    info = sysinfo.collect_system_info()
    assert set(info) == KEYS
    assert all(isinstance(v, str) and v for v in info.values())


def test_failing_probes_yield_unknown_without_raising(monkeypatch):
    break_everything(monkeypatch)
    info = sysinfo.collect_system_info()
    assert set(info) == KEYS
    for key in ("commit", "gpu", "vram_total", "torch", "torch_hip", "torch_cuda", "rocm",
                "cpu_model", "ram_total", "os", "ollama"):  # fmt: skip
        assert info[key] == "unknown", key


def test_env_lists_only_the_variables_that_are_set(monkeypatch):
    for name in sysinfo.ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HSA_OVERRIDE_GFX_VERSION", "11.0.0")
    monkeypatch.setenv("OLLAMA_NUM_PARALLEL", "2")
    env = sysinfo.collect_system_info()["env"]
    assert "HSA_OVERRIDE_GFX_VERSION=11.0.0" in env
    assert "OLLAMA_NUM_PARALLEL=2" in env
    assert "CUDA_VISIBLE_DEVICES" not in env


def test_commit_is_marked_dirty(monkeypatch):
    answers = {"rev-parse": "abc1234", "status": " M file.py"}
    monkeypatch.setattr(sysinfo, "_run", lambda cmd, cwd=None: answers[cmd[1]])
    assert sysinfo.collect_system_info()["commit"] == "abc1234-dirty"
    answers["status"] = ""
    assert sysinfo.collect_system_info()["commit"] == "abc1234"


def test_ollama_version_comes_from_the_server(monkeypatch):
    monkeypatch.setattr(tools, "_get_json", lambda url: {"version": "0.40.19"})
    assert sysinfo.collect_system_info("localhost:11434")["ollama"] == "0.40.19"

    def refuse(url):
        raise urllib.error.URLError("refused")

    monkeypatch.setattr(tools, "_get_json", refuse)
    assert sysinfo.collect_system_info("localhost:11434")["ollama"] == "unknown"
