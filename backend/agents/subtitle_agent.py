from typing import TypedDict
from langgraph.graph import StateGraph
import base64

# Import the utility function we created earlier
from utils.subtitle_utils import process_and_burn_subtitles, process_outline_subtitles
from exception.custom_exception import BackendException, SubtitleProcessingError
from logger.custom_logger import get_logger

logger = get_logger(__name__)


class SubtitleAgentState(TypedDict, total=False):
    video_b64: str
    original_filename: str
    subtitle_type: int  # Expects 1 for inline or 2 for outline
    position: str  # Expects top, bottom, center, etc.
    subtitled_video_b64: str
    message: str


class SubtitleAgent:
    def __init__(self) -> None:
        pass

    def router_node(self, state: SubtitleAgentState) -> SubtitleAgentState:
        # Reads the requested subtitle type
        sub_type = state.get("subtitle_type", 1)

        logger.agent_history(
            "Subtitle routing request", extra_fields={"subtitle_type": sub_type}
        )

        return state

    def inline_node(self, state: SubtitleAgentState) -> SubtitleAgentState:
        logger.agent_history("Processing inline subtitles")

        video_b64 = state.get("video_b64", "")
        filename = state.get("original_filename", "video.mp4")
        position = state.get("position", "bottom")

        try:
            video_bytes = base64.b64decode(video_b64)
            result_b64 = process_and_burn_subtitles(video_bytes, filename, position)

            state["subtitled_video_b64"] = result_b64
            state["message"] = "Inline subtitles successfully added."

        except BackendException as e:
            logger.errors(e.message, extra_fields=e.to_dict())
            state["message"] = e.message
        except Exception as e:
            error = SubtitleProcessingError(
                "Inline subtitle processing failed",
                details={"filename": filename, "position": position},
                cause=e,
            )
            logger.errors(error.message, extra_fields=error.to_dict())
            state["message"] = error.message

        return state

    def outline_node(self, state: SubtitleAgentState) -> SubtitleAgentState:
        logger.agent_history("Processing outline subtitles")

        video_b64 = state.get("video_b64", "")
        filename = state.get("original_filename", "video.mp4")

        try:
            video_bytes = base64.b64decode(video_b64)
            result_b64 = process_outline_subtitles(video_bytes, filename)

            state["subtitled_video_b64"] = result_b64
            state["message"] = "Outline subtitles successfully attached."

        except BackendException as e:
            logger.errors(e.message, extra_fields=e.to_dict())
            state["message"] = e.message
        except Exception as e:
            error = SubtitleProcessingError(
                "Outline subtitle processing failed",
                details={"filename": filename},
                cause=e,
            )
            logger.errors(error.message, extra_fields=error.to_dict())
            state["message"] = error.message

        return state

    def get_app(self):
        workflow = StateGraph(SubtitleAgentState)

        # Add Nodes
        workflow.add_node("router", self.router_node)
        workflow.add_node("inline_processor", self.inline_node)
        workflow.add_node("outline_processor", self.outline_node)

        # Logic Check Function
        def check_subtitle_type(state):
            sub_type = state.get("subtitle_type", 1)
            if sub_type == 1:
                return "inline_processor"
            else:
                return "outline_processor"

        # Add Conditional Edges from the Router
        workflow.add_conditional_edges(
            "router",
            check_subtitle_type,
            {
                "inline_processor": "inline_processor",
                "outline_processor": "outline_processor",
            },
        )

        workflow.set_entry_point("router")

        # Finish points
        workflow.set_finish_point("inline_processor")
        workflow.set_finish_point("outline_processor")

        app = workflow.compile()

        return app
