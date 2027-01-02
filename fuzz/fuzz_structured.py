"""Fuzz the structured answers a model gives to an AI task."""

from __future__ import annotations

import json
import sys

import atheris
from values import mutate

with atheris.instrument_imports(
    include=[
        "custom_components.blade",
        "homeassistant.helpers.selector",
        "homeassistant.util.json",
        "probatio",
    ]
):
    import probatio
    from homeassistant.helpers import selector

    from custom_components.blade.ai_task import _parse_structured

from homeassistant.exceptions import HomeAssistantError

STRUCTURE = probatio.Schema(
    {
        probatio.Required("name"): selector.TextSelector(),
        probatio.Optional("count"): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=10)
        ),
        probatio.Optional("open"): selector.BooleanSelector(),
        probatio.Optional("color"): selector.SelectSelector(
            selector.SelectSelectorConfig(options=["red", "blue"], multiple=True)
        ),
    }
)
SAMPLE = {"name": "door", "count": 2, "open": True, "color": ["red"], "extra": 1}


def fuzz(raw: bytes) -> None:
    """Only the error asking the model for a correction may come out."""
    data = atheris.FuzzedDataProvider(raw)
    if data.ConsumeBool():
        text = json.dumps(mutate(data, SAMPLE))
        if data.ConsumeBool():
            blank = " " * data.ConsumeIntInRange(0, 20_000)
            text = f"```json{blank}{text}{data.PickValueInList(['```', '``', ''])}"
    else:
        text = data.ConsumeUnicode(data.remaining_bytes())
    try:
        answer = _parse_structured(text, STRUCTURE)
    except HomeAssistantError:
        return
    assert "name" in answer
    assert "extra" not in answer


if __name__ == "__main__":
    atheris.Setup(sys.argv, fuzz)
    atheris.Fuzz()
