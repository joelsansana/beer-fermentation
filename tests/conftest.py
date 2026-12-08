from pathlib import Path
from tempfile import TemporaryDirectory

import pytest


@pytest.fixture
def sandbox():
    scratch = Path(__file__).resolve().parents[1] / ".scratch"
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="test-", dir=scratch) as name:
        yield Path(name)
