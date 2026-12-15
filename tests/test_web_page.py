import re
from collections import Counter
from importlib import resources

from pewpew_syncro.config import DEFAULT_SEPARATION_MODEL, SEPARATION_MODELS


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
        'card.append(element("div", "errbox", `Warning: ${job.separation.voice_warning}`))'
    ) in done_card


def test_the_page_shows_the_separation_error_of_a_done_job_as_text_instead_of_the_stems():
    script = re.search(r"<script>(.*)</script>", _page(), re.DOTALL).group(1)
    card = re.search(r"if \(job\.separation_error\)(.*?)\n  \}", script, re.DOTALL).group(1)
    assert 'element("div", "errbox", `Voice separation failed: ${job.separation_error}`)' in card
    assert "else if (job.separate_voice) card.append(separationInfo(job))" in card
    assert "innerHTML" not in script


def _script():
    return re.search(r"<script>(.*)</script>", _page(), re.DOTALL).group(1)


def _model_select():
    return re.search(r'<select[^>]*id="separation-model"[^>]*>(.*?)</select>', _page(), re.DOTALL)


def test_the_model_select_offers_exactly_the_models_with_the_default_selected_and_starts_disabled():
    select = _model_select()
    options = re.findall(r'<option value="([\w-]+)"([^>]*)>([^<]*)</option>', select.group(1))
    assert tuple(value for value, _, _ in options) == SEPARATION_MODELS
    assert [label for _, _, label in options] == [
        "BandIt Plus (default)", "Bandit v2 multi (less voice left, experimental)",
    ]
    assert [value for value, attrs, _ in options if "selected" in attrs] == [DEFAULT_SEPARATION_MODEL]
    assert " disabled" in re.search(r"<select[^>]*>", select.group(0)).group(0)


def test_the_model_select_has_a_real_label_around_it():
    label = re.search(r"<label>([^<]*)<select[^>]*id=\"separation-model\"", _page())
    assert label and label.group(1).strip() == "Separation model"


def test_the_model_select_follows_the_checkbox_on_change_load_reset_and_submit():
    script = _script()
    assert '$("separation-model").disabled = !$("separate-voice").checked' in script
    assert '$("separate-voice").addEventListener("change", syncSeparationModel)' in script
    assert '$("upload").addEventListener("reset", () => setTimeout(syncSeparationModel))' in script
    assert 'window.addEventListener("pageshow", syncSeparationModel)' in script
    assert re.search(r"^syncSeparationModel\(\);$", script, re.MULTILINE)  # on load
    assert "syncSeparationModel();" in re.search(r"function finish\(.*?\n\}", script, re.DOTALL).group(0)


def test_the_upload_sends_the_model_only_with_the_tick():
    script = _script()
    assert 'if ($("separate-voice").checked) query.set("separation_model", $("separation-model").value);' in script
    assert script.count('query.set("separation_model"') == 1 and "separation_model:" not in script  # not in the base query


def test_the_job_card_names_the_model_as_text_and_an_old_job_shows_bandit_plus():
    script = _script()
    assert '"bandit-plus": "BandIt Plus", "bandit-v2-multi": "Bandit v2 multi"' in script
    assert 'MODEL_LABELS[name || "bandit-plus"]' in script
    assert "+ voice separation (${modelLabel(job.separation_model)})" in script
    assert "innerHTML" not in script


def test_the_model_row_adds_no_colour_token_class_or_hard_coded_colour():
    page = _page()
    row = re.search(r'<label>Separation model.*?</label>', page, re.DOTALL).group(0)
    assert "class=" not in row and "style=" not in row
    tokens = {"bg", "text", "card", "line", "rail", "mute", "red", "green", "blue", "teal"}  # docs/design/tokens.json
    assert set(re.findall(r"(--[\w-]+):", page)) == {f"--{name}" for name in tokens}
