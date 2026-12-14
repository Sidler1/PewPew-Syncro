import re
from collections import Counter
from importlib import resources


def _page():
    return resources.files("pewpew_syncro.web").joinpath("index.html").read_text(encoding="utf-8")


def _looked_up_ids(script):
    ids = set(re.findall(r"\$\(\"([\w-]+)\"\)", script))
    ids |= set(re.findall(r"\b(?:say|act)\(\"([\w-]+)\"", script))
    for group in re.findall(r"for \(const id of \[([^\]]*)\]\)", script):
        ids |= set(re.findall(r"\"([\w-]+)\"", group))
    kinds = re.search(r"const KINDS = \{(.*?)\n\};", script, re.S).group(1)
    for kind in re.findall(r"^  (\w+): \{", kinds, re.M):
        ids |= {kind, f"{kind}-msg"}
    for kind in re.findall(r"manualRange\(\"(\w+)\"\)", script):
        ids |= {f"{kind}-start", f"{kind}-end"}
    return ids


def test_every_id_the_page_script_looks_up_exists_once_in_the_markup():
    page = _page()
    script = re.search(r"<script>(.*)</script>", page, re.S).group(1)
    present = Counter(re.findall(r'\bid="([\w-]+)"', page.replace(script, "")))
    looked_up = _looked_up_ids(script)
    assert len(looked_up) > 30  # the extraction still finds the lookups
    assert sorted(looked_up - set(present)) == []
    assert sorted(i for i, n in present.items() if n > 1) == []


def test_the_separate_voice_checkbox_is_off_by_default_and_sent_with_the_upload():
    page = _page()
    box = re.search(r'<input[^>]*id="separate-voice"[^>]*>', page).group(0)
    assert 'type="checkbox"' in box and "checked" not in box
    assert 'separate_voice: String($("separate-voice").checked)' in page


def test_the_page_shows_the_stems_and_the_figures_of_the_separation_of_a_done_job():
    script = re.search(r"<script>(.*)</script>", _page(), re.S).group(1)
    for field in ("job.voice_path", "job.background_path", "job.separation.summary", "job.separate_voice"):
        assert field in script


def test_the_page_shows_the_voice_warning_of_a_done_job_only_when_the_job_carries_it():
    script = re.search(r"<script>(.*)</script>", _page(), re.DOTALL).group(1)
    done_card = re.search(r'if \(job\.status === "done"\) \{(.*?)\n  \}', script, re.DOTALL).group(1)
    assert (
        'if (job.separation && job.separation.voice_warning) '
        'card.append(element("div", "warnbox", job.separation.voice_warning))'
    ) in done_card
    assert ".warnbox {" in _page()


def test_the_page_shows_the_separation_error_of_a_done_job_as_text_instead_of_the_stems():
    script = re.search(r"<script>(.*)</script>", _page(), re.DOTALL).group(1)
    card = re.search(r"if \(job\.separation_error\)(.*?)\n  \}", script, re.DOTALL).group(1)
    assert 'element("div", "errbox", `Voice separation failed: ${job.separation_error}`)' in card
    assert "else if (job.separate_voice) card.append(separationInfo(job))" in card
    assert "innerHTML" not in script
