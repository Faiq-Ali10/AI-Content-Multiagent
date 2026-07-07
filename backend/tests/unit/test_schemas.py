from schemas.creative_studio import (
    ChatContextMessage,
    GenerateRequest,
    VideoUploadResponse,
)


def test_generate_request_defaults_are_safe():
    request = GenerateRequest(input="make a video")

    assert request.input == "make a video"
    assert request.chat_context == []
    assert request.previous_settings == {}
    assert request.last_active_agent == "None"


def test_chat_context_message_valid_roles():
    message = ChatContextMessage(role="user", content="hello")

    assert message.role == "user"
    assert message.content == "hello"


def test_video_upload_response_schema_round_trip():
    response = VideoUploadResponse(session_id="abc123", filename="clip.mp4")

    assert response.model_dump() == {
        "session_id": "abc123",
        "filename": "clip.mp4",
    }
