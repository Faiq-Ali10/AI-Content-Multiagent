import json
import os
import sys

import pytest

# ---------------------------------------------------------------------------
# Path bootstrap
# ---------------------------------------------------------------------------
BACKEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)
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
    "video_agent",
    "extractor_dataset.json",
)

def load_dataset() -> list[dict]:
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

DATASET = load_dataset()
DATASET_IDS = [entry["id"] for entry in DATASET]


def invoke_video_extractor(entry: dict) -> str:
    from dotenv import load_dotenv
    from agents.video_agent import Pixel_Video_Agent, AgentState
    from models.llm import LLM_Model
    from config import Settings

    dotenv_path = os.path.join(BACKEND_DIR, ".env")
    load_dotenv(dotenv_path)

    strict_llm = LLM_Model(0.2, api_key=Settings.GROQ_API_KEY).get_model()
    agent = Pixel_Video_Agent(strict_llm=strict_llm)

    state: AgentState = {
        "original": entry["original"],
        "previous": entry["previous"],
    }

    result = agent.extract_keyword_node(state)
    return str(result.get("keyword", ""))


# ===========================================================================
# Deterministic Test Suite
# ===========================================================================

@pytest.mark.parametrize("entry", DATASET, ids=DATASET_IDS)
def test_video_extractor(entry):
    actual_output = invoke_video_extractor(entry)

    assert actual_output, (
        f"[{entry['id']}] VideoAgent returned an empty keyword. "
        "Check GROQ_API_KEY and LLM connectivity."
    )

    output_lower = actual_output.lower().strip()
    words = output_lower.split()

    # --- Check 1: Word count is within 2-4 ---
    min_w = entry["min_words"]
    max_w = entry["max_words"]
    assert min_w <= len(words) <= max_w, (
        f"[{entry['id']}] Expected {min_w}-{max_w} words, got {len(words)}: '{actual_output}'"
    )

    # --- Check 2: Must contain at least one of the required keywords ---
    must_contain = entry["must_contain_any"]
    found = any(kw in output_lower for kw in must_contain)
    assert found, (
        f"[{entry['id']}] Output '{actual_output}' must contain at least one of {must_contain}"
    )

    # --- Check 3: Must NOT contain filler words ---
    must_not = entry["must_not_contain"]
    for banned in must_not:
        assert banned not in words, (
            f"[{entry['id']}] Output '{actual_output}' must NOT contain '{banned}'"
        )
