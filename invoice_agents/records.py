"""The company's own records: orders, vendors and expense policy."""

import json
from dataclasses import dataclass
from pathlib import Path

from .samples import SAMPLES


@dataclass
class Records:
    orders: dict
    vendors: dict
    policy: dict


def load_records(folder=SAMPLES):
    def load(name):
        return json.loads((Path(folder) / f"{name}.json").read_text(encoding="utf-8"))

    return Records(load("orders"), load("vendors"), load("policy"))
