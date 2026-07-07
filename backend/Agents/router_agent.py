import json
import re
from typing import Sequence
from pydantic import BaseModel
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage, SystemMessage
import concurrent.futures

_thread_pool = concurrent.futures.ThreadPoolExecutor(max_workers=4)

from models.llm import LLM_Model
from config import Settings
from prompts.router.router_prompt import router_system_prompt

from agents.music_agent import MusicAgent
from agents.image_agent import ImageAgent
from agents.subtitle_agent import SubtitleAgent
from agents.planner_agent import PlannerAgent
from agents.voice_over_agent import VoiceAgent
from agents.sfx_agent import SFXAgent
from agents.video_agent import Pixel_Video_Agent
from exception.custom_exception import BackendException, RouterExecutionError
from logger.custom_logger import get_logger

logger = get_logger(__name__)


class RouterOutput(BaseModel):
    next: str
    reasoning: str


class AgentState(dict):
    messages: Sequence[BaseMessage]
    summary: str = ""
    next: str
    reasoning: str
    step_count: int
    media_data: bytes = None
    media_type: str = None
    video_b64: str = None
    original_filename: str = None
    subtitle_type: int = None
    position: str = None
    safety_violation: bool = False

    # --- MEMORY CONFIGURATIONS ---
    size_choice: int = None  # Image Agent memory
    sfx_target_duration: int = None  # SFX Agent memory
    previous_settings: dict = None  # Voice Agent memory
    music_duration: int = None  # Music Agent memory

    # --- PROMPT REFINEMENT MEMORY ---
    last_music_refined: str = None
    last_image_refined: str = None
    last_voice_refined: str = None
    last_sfx_refined: str = None
    last_video_refined: str = None
    last_active_agent: str = None


class ContentRouter:
    def __init__(self):
        self.strict_llm = None
        self.creative_llm = None
        try:
            self.strict_llm = LLM_Model(0.1, api_key=Settings.GROQ_API_KEY).get_model()
            self.creative_llm = LLM_Model(
                0.5, api_key=Settings.GROQ_API_KEY
            ).get_model()
        except Exception as e:
            logger.errors("LLM unavailable", extra_fields={"error": str(e)})

        self.llm = self.strict_llm

        self.planner_engine = PlannerAgent(self.creative_llm).get_app()
        self.voice_engine = VoiceAgent(self.strict_llm).get_app()
        self.sfx_engine = SFXAgent(self.strict_llm).get_app()
        self.music_engine = MusicAgent(self.creative_llm).get_app()
        self.image_engine = ImageAgent(self.creative_llm).get_app()
        self.video_engine = Pixel_Video_Agent(self.strict_llm).get_app()
        self.subtitle_engine = SubtitleAgent().get_app()

        d = chr(45)
        self.model_name = "llama3" + d + "8b" + d + "8192"

    def _limit_msgs(self, msg_list):
        """Helper method to ensure we only keep the last 6 messages"""
        total = len(msg_list)
        if total > 6:
            start_index = total.__sub__(6)
            return msg_list[start_index:]
        return msg_list

    @staticmethod
    def _extract_duration_seconds(text: str):
        if not text:
            return None

        value = None

        sec_match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:s|sec|secs|second|seconds)\b", text, re.I
        )
        if sec_match:
            try:
                value = int(round(float(sec_match.group(1))))
            except ValueError:
                value = None

        if value is None:
            min_match = re.search(
                r"(\d+(?:\.\d+)?)\s*(?:m|min|mins|minute|minutes)\b", text, re.I
            )
            if min_match:
                try:
                    value = int(round(float(min_match.group(1)) * 60))
                except ValueError:
                    value = None

        if value is None:
            return None

        if value < 1:
            return 1
        if value > 30:
            return 30
        return value

    @staticmethod
    def _coerce_int(value, default=None):
        try:
            if value is None:
                return default
            return int(value)
        except (TypeError, ValueError):
            return default

    def router_node(self, state: AgentState) -> dict:
        try:
            step = state.get("step_count", 0) + 1
            messages = state.get("messages", [])

            last_message = "No input"
            for msg in reversed(messages):
                if isinstance(msg, HumanMessage):
                    last_message = msg.content
                    break

            has_agent_response = any(
                isinstance(msg, AIMessage)
                and msg.name
                in (
                    "planner_node",
                    "voice_over_node",
                    "sfx_node",
                    "music_node",
                    "image_node",
                    "video_node",
                    "subtitle_node",
                )
                for msg in messages
            )

            if has_agent_response:
                return {"next": END, "reasoning": "Task complete."}

            last_active_agent = state.get("last_active_agent") or "None"
            video_loaded = "Yes" if state.get("video_b64") else "No"

            contexts = []
            if state.get("last_music_refined"):
                contexts.append(f"Music: {state.get('last_music_refined')}")
            if state.get("last_image_refined"):
                contexts.append(f"Image: {state.get('last_image_refined')}")
            if state.get("last_voice_refined"):
                contexts.append(f"Voice Over: {state.get('last_voice_refined')}")
            if state.get("last_sfx_refined"):
                contexts.append(f"SFX: {state.get('last_sfx_refined')}")
            if state.get("last_video_refined"):
                contexts.append(f"Video: {state.get('last_video_refined')}")

            context_str = (
                "\n".join(contexts) if contexts else "No media contexts active."
            )

            # ── Dev: show current graph state before the LLM prompt ──────────
            logger.dev_state("Router · before LLM", dict(state))

            system_instructions = router_system_prompt()

            human_content = f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CURRENT SESSION STATE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Last Active Agent: {last_active_agent}
Video Loaded: {video_loaded}

[Active Contexts]
{context_str}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
USER INPUT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"{last_message}"
"""
            messages_for_llm = [
                SystemMessage(content=system_instructions),
                HumanMessage(content=human_content),
            ]

            logger.agent_history(
                "Router prompt prepared",
                extra_fields={"prompt": human_content},
            )

            response = self.llm.invoke(messages_for_llm)

            logger.agent_history(
                "Router response received",
                extra_fields={"response": response.content},
            )

            # ── Dev: show router output + raw LLM response ────────────────────
            logger.dev_agent_output(
                "router",
                {"raw_response": response.content},
                reasoning=None,
            )

            content = (
                response.content if hasattr(response, "content") else str(response)
            )

            content = content.replace("{{", "{").replace("}}", "}")

            parsed = {}
            match = re.search(r"\{.*\}", content, re.DOTALL)
            if match:
                try:
                    parsed = json.loads(match.group())
                except Exception:
                    try:
                        fixed = re.sub(r",\s*}", "}", match.group())
                        fixed = re.sub(r",\s*]", "]", fixed)
                        parsed = json.loads(fixed)
                    except Exception:
                        pass

            extracted_route = parsed.get("route") or parsed.get("next", "FINISH")
            next_step = extracted_route.upper()
            reasoning = parsed.get("reasoning", "").lower()

            if next_step == "FINISH" or step > 10:
                if (
                    "gibberish" in reasoning
                    or "nonsense" in reasoning
                    or "unclear" in reasoning
                ):
                    logger.agent_history(
                        "Router removed gibberish message from history"
                    )
                    clean_messages = list(state.get("messages", []))
                    if len(clean_messages) > 0:
                        clean_messages.pop()

                    return {
                        "next": END,
                        "reasoning": parsed.get(
                            "reasoning",
                            "Hmm, I didn't quite catch that. Could you clarify what you'd like to create?",
                        ),
                        "messages": self._limit_msgs(clean_messages),
                    }

                return {
                    "next": END,
                    "reasoning": parsed.get(
                        "reasoning", "Task complete or chat response."
                    ),
                }

            mapping = {
                "PLANNER": "planner_node",
                "VOICE_OVER": "voice_over_node",
                "SFX": "sfx_node",
                "MUSIC": "music_node",
                "IMAGE": "image_node",
                "VIDEO": "video_node",
                "SUBTITLE": "subtitle_node",
            }

            goto = mapping.get(next_step, END)

            extracted_size = parsed.get("size_choice", state.get("size_choice", 3))
            extracted_sub_type = parsed.get(
                "subtitle_type", state.get("subtitle_type", 1)
            )
            extracted_position = parsed.get("position", state.get("position", "bottom"))
            extracted_music_duration = self._coerce_int(
                parsed.get("music_duration", state.get("music_duration", 0)),
                state.get("music_duration", 0),
            )

            is_safety_violation = parsed.get("safety_violation", False)

            llm_sfx_duration = self._coerce_int(parsed.get("target_duration"), None)
            text_sfx_duration = self._extract_duration_seconds(str(last_message))
            extracted_sfx_duration = (
                text_sfx_duration
                if text_sfx_duration is not None
                else (
                    llm_sfx_duration
                    if llm_sfx_duration is not None
                    else state.get("sfx_target_duration")
                )
            )

            clear_state = {
                "next": goto,
                "reasoning": reasoning,
                "step_count": step,
                "media_data": None,
                "media_type": None,
                "size_choice": extracted_size,
                "subtitle_type": extracted_sub_type,
                "position": extracted_position,
                "music_duration": extracted_music_duration,
                "sfx_target_duration": extracted_sfx_duration,
                "safety_violation": is_safety_violation,
            }

            if goto in (
                "music_node",
                "image_node",
                "video_node",
                "voice_over_node",
                "sfx_node",
            ):
                clear_state["video_b64"] = None
                clear_state["original_filename"] = None

            # ── Dev: show routing decision + reasoning ────────────────────────
            logger.dev_agent_output(
                "router → decision",
                {"next": goto, "step": step, "safety_violation": is_safety_violation},
                reasoning=reasoning or None,
            )

            return clear_state

        except BackendException:
            raise
        except Exception as e:
            raise RouterExecutionError(
                "Router failed to interpret the user request",
                details={"agent": "router"},
                cause=e,
            ) from e

    def planner_node(self, state: AgentState) -> dict:
        logger.agent_history("Entering planner agent")
        logger.dev_state("Planner · entry", dict(state))

        result = self.planner_engine.invoke(
            {
                "messages": state.get("messages", []),
                "planner_summary": state.get("planner_summary", ""),
                "safety_violation": state.get("safety_violation", False),
            }
        )

        final_messages = result.get("messages", state.get("messages", []))
        new_summary = result.get("planner_summary", state.get("planner_summary", ""))

        # Extract the last AI reply for dev output
        ai_reply = ""
        for m in reversed(final_messages):
            if isinstance(m, AIMessage):
                ai_reply = str(m.content)
                break

        node_result = {
            "messages": self._limit_msgs(final_messages),
            "last_active_agent": "planner",
            "planner_summary": new_summary,
            "safety_violation": False,
        }

        logger.dev_agent_output(
            "planner",
            {"planner_summary": new_summary},
            reasoning=ai_reply or None,
        )

        return node_result

    async def voice_over_node(self, state: AgentState) -> dict:
        logger.agent_history("Entering voice over agent")
        logger.dev_state("VoiceOver · entry", dict(state))

        user_input = ""
        if state.get("messages"):
            user_input = list(reversed(state["messages"]))[0].content

        invoke_input = {
            "original": user_input,
            "previous_transcript": state.get("last_voice_refined"),
            "previous_settings": state.get("previous_settings"),
        }

        try:
            result = await self.voice_engine.ainvoke(invoke_input)

            new_messages = state.get("messages", []) + [
                AIMessage(
                    content="Voiceover generated successfully!",
                    name="voice_over_node",
                )
            ]

            node_result = {
                "messages": self._limit_msgs(new_messages),
                "media_data": result.get("audio_b64"),
                "media_type": "audio",
                "last_voice_refined": result.get("transcript"),
                "previous_settings": result.get(
                    "settings", state.get("previous_settings")
                ),
                "last_active_agent": "voice_over",
            }

            logger.dev_agent_output(
                "voice_over",
                {
                    "transcript": result.get("transcript"),
                    "settings": result.get("settings"),
                    "has_audio": bool(result.get("audio_b64")),
                },
                reasoning=f"Generated voiceover for: {user_input[:120]}",
            )

            return node_result

        except BackendException:
            raise
        except Exception as e:
            raise RouterExecutionError(
                "Voice over node failed",
                details={"agent": "voice_over"},
                cause=e,
            ) from e

    def sfx_node(self, state: AgentState) -> dict:
        logger.agent_history("Entering sfx agent")
        logger.dev_state("SFX · entry", dict(state))

        user_input = ""
        if state.get("messages"):
            user_input = list(reversed(state["messages"]))[0].content

        resolved_target_duration = state.get("sfx_target_duration")
        if resolved_target_duration is None:
            resolved_target_duration = state.get("target_duration")
        if resolved_target_duration is None:
            resolved_target_duration = self._extract_duration_seconds(str(user_input))

        result = self.sfx_engine.invoke(
            {
                "original": user_input,
                "previous": state.get("last_sfx_refined"),
                "target_duration": resolved_target_duration,
            }
        )

        new_messages = state.get("messages", []) + [
            AIMessage(content="Sound effect generated successfully!", name="sfx_node")
        ]

        node_result = {
            "messages": self._limit_msgs(new_messages),
            "media_data": result.get("audio_b64"),
            "media_type": "audio",
            "last_sfx_refined": result.get("keyword"),
            "sfx_target_duration": result.get("duration", resolved_target_duration),
            "target_duration": result.get("duration", resolved_target_duration),
            "last_active_agent": "sfx",
        }

        logger.dev_agent_output(
            "sfx",
            {
                "keyword": result.get("keyword"),
                "duration": result.get("duration", resolved_target_duration),
                "has_audio": bool(result.get("audio_b64")),
            },
            reasoning=f"Generated SFX for: {user_input[:120]}",
        )

        return node_result

    def video_node(self, state: AgentState) -> dict:
        logger.agent_history("Entering video agent")
        logger.dev_state("Video · entry", dict(state))

        user_input = ""
        if state.get("messages"):
            user_input = list(reversed(state["messages"]))[0].content

        previous = state.get("last_video_refined") or ""
        result = self.video_engine.invoke(
            {"original": user_input, "previous": previous}
        )

        new_messages = state.get("messages", []) + [
            AIMessage(content="Video clip generated successfully!", name="video_node")
        ]

        node_result = {
            "messages": self._limit_msgs(new_messages),
            "media_data": result.get("video_b64"),
            "media_type": "video",
            "last_video_refined": result.get("keyword"),
            "last_active_agent": "video",
        }

        logger.dev_agent_output(
            "video",
            {
                "keyword": result.get("keyword"),
                "has_video": bool(result.get("video_b64")),
            },
            reasoning=f"Generated video clip for: {user_input[:120]}",
        )

        return node_result

    def music_node(self, state: AgentState) -> dict:
        logger.agent_history("Entering music agent")
        logger.dev_state("Music · entry", dict(state))

        user_input = ""
        if state.get("messages"):
            user_input = list(reversed(state["messages"]))[0].content

        previous = state.get("last_music_refined") or ""
        result = self.music_engine.invoke(
            {
                "original": user_input,
                "previous": previous,
                "duration": state.get("music_duration") or 0,
            }
        )
        refined = result.get("refined") or previous

        new_messages = state.get("messages", []) + [
            AIMessage(content="Music generation complete!", name="music_node")
        ]

        node_result = {
            "messages": self._limit_msgs(new_messages),
            "media_data": result.get("music"),
            "media_type": "audio",
            "last_music_refined": refined,
            "last_active_agent": "music",
        }

        logger.dev_agent_output(
            "music",
            {
                "refined_prompt": refined,
                "has_music": bool(result.get("music")),
            },
            reasoning=f"Generated music for: {user_input[:120]}",
        )

        return node_result

    def image_node(self, state: AgentState) -> dict:
        logger.agent_history("Entering image agent")
        logger.dev_state("Image · entry", dict(state))

        user_input = ""
        if state.get("messages"):
            user_input = list(reversed(state["messages"]))[0].content

        previous = state.get("last_image_refined") or ""
        size_choice = state.get("size_choice") or 3
        result = self.image_engine.invoke(
            {"original": user_input, "previous": previous, "size_choice": size_choice}
        )

        new_messages = state.get("messages", []) + [
            AIMessage(content="Image created successfully.", name="image_node")
        ]

        node_result = {
            "messages": self._limit_msgs(new_messages),
            "media_data": result.get("image_b64"),
            "media_type": "image",
            "last_image_refined": result.get("refined") or previous,
            "size_choice": result.get("size_choice", size_choice),
            "last_active_agent": "image",
        }

        logger.dev_agent_output(
            "image",
            {
                "refined_prompt": result.get("refined") or previous,
                "size_choice": result.get("size_choice", size_choice),
                "has_image": bool(result.get("image_b64")),
            },
            reasoning=f"Generated image for: {user_input[:120]}",
        )

        return node_result

    def subtitle_node(self, state: AgentState) -> dict:
        logger.agent_history("Entering subtitle agent")
        logger.dev_state("Subtitle · entry", dict(state))

        video_b64 = state.get("video_b64", "")
        original_filename = state.get("original_filename", "video.mp4")
        subtitle_type = state.get("subtitle_type", 1)
        position = state.get("position", "bottom")

        result = self.subtitle_engine.invoke(
            {
                "video_b64": video_b64,
                "original_filename": original_filename,
                "subtitle_type": subtitle_type,
                "position": position,
            }
        )

        new_messages = state.get("messages", []) + [
            AIMessage(
                content=result.get("message", "Subtitles processed."),
                name="subtitle_node",
            )
        ]

        node_result = {
            "messages": self._limit_msgs(new_messages),
            "media_data": result.get("subtitled_video_b64"),
            "media_type": "video",
            "last_active_agent": "subtitle",
        }

        logger.dev_agent_output(
            "subtitle",
            {
                "subtitle_type": subtitle_type,
                "position": position,
                "filename": original_filename,
                "has_video": bool(result.get("subtitled_video_b64")),
                "message": result.get("message", ""),
            },
            reasoning=f"Added subtitles (type={subtitle_type}, pos={position}) to {original_filename}",
        )

        return node_result

    def get_app(self):
        workflow = StateGraph(AgentState)

        workflow.add_node("router", self.router_node)
        workflow.add_node("planner_node", self.planner_node)
        workflow.add_node("voice_over_node", self.voice_over_node)
        workflow.add_node("sfx_node", self.sfx_node)
        workflow.add_node("music_node", self.music_node)
        workflow.add_node("image_node", self.image_node)
        workflow.add_node("video_node", self.video_node)
        workflow.add_node("subtitle_node", self.subtitle_node)

        workflow.set_entry_point("router")

        workflow.add_conditional_edges("router", lambda state: state.get("next", END))

        workflow.add_edge("planner_node", "router")
        workflow.add_edge("voice_over_node", "router")
        workflow.add_edge("sfx_node", "router")
        workflow.add_edge("music_node", "router")
        workflow.add_edge("image_node", "router")
        workflow.add_edge("video_node", "router")
        workflow.add_edge("subtitle_node", "router")

        return workflow.compile()
