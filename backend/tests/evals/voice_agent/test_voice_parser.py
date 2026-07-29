import json
import os
import sys

import pytest
from deepeval import assert_test
from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCase, SingleTurnParams

# ---------------------------------------------------------------------------
# Path bootstrap
# ---------------------------------------------------------------------------
BACKEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from tests.evals.custom_eval_model import GroqEvalModel

# ---------------------------------------------------------------------------
# Dataset loader
# ---------------------------------------------------------------------------
DATASET_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "datasets",
    "voice_agent",
    "parser_dataset.json",
)

def load_dataset() -> list[dict]:
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

DATASET = load_dataset()
DATASET_IDS = [entry["id"] for entry in DATASET]

PASSING_THRESHOLD = 0.8
eval_model = GroqEvalModel()

def build_geval_metric(entry: dict) -> GEval:
    base_criteria = (
        "Evaluate the JSON output produced by the Voice Agent's parser based on the following criteria:\n"
        "1. Does the JSON strictly map the user's intent to valid domain values (e.g. pitch, speed, voice_type)?\n"
        "2. If previous context was provided and the request was a partial edit, does it perfectly maintain the unedited settings/transcript?\n"
    )
        
    full_criteria = base_criteria + f"\nScenario Specific Criteria:\n{entry['expected_criteria']}"

    return GEval(
        name=f"Voice Parser – {entry['id']}",
        criteria=full_criteria,
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
        ],
        threshold=PASSING_THRESHOLD,
        model=eval_model,
    )

def invoke_voice_parser(entry: dict) -> str:
    from dotenv import load_dotenv
    from agents.voice_over_agent import VoiceAgent, VoiceState
    from models.llm import LLM_Model
    from config import Settings
    
    dotenv_path = os.path.join(BACKEND_DIR, ".env")
    load_dotenv(dotenv_path)

    # Use a stricter temperature for the parser since it returns JSON
    strict_llm = LLM_Model(0.2, api_key=Settings.GROQ_API_KEY).get_model()
    agent = VoiceAgent(strict_llm=strict_llm)

    state: VoiceState = {
        "original": entry["original"],
        "previous_transcript": entry["previous_transcript"],
        "previous_settings": entry["previous_settings"]
    }

    result = agent.parse_voice_node(state)
    
    # We strip out the raw prompt state fields to isolate the agent's decisions
    parsed_decisions = {
        "transcript": result.get("transcript"),
        "gender": result.get("gender"),
        "speed": result.get("speed"),
        "pitch": result.get("pitch"),
        "voice_type": result.get("voice_type")
    }
    
    return json.dumps(parsed_decisions, indent=2)

# ===========================================================================
# DeepEval LLM-as-a-Judge Test Suite
# ===========================================================================

@pytest.mark.parametrize("entry", DATASET, ids=DATASET_IDS)
def test_voice_parser(entry):
    actual_output = invoke_voice_parser(entry)

    assert actual_output, (
        f"[{entry['id']}] VoiceAgent returned empty JSON. "
        "Check GROQ_API_KEY and LLM connectivity."
    )

    metric = build_geval_metric(entry)

    logical_input = f"Original Request: {entry['original']}"
    if entry.get("previous_transcript") or entry.get("previous_settings"):
        logical_input += f"\nPrevious Transcript: {entry['previous_transcript']}"
        logical_input += f"\nPrevious Settings: {json.dumps(entry['previous_settings'])}"

    test_case = LLMTestCase(
        input=logical_input,
        actual_output=actual_output,
        expected_output=entry["expected_criteria"],
    )

    assert_test(test_case, [metric])
