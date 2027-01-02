"""Random JSON values built from fuzzer input."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import atheris

_SCALARS = (None, True, False, 0, -1, 10**400, 0.5, float("nan"), "", "x", "1")
_MAX_ITEMS = 3


def json_value(data: atheris.FuzzedDataProvider, depth: int = 2) -> Any:
    """Return an arbitrary JSON value."""
    kind = data.ConsumeIntInRange(0, 4 if depth else 2)
    if kind == 0:
        return data.PickValueInList(list(_SCALARS))
    if kind == 1:
        return data.ConsumeUnicode(12)
    if kind == 2:  # noqa: PLR2004
        return data.ConsumeInt(8)
    size = data.ConsumeIntInRange(0, _MAX_ITEMS)
    if kind == 3:  # noqa: PLR2004
        return [json_value(data, depth - 1) for _ in range(size)]
    return {data.ConsumeUnicode(6): json_value(data, depth - 1) for _ in range(size)}


def mutate(data: atheris.FuzzedDataProvider, sample: Any) -> Any:
    """Copy a valid sample, swapping or dropping some of its parts.

    Random bytes almost never form a valid document; starting from one reaches
    the code behind the first checks.
    """
    if data.ConsumeIntInRange(0, 9) == 1:
        return json_value(data)
    if isinstance(sample, dict):
        return {
            key: mutate(data, value)
            for key, value in sample.items()
            if data.ConsumeIntInRange(0, 9) != 1
        }
    if isinstance(sample, list):
        return [
            mutate(data, item)
            for item in sample
            for _ in range(data.PickValueInList([1, 1, 1, 0, 2]))
        ]
    return sample
