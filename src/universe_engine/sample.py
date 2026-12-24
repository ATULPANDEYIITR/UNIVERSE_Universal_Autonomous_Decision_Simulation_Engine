"""Load the bundled reference scenario."""

from __future__ import annotations

import json
from importlib.resources import files

from .models import Scenario


def load_sample_scenario() -> Scenario:
    resource = files("universe_engine").joinpath("data/default_scenario.json")
    return Scenario.from_dict(json.loads(resource.read_text(encoding="utf-8")))
