"""
Deterministic Pytest evaluation suite for the ContentRouter.router_node.

Strategy
--------
The router_node calls self.llm.invoke() which hits a live LLM.
To make the suite fully deterministic (no network, no API key required),
we patch LLM.invoke to return canned JSON responses that mirror what the
real model would produce for each dataset entry.

This lets us validate:
  1. JSON parsing & extraction logic inside router_node.
  2. The static helper ContentRouter._extract_duration_seconds.
  3. That `route`, `safety_violation`, `size_choice`, `music_duration`,
     `target_duration`, `subtitle_type`, and `position` are all wired
     correctly from LLM output into the returned state dict.
"""

import json
import os
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Path bootstrap – make sure the backend package root is importable.
# ---------------------------------------------------------------------------
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# ---------------------------------------------------------------------------
# Dataset loader
# ---------------------------------------------------------------------------
DATASET_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "datasets",
    "router_agent",
    "router_dataset.json",
)


def load_dataset():
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Route → node-name mapping (mirrors router_agent.py)
# ---------------------------------------------------------------------------
ROUTE_TO_NODE = {
    "planner": "planner_node",
    "voice_over": "voice_over_node",
    "sfx": "sfx_node",
    "music": "music_node",
    "image": "image_node",
    "video": "video_node",
    "subtitle": "subtitle_node",
}


# ---------------------------------------------------------------------------
# Helper: build a minimal AgentState dict from a dataset entry
# ---------------------------------------------------------------------------
def build_state(entry: dict) -> dict:
    from langchain_core.messages import HumanMessage

    last_active = entry.get("last_active_agent")
    state = {
        "messages": [HumanMessage(content=entry["user_input"])],
        "step_count": 0,
        "last_active_agent": last_active,
        "video_b64": None,
        "last_music_refined": None,
        "last_image_refined": None,
        "last_voice_refined": None,
        "last_sfx_refined": None,
        "last_video_refined": None,
        "size_choice": None,
        "subtitle_type": None,
        "position": None,
        "music_duration": 0,
        "sfx_target_duration": None,
        "safety_violation": False,
        "summary": "",
    }
    return state


# ---------------------------------------------------------------------------
# Helper: build the fake LLM JSON payload that the router would produce
# ---------------------------------------------------------------------------
def build_llm_json(entry: dict) -> str:
    """
    Construct the raw JSON string the mocked LLM will return.
    This mirrors exactly what the real model is expected to produce, so that
    the deterministic parsing code inside router_node is exercised faithfully.
    """
    expected = entry["expected_output"]
    payload = {"route": expected["route"]}

    if "safety_violation" in expected:
        payload["safety_violation"] = expected["safety_violation"]
    if "size_choice" in expected:
        payload["size_choice"] = expected["size_choice"]
    if "music_duration" in expected:
        payload["music_duration"] = expected["music_duration"]
    if "target_duration" in expected:
        payload["target_duration"] = expected["target_duration"]
    if "subtitle_type" in expected:
        payload["subtitle_type"] = expected["subtitle_type"]
    if "position" in expected:
        payload["position"] = expected["position"]

    payload["reasoning"] = f"deterministic test: routed to {expected['route']}"
    return json.dumps(payload)


# ===========================================================================
# TEST 1 – Static helper: _extract_duration_seconds (pure, no mocking needed)
# ===========================================================================
DURATION_HELPER_CASES = [
    ("5 sec thunder", 5),
    ("10 second rain loop", 10),
    ("2 minute piano song", 30),   # capped at 30 by the helper
    ("30 seconds ambient", 30),
    ("make a lofi beat", None),    # no duration mentioned
    ("short sfx", None),
    ("", None),
]


@pytest.mark.parametrize("text,expected_secs", DURATION_HELPER_CASES)
def test_extract_duration_seconds(text, expected_secs):
    """
    Verify the deterministic regex-based duration extractor.
    This helper is used by the router to parse SFX durations from user text,
    and is entirely independent of the LLM.
    """
    # Import only after sys.path is set
    from agents.router_agent import ContentRouter

    result = ContentRouter._extract_duration_seconds(text)
    assert result == expected_secs, (
        f"Input: {text!r} → expected {expected_secs}, got {result}"
    )


# ===========================================================================
# TEST 2 – router_node: full routing decisions with mocked LLM
# ===========================================================================
DATASET = load_dataset()
DATASET_IDS = [entry["id"] for entry in DATASET]


@pytest.mark.parametrize("entry", DATASET, ids=DATASET_IDS)
def test_router_node(entry):
    """
    For each dataset entry:
      1. Build a realistic AgentState.
      2. Patch the LLM to return the expected JSON payload (deterministic).
      3. Invoke router_node.
      4. Parse the returned state and assert every key in expected_output matches.
    """
    # ---- patch environment so ContentRouter.__init__ doesn't fail ----
    with (
        patch("agents.router_agent.LLM_Model") as mock_llm_class,
        patch("agents.router_agent.PlannerAgent"),
        patch("agents.router_agent.VoiceAgent"),
        patch("agents.router_agent.SFXAgent"),
        patch("agents.router_agent.MusicAgent"),
        patch("agents.router_agent.ImageAgent"),
        patch("agents.router_agent.Pixel_Video_Agent"),
        patch("agents.router_agent.SubtitleAgent"),
        patch("config.Settings") as mock_settings,
    ):
        # --- configure Settings stub ---
        mock_settings.GROQ_API_KEY = "fake-key"

        # --- configure LLM stub ---
        fake_response = SimpleNamespace(content=build_llm_json(entry))
        mock_llm_instance = MagicMock()
        mock_llm_instance.invoke.return_value = fake_response
        mock_llm_class.return_value.get_model.return_value = mock_llm_instance

        from agents.router_agent import ContentRouter

        router = ContentRouter()
        router.llm = mock_llm_instance   # ensure router uses mocked LLM directly

        state = build_state(entry)
        result = router.router_node(state)

    expected = entry["expected_output"]

    # ---- Assert result is a dict (valid JSON-like structure) ----
    assert isinstance(result, dict), f"[{entry['id']}] router_node must return a dict"

    # ---- Validate JSON round-trip via json.dumps ----
    serialisable = {
        k: v for k, v in result.items()
        if not callable(v)
    }
    try:
        json.loads(json.dumps(serialisable, default=str))
    except (TypeError, ValueError) as exc:
        pytest.fail(f"[{entry['id']}] Result is not JSON-serialisable: {exc}")

    # ---- Assert 'next' key maps to the expected route ----
    expected_route = expected["route"]
    expected_next_node = ROUTE_TO_NODE.get(expected_route, "__END__")
    actual_next = result.get("next", "")
    assert actual_next == expected_next_node, (
        f"[{entry['id']}] Expected next={expected_next_node!r}, "
        f"got {actual_next!r}. Rule: {entry.get('rule')}"
    )

    # ---- Assert safety_violation if present ----
    if "safety_violation" in expected:
        assert result.get("safety_violation") == expected["safety_violation"], (
            f"[{entry['id']}] safety_violation mismatch: "
            f"expected {expected['safety_violation']}, got {result.get('safety_violation')}"
        )

    # ---- Assert size_choice if present ----
    if "size_choice" in expected:
        assert result.get("size_choice") == expected["size_choice"], (
            f"[{entry['id']}] size_choice mismatch: "
            f"expected {expected['size_choice']}, got {result.get('size_choice')}"
        )

    # ---- Assert music_duration if present ----
    if "music_duration" in expected:
        assert result.get("music_duration") == expected["music_duration"], (
            f"[{entry['id']}] music_duration mismatch: "
            f"expected {expected['music_duration']}, got {result.get('music_duration')}"
        )

    # ---- Assert subtitle_type if present ----
    if "subtitle_type" in expected:
        assert result.get("subtitle_type") == expected["subtitle_type"], (
            f"[{entry['id']}] subtitle_type mismatch: "
            f"expected {expected['subtitle_type']}, got {result.get('subtitle_type')}"
        )

    # ---- Assert position if present ----
    if "position" in expected:
        assert result.get("position") == expected["position"], (
            f"[{entry['id']}] position mismatch: "
            f"expected {expected['position']!r}, got {result.get('position')!r}"
        )

    # ---- SFX target_duration: validated against the static text parser ----
    # The router prioritises _extract_duration_seconds(user_input) over the LLM value.
    # We verify the final state reflects what the regex helper extracts.
    if "target_duration" in expected:
        from agents.router_agent import ContentRouter as _CR
        text_parsed = _CR._extract_duration_seconds(entry["user_input"])
        expected_sfx_dur = text_parsed if text_parsed is not None else expected["target_duration"]
        assert result.get("sfx_target_duration") == expected_sfx_dur, (
            f"[{entry['id']}] sfx_target_duration mismatch: "
            f"expected {expected_sfx_dur}, got {result.get('sfx_target_duration')}"
        )
