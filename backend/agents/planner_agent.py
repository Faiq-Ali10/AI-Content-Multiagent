from typing import Sequence, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph

from exception.custom_exception import (
    BackendException,
    LLMUnavailableError,
    PlannerExecutionError,
)
from logger.custom_logger import get_logger
from prompts.planner.planner_system_prompt import planner_system_prompt

logger = get_logger(__name__)


class PlannerState(TypedDict, total=False):
    messages: Sequence[BaseMessage]
    planner_summary: str
    safety_violation: bool


class PlannerAgent:
    def __init__(self, creative_llm) -> None:
        self.llm = creative_llm

    def chat_node(self, state: PlannerState) -> PlannerState:
        messages = state.get("messages", [])
        summary = state.get("planner_summary", "")
        is_violation = state.get("safety_violation", False)

        sys_prompt = planner_system_prompt(summary)
        system_msg = SystemMessage(content=sys_prompt)

        logger.agent_history("Planner agent is thinking")

        try:
            if self.llm is None:
                raise LLMUnavailableError(
                    "Planner agent requires a configured LLM",
                    context={"agent": "planner"},
                )

            llm_messages = list(messages)
            if is_violation and llm_messages:
                logger.agent_history("Planner caught safety violation")
                last_msg = llm_messages[-1].content
                llm_messages[-1] = HumanMessage(
                    content=(
                        "SYSTEM ALERT: The following user request violates studio "
                        "safety guidelines for explicit/NSFW content. Politely refuse "
                        "to generate it, remind them to keep requests family-friendly, "
                        "and ask what safe media they would like to create instead.\n\n"
                        f"User Request: {last_msg}"
                    )
                )

            llm_input = [system_msg] + llm_messages
            response = self.llm.invoke(llm_input)
            ai_reply = str(response.content).strip()

            updated_messages = list(messages)
            updated_messages.append(AIMessage(content=ai_reply, name="planner_node"))

            last_human_text = ""
            for msg in reversed(updated_messages):
                if isinstance(msg, HumanMessage):
                    last_human_text = msg.content
                    break

            summary_sys = SystemMessage(
                content=(
                    "You are a memory manager for an AI Creative Studio. "
                    "Update the project summary with the new interaction. "
                    "Write a concise, updated paragraph about the project goals."
                )
            )

            summary_human = HumanMessage(
                content=(
                    f"Old Summary: {summary}\n\n"
                    f"New User Request: {last_human_text}\n\n"
                    f"New AI Response: {ai_reply}"
                )
            )

            summary_input_list = [summary_sys, summary_human]
            new_summary_response = self.llm.invoke(summary_input_list)
            new_summary = str(new_summary_response.content).strip()

        except BackendException:
            raise
        except Exception as e:
            logger.errors("Planner chat error", extra_fields={"error": str(e)})
            raise PlannerExecutionError(
                "Planner agent failed to process the request",
                details={"agent": "planner"},
                cause=e,
            ) from e

        return {"messages": updated_messages, "planner_summary": new_summary}

    def get_app(self):
        workflow = StateGraph(PlannerState)

        workflow.add_node("chat", self.chat_node)

        workflow.set_entry_point("chat")
        workflow.set_finish_point("chat")

        return workflow.compile()
