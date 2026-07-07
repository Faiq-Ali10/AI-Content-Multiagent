from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatContextMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class GenerateRequest(BaseModel):
    input: str
    chat_context: list[ChatContextMessage] = Field(default_factory=list)
    planner_summary: str = ""
    previous_music: str = ""
    previous_image: str = ""
    previous_voice: str = ""
    previous_sfx: str = ""
    previous_video: str = ""
    session_id: str = ""
    last_active_agent: str = "None"
    size_choice: int = 3
    target_duration: int | None = None
    previous_settings: dict[str, Any] = Field(default_factory=dict)


class VideoUploadResponse(BaseModel):
    session_id: str
    filename: str


class StreamPingResponse(BaseModel):
    type: Literal["ping"] = "ping"


class StreamErrorResponse(BaseModel):
    type: Literal["error"] = "error"
    message: str


class StreamStatusResponse(BaseModel):
    type: Literal["status"] = "status"
    message: str


class GenerateResultData(BaseModel):
    media_url: str | None = None
    media_data: Any | None = None
    media_type: str | None = None
    reasoning: str = ""
    planner_summary: str = ""
    refined_music: str = ""
    refined_image: str = ""
    refined_voice: str = ""
    refined_sfx: str = ""
    refined_video: str = ""
    session_id: str = ""
    last_active_agent: str = "None"
    size_choice: int = 3
    target_duration: int | None = None
    previous_settings: dict[str, Any] = Field(default_factory=dict)


class GenerateFinalResponse(BaseModel):
    type: Literal["final"] = "final"
    data: GenerateResultData


GenerateStreamResponse = (
    StreamPingResponse
    | StreamErrorResponse
    | StreamStatusResponse
    | GenerateFinalResponse
)
