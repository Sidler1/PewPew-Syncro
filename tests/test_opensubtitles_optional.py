"""OpenSubtitles stays optional: the pipeline and the bench never import it and behave the same with or without its
credentials in the environment."""

import subprocess
import sys

from test_overlord_prepare import env, ranges_file, run  # noqa: F401  (env is a fixture)

# The entry points of the app, the web server and the bench; none may pull in the opensubtitles package.
ENTRY_MODULES = ("pewpew_syncro.cli", "pewpew_syncro.pipeline", "pewpew_syncro.web.server", "pewpew_syncro.benchmarks.bench")
MARKERS = {
    "OPENSUBTITLES_API_KEY": "KEYMARKER-optional",
    "OPENSUBTITLES_USERNAME": "USERMARKER-optional",
    "OPENSUBTITLES_PASSWORD": "PWMARKER-optional",
}


def test_pipeline_and_bench_do_not_import_the_opensubtitles_package():
    code = (
        "import importlib, sys\n"
        f"for name in {ENTRY_MODULES!r}:\n"
        "    importlib.import_module(name)\n"
        "print(sorted(m for m in sys.modules if 'opensubtitles' in m))\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "[]"


def test_an_existing_fake_run_is_the_same_with_the_credentials_set(env, monkeypatch):  # noqa: F811
    for name in MARKERS:
        monkeypatch.delenv(name, raising=False)
    without = (run(env), ranges_file(env))
    for name, value in MARKERS.items():
        monkeypatch.setenv(name, value)
    with_credentials = (run(env), ranges_file(env))
    assert with_credentials == without
    assert without[0]  # the run did produce its report
