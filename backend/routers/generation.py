import base64
import os
import tempfile
import uuid
import json
import asyncio
import traceback
from pathlib import Path

from fastapi import APIRouter, File, UploadFile, status
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage, AIMessage

from agents.router_agent import ContentRouter
from logger.custom_logger import get_logger
from schemas.creative_studio import GenerateRequest
from exception.custom_exception import BackendException, MediaStorageError
from llm_guard.input_scanners import PromptInjection

logger = get_logger(__name__)
router = APIRouter(prefix="/api", tags=["generation"])

MEDIA_DIR = "generated_media"

# Prompt-injection scanner – initialised once at startup
_injection_scanner = PromptInjection()

_video_sessions: dict[str, tuple[str, str]] = {}

content_router = ContentRouter()
agent = content_router.get_app()


@router.post("/upload_video")
async def upload_video(file: UploadFile = File(...)):
    logger.api_access(
        "Upload video request received",
        extra_fields={"filename": file.filename or "video.mp4"},
    )
    session_id = str(uuid.uuid4())
    suffix = Path(file.filename or "video.mp4").suffix or ".mp4"
    video_bytes = await file.read()
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp.write(video_bytes)
    tmp.close()
    _video_sessions[session_id] = (tmp.name, file.filename or "video.mp4")
    return {"session_id": session_id, "filename": file.filename or "video.mp4"}


@router.post("/generate", status_code=status.HTTP_200_OK)
async def generate(req: GenerateRequest):
    logger.api_access(
        "Generate request received",
        extra_fields={"session_id": req.session_id, "input": req.input},
    )

    # ── Prompt-injection guard ────────────────────────────────────────────────
    _sanitized, _is_valid, _risk_score = _injection_scanner.scan(req.input)
    if not _is_valid:
        logger.errors(
            "Prompt injection detected – request blocked",
            module_name="main",
            extra_fields={"risk_score": _risk_score, "input": req.input},
        )
        _refusal_payload = json.dumps(
            {
                "type": "final",
                "data": {
                    "media_url": None,
                    "media_data": None,
                    "media_type": None,
                    "reasoning": "I cannot fulfill this request.",
                    "planner_summary": req.planner_summary or "",
                    "refined_music": req.previous_music or "",
                    "refined_image": req.previous_image or "",
                    "refined_voice": req.previous_voice or "",
                    "refined_sfx": req.previous_sfx or "",
                    "refined_video": req.previous_video or "",
                    "session_id": req.session_id or "",
                    "last_active_agent": req.last_active_agent or "None",
                    "size_choice": req.size_choice or 3,
                    "target_duration": req.target_duration,
                    "previous_settings": req.previous_settings or {},
                },
            }
        ) + "\n"
        return StreamingResponse(
            iter([_refusal_payload]), media_type="text/plain"
        )
    # ─────────────────────────────────────────────────────────────────────────

    video_b64 = None
    original_filename = "video.mp4"
    if req.session_id and req.session_id in _video_sessions:
        filepath, original_filename = _video_sessions[req.session_id]
        with open(filepath, "rb") as f:
            video_b64 = base64.b64encode(f.read()).decode("utf8")

    langchain_messages = []
    for past_msg in req.chat_context:
        if past_msg.role == "user":
            langchain_messages.append(HumanMessage(content=past_msg.content))
        else:
            langchain_messages.append(AIMessage(content=past_msg.content))

    langchain_messages.append(HumanMessage(content=req.input))

    initial_state = {
        "messages": langchain_messages,
        "planner_summary": req.planner_summary,
        "step_count": 0,
        "last_music_refined": req.previous_music or None,
        "last_image_refined": req.previous_image or None,
        "last_voice_refined": req.previous_voice or None,
        "last_sfx_refined": req.previous_sfx or None,
        "last_video_refined": req.previous_video or None,
        "video_b64": video_b64,
        "original_filename": original_filename,
        "last_active_agent": req.last_active_agent,
        "size_choice": req.size_choice,
        "sfx_target_duration": req.target_duration,
        "target_duration": req.target_duration,
        "previous_settings": req.previous_settings,
    }

    async def event_generator():
        try:
            final_state = initial_state.copy()

            async for event in agent.astream(initial_state):
                node_name = list(event.keys())[0]
                print(f"Node executing: {node_name}")
                node_data = event[node_name]

                final_state.update(node_data)

                if node_name == "router":
                    next_route = node_data.get("next")
                    violation = node_data.get("safety_violation", False)

                    if violation:
                        msg = "🚨 Safety violation occurred! Routing to Dottie..."
                    elif next_route == "music_node":
                        msg = "🎵 Generating Music..."
                    elif next_route == "image_node":
                        msg = "🖼️ Generating Image..."
                    elif next_route == "video_node":
                        msg = "🎥 Generating Video..."
                    elif next_route == "sfx_node":
                        msg = "💥 Generating Sound Effects..."
                    elif next_route == "voice_over_node":
                        msg = "🗣️ Generating Voiceover..."
                    elif next_route == "subtitle_node":
                        msg = "📝 Adding Subtitles..."
                    elif next_route == "planner_node":
                        msg = "🧠 Dottie is thinking..."
                    else:
                        msg = "✅ Wrapping up..."
                        
                    if next_route != "subtitle_node" and req.session_id in _video_sessions:
                        filepath, _ = _video_sessions.pop(req.session_id)
                        try:
                            os.unlink(filepath)
                        except OSError:
                            pass

                    yield json.dumps({"type": "status", "message": msg}) + "\n"
                    await asyncio.sleep(0.01)

            media_data = final_state.get("media_data")
            media_type = final_state.get("media_type")
            media_url = None

            if media_data:
                ext = "bin"
                if media_type == "audio":
                    ext = "wav"
                elif media_type == "video":
                    ext = "mp4"
                elif media_type == "image":
                    ext = "jpg"

                filename = f"{uuid.uuid4()}.{ext}"
                filepath = os.path.join(MEDIA_DIR, filename)

                try:
                    raw_bytes = media_data
                    if isinstance(media_data, str):
                        if media_data.startswith("http"):
                            media_url = media_data
                            media_data = None
                        elif media_data.startswith("data:"):
                            _, encoded = media_data.split(",", 1)
                            raw_bytes = base64.b64decode(encoded)
                        else:
                            raw_bytes = base64.b64decode(media_data)

                    if media_data is not None:
                        with open(filepath, "wb") as f:
                            f.write(raw_bytes)
                        media_base_url = os.getenv("MEDIA_URL", "http://localhost:8000/media").rstrip("/")
                        media_url = f"{media_base_url}/{filename}"
                        media_data = None
                except Exception as e:
                    raise MediaStorageError(
                        "Failed to persist generated media",
                        details={"filename": filename, "media_type": media_type},
                        context={"session_id": req.session_id},
                        cause=e,
                    ) from e

            messages = final_state.get("messages", [])
            display_text = final_state.get("reasoning", "")

            if messages:
                last_msg = list(reversed(messages))[0]
                if isinstance(last_msg, AIMessage):
                    display_text = last_msg.content

            returned_session_id = req.session_id if req.session_id in _video_sessions else ""

            final_payload = {
                "media_url": media_url,
                "media_data": media_data,
                "media_type": media_type,
                "reasoning": display_text,
                "planner_summary": final_state.get("planner_summary", ""),
                "refined_music": final_state.get("last_music_refined") or "",
                "refined_image": final_state.get("last_image_refined") or "",
                "refined_voice": final_state.get("last_voice_refined") or "",
                "refined_sfx": final_state.get("last_sfx_refined") or "",
                "refined_video": final_state.get("last_video_refined") or "",
                "session_id": returned_session_id,
                "last_active_agent": final_state.get("last_active_agent") or "None",
                "size_choice": final_state.get("size_choice", 3),
                "target_duration": final_state.get(
                    "sfx_target_duration", final_state.get("target_duration")
                ),
                "previous_settings": final_state.get("previous_settings") or {},
            }

            yield json.dumps({"type": "final", "data": final_payload}) + "\n"

        except Exception as e:
            traceback.print_exc()
            error = (
                e
                if isinstance(e, BackendException)
                else BackendException.wrap(
                    e,
                    "Failed to complete content generation",
                    context={"endpoint": "/api/generate"},
                )
            )
            logger.errors(error.message, extra_fields=error.to_dict())
            yield json.dumps(error.to_dict()) + "\n"

    return StreamingResponse(event_generator(), media_type="text/plain")
