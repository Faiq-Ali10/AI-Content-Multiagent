import json
import base64
import asyncio
from typing import TypedDict
import edge_tts
from langgraph.graph import StateGraph

from prompts.voice_over.voice_over_parser_prompt import voice_over_parser_prompt
from exception.custom_exception import (
    BackendException,
    LLMUnavailableError,
    VoiceGenerationError,
)
import os
from logger.custom_logger import get_logger

logger = get_logger(__name__)


class VoiceState(TypedDict, total=False):
    original: str
    transcript: str
    gender: str
    speed: str
    pitch: str
    voice_type: str
    audio_b64: str

    # Memory bank for sticky conversational sessions
    previous_transcript: str
    previous_settings: dict


class VoiceAgent:
    def __init__(self, strict_llm) -> None:
        self.llm = strict_llm

    def parse_voice_node(self, state: VoiceState) -> VoiceState:
        original = str(state.get("original") or "")

        # Safely pull memory for conversational continuity
        previous_transcript = str(state.get("previous_transcript") or "")
        previous_settings = state.get("previous_settings") or {}

        # Build context string so Llama-3 knows what was decided in the last turn
        previous_context = ""
        if previous_transcript or previous_settings:
            previous_context = (
                f"Script: {previous_transcript} | Profile: {previous_settings}"
            )

        # Get the optimized prompt that uses Edge-TTS domains directly
        prompt = voice_over_parser_prompt(
            original, previous_context if previous_context else None
        )

        logger.agent_history("Extracting voice settings from LLM")

        try:
            if self.llm is None:
                raise LLMUnavailableError(
                    "Voice agent requires a configured LLM",
                    context={"agent": "voice_over", "stage": "parse_voice_node"},
                )

            response = self.llm.invoke(prompt)

            clean_json = (
                str(response.content).strip().replace("```json", "").replace("```", "")
            )
            settings = json.loads(clean_json)

            state["transcript"] = settings.get("transcript", "")
            state["gender"] = settings.get("gender", "Female")
            state["speed"] = settings.get("speed", "+0%")
            state["pitch"] = settings.get("pitch", "+0Hz")
            state["voice_type"] = settings.get("voice_type", "en-US-AriaNeural")

        except BackendException:
            raise
        except Exception as e:
            raise VoiceGenerationError(
                "Voice settings parsing failed",
                details={"agent": "voice_over", "stage": "parse_voice_node"},
                cause=e,
            ) from e

        # Update memory for the next conversational turn
        state["previous_transcript"] = state["transcript"]
        state["previous_settings"] = {
            "gender": state["gender"],
            "speed": state["speed"],
            "pitch": state["pitch"],
            "voice_type": state["voice_type"],
        }

        logger.agent_history(
            "Voice settings resolved",
            extra_fields={
                "transcript_preview": state["transcript"][:50],
                "voice_type": state["voice_type"],
                "speed": state["speed"],
                "pitch": state["pitch"],
            },
        )
        return state

    def generate_voice_node(self, state: VoiceState) -> VoiceState:
<<<<<<< Updated upstream
        import threading  # Import standard threading to isolate the event loop

=======
>>>>>>> Stashed changes
        # These are now pre-formatted by the LLM for Edge-TTS!
        transcript = state.get("transcript", "")
        voice_name = state.get("voice_type", "en-US-AriaNeural")
        rate_str = state.get("speed", "+0%")
        pitch_str = state.get("pitch", "+0Hz")

        logger.agent_history(
            "Synthesizing speech via Edge-TTS",
            extra_fields={
                "voice_type": voice_name,
                "speed": rate_str,
                "pitch": pitch_str,
            },
        )

        async def run_tts():
            try:
                communicate = edge_tts.Communicate(
                    text=transcript, voice=voice_name, rate=rate_str, pitch=pitch_str
                )

<<<<<<< Updated upstream
                temp_path = "temp_voice.mp3"
                await communicate.save(temp_path)

                with open(temp_path, "rb") as audio_file:
=======
                out_path = "temp_voice_output.mp3"
                await communicate.save(out_path)

                with open(out_path, "rb") as audio_file:
>>>>>>> Stashed changes
                    audio_bytes = audio_file.read()
                    state["audio_b64"] = base64.b64encode(audio_bytes).decode("ascii")

                # Housekeeping: Remove local file after encoding to memory
                try:
                    os.remove(out_path)
                except Exception:
                    pass

                logger.agent_history(
                    "Audio generated and encoded to Base64",
                    extra_fields={"voice_type": voice_name},
                )

            except Exception as e:
                raise VoiceGenerationError(
                    "Voice synthesis failed",
                    details={
                        "voice_type": voice_name,
                        "rate": rate_str,
                        "pitch": pitch_str,
                    },
                    cause=e,
                ) from e

<<<<<<< Updated upstream
        # THE FIX: Isolate the async execution in a new thread
        # This prevents the "asyncio.run() cannot be called from a running event loop" error in FastAPI
        def thread_worker():
            asyncio.run(run_tts())

        tts_thread = threading.Thread(target=thread_worker)
        tts_thread.start()
        tts_thread.join()  # Wait for the thread to finish before returning the state
=======
        # Run the async TTS directly
        asyncio.run(run_tts())
>>>>>>> Stashed changes

        return state

    def get_app(self):
        workflow = StateGraph(VoiceState)

        workflow.add_node("parser", self.parse_voice_node)
        workflow.add_node("generator", self.generate_voice_node)

        workflow.add_edge("parser", "generator")

        workflow.set_entry_point("parser")
        workflow.set_finish_point("generator")

        return workflow.compile()


if __name__ == "__main__":
    agent = VoiceAgent()
    app = agent.get_app()

    # Initial Test
    test_prompt = "Say 'Hello Faiq, your agent is ready,  how can i help you you can ask me anything' in a sweet female voice"
    logger.app_system("Voice agent test turn 1", extra_fields={"prompt": test_prompt})
    state_1 = app.invoke({"original": test_prompt})

    # Follow-up Test (Sticky Memory Check)
    follow_up = "Now add 'Let's build something amazing' at the end"
    logger.app_system("Voice agent test turn 2", extra_fields={"prompt": follow_up})
    # We pass the full state back to maintain memory
    state_2 = app.invoke(
        {
            "original": follow_up,
            "previous_transcript": state_1.get("previous_transcript"),
            "previous_settings": state_1.get("previous_settings"),
        }
    )

    # Save final result
    audio_data = state_2.get("audio_b64")
    if audio_data:
        with open("final_output.mp3", "wb") as f:
            f.write(base64.b64decode(audio_data))
        logger.app_system(
            "Final voice with memory saved",
            extra_fields={"output_path": "final_output.mp3"},
        )
