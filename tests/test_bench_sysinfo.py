import subprocess
import sys
import urllib.error

import pytest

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
    assert set(info) - {"modified"} == KEYS  # "modified" depends on the state of the checkout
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


def git(repo, *args):
    options = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *options, *args], cwd=repo, check=True, capture_output=True)


def test_modified_lists_changed_tracked_files_of_a_dirty_tree_only(tmp_path, monkeypatch):
    for name in ("a.py", "old.py"):
        (tmp_path / name).write_text(f"{name}\n")
    git(tmp_path, "init")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "init")
    (tmp_path / "untracked.py").write_text("x\n")
    monkeypatch.setattr(sysinfo, "__file__", str(tmp_path / "sysinfo.py"))  # the checkout that is probed
    clean = sysinfo.collect_system_info(ollama=False)
    assert "modified" not in clean and not clean["commit"].endswith("-dirty")

    (tmp_path / "a.py").write_text("changed\n")  # unstaged: its status code starts with a blank
    git(tmp_path, "mv", "old.py", "new.py")
    dirty = sysinfo.collect_system_info(ollama=False)
    assert dirty["modified"] == "a.py, new.py"
    assert dirty["commit"] == f"{clean['commit']}-dirty"


@pytest.mark.parametrize(("count", "tail"), [(10, "f9.py"), (13, "f9.py, +3 more")])
def test_modified_is_capped_at_ten_paths(monkeypatch, count, tail):
    status = "\n".join(f" M f{i}.py" for i in range(count)).strip()
    monkeypatch.setattr(sysinfo, "_run", lambda cmd, cwd=None: "abc1234" if cmd[1] == "rev-parse" else status)
    modified = sysinfo.collect_system_info(ollama=False)["modified"]
    assert modified == ", ".join([*(f"f{i}.py" for i in range(9)), tail])


def test_ollama_version_comes_from_the_server(monkeypatch):
    monkeypatch.setattr(tools, "_get_json", lambda url: {"version": "0.40.19"})
    assert sysinfo.collect_system_info("localhost:11434")["ollama"] == "0.40.19"

    def refuse(url):
        raise urllib.error.URLError("refused")

    monkeypatch.setattr(tools, "_get_json", refuse)
    assert sysinfo.collect_system_info("localhost:11434")["ollama"] == "unknown"
