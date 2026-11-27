from dataclasses import replace
import pytest
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app

@pytest.fixture
def cfg(tmp_path):
    return replace(Settings.from_env(),db_path=tmp_path/'test.sqlite3',provider='extractive',semantic=False,openai_key='',gemini_key='')
@pytest.fixture
def client(cfg):
    return TestClient(create_app(cfg),base_url='http://127.0.0.1:8000')
