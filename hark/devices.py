"""Which OpenVINO device runs each pass."""

from __future__ import annotations

# Live passes repeat for as long as you speak, so they belong on the NPU when
# there is one. The final pass skips it: on one test clip the NPU made 21%
# word errors against the GPU's 9%.
LIVE = ("NPU", "GPU", "CPU")
FINAL = ("GPU", "CPU")


def available() -> list[str]:
    import openvino

    return openvino.Core().available_devices


def choose(requested: str, preference: tuple[str, ...], present: list[str]) -> str:
    """`requested` as given, or for "auto" the first preferred device present.

    OpenVINO numbers devices when there are several ("GPU.0", "GPU.1").
    """
    if requested != "auto":
        return requested
    kinds = {name.split(".")[0] for name in present}
    return next(kind for kind in preference if kind in kinds)
