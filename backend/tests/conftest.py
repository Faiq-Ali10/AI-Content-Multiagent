from __future__ import annotations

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
