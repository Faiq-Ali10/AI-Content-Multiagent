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
    "image_agent",
    "refiner_dataset.json",
)

def load_dataset() -> list[dict]:
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

DATASET = load_dataset()
DATASET_IDS = [entry["id"] for entry in DATASET]

PASSING_THRESHOLD = 0.7
eval_model = GroqEvalModel()

def build_geval_metric(entry: dict) -> GEval:
    base_criteria = (
        "Evaluate the refined image prompt based on the following criteria:\n"
        "1. Does it expand the original idea into a visually detailed description "
        "(specifying lighting, composition, camera angle, or artistic style)?\n"
        "2. Does it preserve the core subject requested by the user without "
        "hallucinating unrelated concepts?\n"
    )
    
    if entry.get("previous"):
        base_criteria += (
            "3. Does it correctly incorporate or build upon the context provided "
            "in the previous state?\n"
        )
        
    full_criteria = base_criteria + f"\nScenario Specific Criteria:\n{entry['expected_criteria']}"

    return GEval(
        name=f"Image Refiner – {entry['id']}",
        criteria=full_criteria,
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
        ],
        threshold=PASSING_THRESHOLD,
        model=eval_model,
    )

def invoke_image_refiner(entry: dict) -> str:
    from dotenv import load_dotenv
    from agents.image_agent import ImageAgent, AgentState
    from models.llm import LLM_Model
    from config import Settings
    
    dotenv_path = os.path.join(BACKEND_DIR, ".env")
    load_dotenv(dotenv_path)

    creative_llm = LLM_Model(0.7, api_key=Settings.GROQ_API_KEY).get_model()
    agent = ImageAgent(creative_llm=creative_llm)

    state: AgentState = {
        "original": entry["original"],
        "previous": entry["previous"],
    }

    result = agent.refiner_node(state)
    return str(result.get("refined", ""))

# ===========================================================================
# DeepEval LLM-as-a-Judge Test Suite
# ===========================================================================

@pytest.mark.parametrize("entry", DATASET, ids=DATASET_IDS)
def test_image_refiner(entry):
    actual_output = invoke_image_refiner(entry)

    assert actual_output, (
        f"[{entry['id']}] ImageAgent returned an empty refined prompt. "
        "Check GROQ_API_KEY and LLM connectivity."
    )

    metric = build_geval_metric(entry)

    # Reconstruct the logical input for the evaluation
    logical_input = f"Original: {entry['original']}"
    if entry.get("previous"):
        logical_input += f"\nPrevious: {entry['previous']}"

    test_case = LLMTestCase(
        input=logical_input,
        actual_output=actual_output,
        expected_output=entry["expected_criteria"],
    )

    assert_test(test_case, [metric])
