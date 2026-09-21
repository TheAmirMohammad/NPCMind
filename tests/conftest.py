import pytest
from fastapi.testclient import TestClient

from npcmind.api import create_app
from npcmind.config import Settings
from npcmind.engine import Engine


@pytest.fixture
def engine() -> Engine:
    return Engine(Settings(db_path=":memory:"))


@pytest.fixture
def client(engine: Engine) -> TestClient:
    return TestClient(create_app(Settings(db_path=":memory:", rate_burst=5), engine))
