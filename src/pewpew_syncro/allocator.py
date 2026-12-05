"""Default for PyTorch's GPU caching allocator; imports no torch."""

from __future__ import annotations

import os

# The CUDA and the ROCm name; the build is unknown before torch is imported, so both are set.
DEFAULT_VARS = ("PYTORCH_CUDA_ALLOC_CONF", "PYTORCH_HIP_ALLOC_CONF")
# Setting any of these (PYTORCH_ALLOC_CONF is the generic name) turns the default off,
# so it can never take precedence over a user's value under another name.
USER_VARS = ("PYTORCH_ALLOC_CONF", *DEFAULT_VARS)


def set_allocator_default() -> None:
    """Enable expandable segments unless the user configured the allocator; call before torch is imported."""
    if any(name in os.environ for name in USER_VARS):
        return
    for name in DEFAULT_VARS:
        os.environ[name] = "expandable_segments:True"
