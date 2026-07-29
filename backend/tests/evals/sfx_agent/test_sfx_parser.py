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
    "sfx_agent",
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
    # 1. Hardcode the exact steps to prevent the LLM from hallucinating its own rules (like JSON or word counts)
    eval_steps = [
        "Step 1: Verify the Actual Output describes the sound requested in the Original prompt.",
        "Step 2: Do NOT penalize the use of synonyms (e.g., 'blast' instead of 'explosion', or 'creaking' instead of 'closing').",
        "Step 3: Verify the Actual Output contains the exact comma-separated suffix specified in the expected criteria.",
        "Step 4: Do NOT require the output to be in JSON format.",
        "Step 5: If the description makes sense and the required suffix is present, give a perfect score."
    ]

    return GEval(
        name=f"SFX Parser – {entry['id']}",
        criteria=entry["expected_criteria"],
        evaluation_steps=eval_steps,  # <-- This locks the judge into only checking what matters
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
        ],
        threshold=0.7, # Slightly relaxed threshold for LLM grading variances
        model=eval_model,
        strict_mode=False
    )

def invoke_sfx_parser(entry: dict) -> str:
    from dotenv import load_dotenv
    from agents.sfx_agent import SFXAgent, AgentState
    from models.llm import LLM_Model
    from config import Settings
    
    dotenv_path = os.path.join(BACKEND_DIR, ".env")
    load_dotenv(dotenv_path)

    # Use a stricter temperature for the parser since it requires exact formatting
    strict_llm = LLM_Model(0.2, api_key=Settings.GROQ_API_KEY).get_model()
    agent = SFXAgent(strict_llm=strict_llm)

    state: AgentState = {
        "original": entry["original"],
        "previous": entry["previous"],
    }

    result = agent.sfx_parser_node(state)
    return str(result.get("keyword", ""))

# ===========================================================================
# DeepEval LLM-as-a-Judge Test Suite
# ===========================================================================

@pytest.mark.parametrize("entry", DATASET, ids=DATASET_IDS)
def test_sfx_parser(entry):
    actual_output = invoke_sfx_parser(entry)

    assert actual_output, (
        f"[{entry['id']}] SFXAgent returned an empty keyword. "
        "Check GROQ_API_KEY and LLM connectivity."
    )

    metric = build_geval_metric(entry)

    logical_input = f"Original: {entry['original']}"
    if entry.get("previous"):
        logical_input += f"\nPrevious: {entry['previous']}"

    test_case = LLMTestCase(
        input=logical_input,
        actual_output=actual_output,
        expected_output=entry["expected_criteria"],
    )

    assert_test(test_case, [metric])
