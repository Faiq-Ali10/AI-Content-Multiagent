from __future__ import annotations

# ---------------------------------------------------------------------------
# Set TESTING flag as early as possible — before any other imports.
# `from __future__` must be the first statement, so os import comes right after.
# main.py reads this flag inside lifespan() to skip Phoenix/OTel init,
# ensuring no tracing side-effects during pytest or DeepEval test runs.
# ---------------------------------------------------------------------------
import os
os.environ["TESTING"] = "true"

from dotenv import load_dotenv
env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
load_dotenv(env_path)
import importlib
import sys
import types
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


class FakeGraph:
    async def astream(self, initial_state):
        yield {"router": {"next": "music_node", "safety_violation": False}}
        yield {
            "music_node": {
                "media_data": None,
                "media_type": "audio",
                "reasoning": "Music generation complete!",
                "last_music_refined": "lofi melody",
                "last_active_agent": "music",
                "messages": [
                    AIMessage(content="Music generation complete!", name="music_node")
                ],
            }
        }


class FakeContentRouter:
    def get_app(self):
        return FakeGraph()


@pytest.fixture(scope="session")
def app_module():
    fake_router_module = types.ModuleType("agents.router_agent")
    fake_router_module.ContentRouter = FakeContentRouter
    sys.modules["agents.router_agent"] = fake_router_module
    sys.modules.pop("main", None)
    sys.modules.pop("routers.generation", None)
    return importlib.import_module("main")


@pytest.fixture()
def client(app_module):
    return TestClient(app_module.app)

import pytest
import time

@pytest.fixture(autouse=True)
def slow_down_tests():
    """
    Automatically runs before and after every single test.
    Forces a 4-second delay after each test to let the Groq Token-Per-Minute limit cool down.
    """
    yield # Let the test run
    time.sleep(4) # Pause for 4 seconds before the next test starts
