"""Fuzz the custom functions YAML typed in the agent options."""

from __future__ import annotations

import json
import sys

import atheris
from values import mutate

with atheris.instrument_imports(include=["custom_components.blade", "yaml"]):
    from custom_components.blade.functions import FunctionsError, parse_functions

SAMPLE = [
    {
        "spec": {
            "name": "act",
            "description": "Act",
            "parameters": {"type": "object", "properties": {}},
        },
        "function": {"type": "native", "name": "execute_service"},
    },
    {
        "spec": {"name": "run"},
        "function": {"type": "script", "sequence": [{"delay": 1}]},
    },
    {
        "spec": {"name": "say"},
        "function": {"type": "template", "value_template": "{{ 1 }}"},
    },
]


def fuzz(raw: bytes) -> None:
    """Only FunctionsError may come out, as the options form shows it."""
    data = atheris.FuzzedDataProvider(raw)
    if data.ConsumeBool():
        text = json.dumps(mutate(data, SAMPLE))
    else:
        text = data.ConsumeUnicode(data.remaining_bytes())
    try:
        specs = parse_functions(text)
    except FunctionsError:
        return
    assert all(spec.name and isinstance(spec.parameters, dict) for spec in specs)


if __name__ == "__main__":
    atheris.Setup(sys.argv, fuzz)
    atheris.Fuzz()
