"""pytest fixtures for the ancient tree management system."""
from __future__ import annotations

import atexit
import os
import sys
import tempfile

import pytest

# Set temp DB path before any app imports
fd, _tmp_path = tempfile.mkstemp(suffix=".sqlite3")
os.close(fd)
os.environ["WORKBENCH_DB"] = _tmp_path

atexit.register(lambda: os.path.exists(_tmp_path) and os.unlink(_tmp_path))


@pytest.fixture
def client():
    """Create a fresh TestClient. Each test gets a fresh DB."""
    for mod in list(sys.modules):
        if mod.startswith("app"):
            del sys.modules[mod]

    from app.main import app
    from fastapi.testclient import TestClient

    return TestClient(app)