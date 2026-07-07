from __future__ import annotations

from typing import Any


class BackendException(Exception):
    error_code = "BACKEND_ERROR"
    http_status_code = 500
    retryable = False

    def __init__(
        self,
        message: str,
        *,
        details: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
        cause: Exception | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}
        self.context = context or {}
        self.cause = cause

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "type": "error",
            "error_code": self.error_code,
            "message": self.message,
            "details": self.details,
            "context": self.context,
            "retryable": self.retryable,
            "http_status_code": self.http_status_code,
        }
        if self.cause is not None:
            payload["cause"] = str(self.cause)
        return payload

    def to_log_message(self) -> str:
        parts = [f"{self.error_code}: {self.message}"]
        if self.details:
            parts.append(f"details={self.details}")
        if self.context:
            parts.append(f"context={self.context}")
        if self.cause is not None:
            parts.append(f"cause={self.cause}")
        return " | ".join(parts)

    @classmethod
    def wrap(
        cls,
        error: Exception,
        message: str | None = None,
        *,
        details: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
    ) -> "BackendException":
        return cls(message or str(error), details=details, context=context, cause=error)


class ConfigurationError(BackendException):
    error_code = "CONFIGURATION_ERROR"


class DependencyUnavailableError(BackendException):
    error_code = "DEPENDENCY_UNAVAILABLE"
    http_status_code = 503
    retryable = True


class LLMUnavailableError(DependencyUnavailableError):
    error_code = "LLM_UNAVAILABLE"


class PromptParsingError(BackendException):
    error_code = "PROMPT_PARSING_ERROR"
    http_status_code = 422


class RouterExecutionError(BackendException):
    error_code = "ROUTER_EXECUTION_ERROR"


class PlannerExecutionError(BackendException):
    error_code = "PLANNER_EXECUTION_ERROR"


class VoiceGenerationError(BackendException):
    error_code = "VOICE_GENERATION_ERROR"
    http_status_code = 502


class SFXGenerationError(BackendException):
    error_code = "SFX_GENERATION_ERROR"
    http_status_code = 502


class VideoFetchError(BackendException):
    error_code = "VIDEO_FETCH_ERROR"
    http_status_code = 502


class ImageGenerationError(BackendException):
    error_code = "IMAGE_GENERATION_ERROR"
    http_status_code = 502


class SubtitleProcessingError(BackendException):
    error_code = "SUBTITLE_PROCESSING_ERROR"
    http_status_code = 422


class NoSpeechDetectedError(SubtitleProcessingError):
    error_code = "NO_SPEECH_DETECTED"


class FFmpegExecutionError(SubtitleProcessingError):
    error_code = "FFMPEG_EXECUTION_ERROR"


class MediaStorageError(BackendException):
    error_code = "MEDIA_STORAGE_ERROR"


class ExternalServiceError(BackendException):
    error_code = "EXTERNAL_SERVICE_ERROR"
    http_status_code = 502
    retryable = True
