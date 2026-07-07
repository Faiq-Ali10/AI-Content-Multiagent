import json


def test_upload_video_returns_session_metadata(client):
    response = client.post(
        "/api/upload_video",
        files={"file": ("sample.mp4", b"binary-video", "video/mp4")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["filename"] == "sample.mp4"
    assert payload["session_id"]


def test_generate_stream_returns_final_payload(client):
    response = client.post(
        "/api/generate",
        json={"input": "make music", "chat_context": []},
    )

    assert response.status_code == 200

    lines = [line for line in response.text.splitlines() if line.strip()]
    final_line = json.loads(lines[-1])

    assert final_line["type"] == "final"
    assert final_line["data"]["reasoning"] == "Music generation complete!"
    assert final_line["data"]["media_type"] == "audio"
