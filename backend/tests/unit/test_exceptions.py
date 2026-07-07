from exception.custom_exception import (
    BackendException,
    LLMUnavailableError,
    MediaStorageError,
)


def test_backend_exception_serializes_context_and_details():
    error = BackendException(
        "Something failed",
        details={"resource": "router"},
        context={"stage": "unit"},
    )

    payload = error.to_dict()

    assert payload["type"] == "error"
    assert payload["error_code"] == "BACKEND_ERROR"
    assert payload["message"] == "Something failed"
    assert payload["details"] == {"resource": "router"}
    assert payload["context"] == {"stage": "unit"}
    assert payload["retryable"] is False


def test_specific_error_metadata_is_stable():
    error = LLMUnavailableError("LLM missing")

    assert error.error_code == "LLM_UNAVAILABLE"
    assert error.http_status_code == 503
    assert error.retryable is True


def test_media_storage_error_is_backend_exception():
    error = MediaStorageError("Could not persist media")

    assert isinstance(error, BackendException)
    assert error.error_code == "MEDIA_STORAGE_ERROR"
