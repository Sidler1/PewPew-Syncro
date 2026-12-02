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
