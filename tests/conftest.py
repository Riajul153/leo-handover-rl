import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from leoho.config import load_config  # noqa: E402


@pytest.fixture(scope="session")
def cfg():
    over = {}
    if os.environ.get("LEOHO_TLE"):
        over["tle_file"] = os.environ["LEOHO_TLE"]
    return load_config(**over)


@pytest.fixture(scope="session")
def dhaka(cfg):
    from leoho.env import site_data
    return site_data(cfg, "Dhaka")
