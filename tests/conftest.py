from __future__ import annotations

import pytest

from inkout import Scrubber


@pytest.fixture(scope="session")
def scrubber() -> Scrubber:
    return Scrubber(regions=("US", "EU", "IN", "UK"))
