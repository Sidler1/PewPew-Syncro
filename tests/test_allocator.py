import os

import pytest

from pewpew_syncro.allocator import set_allocator_default


@pytest.mark.parametrize("name", ["PYTORCH_ALLOC_CONF", "PYTORCH_CUDA_ALLOC_CONF", "PYTORCH_HIP_ALLOC_CONF"])
def test_a_user_value_is_kept_and_nothing_is_added(monkeypatch, name):
    environ = {name: "max_split_size_mb:128"}
    monkeypatch.setattr(os, "environ", environ)
    set_allocator_default()
    assert environ == {name: "max_split_size_mb:128"}


def test_expandable_segments_is_the_default_when_unset(monkeypatch):
    environ = {}
    monkeypatch.setattr(os, "environ", environ)
    set_allocator_default()
    assert environ == {
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        "PYTORCH_HIP_ALLOC_CONF": "expandable_segments:True",
    }
